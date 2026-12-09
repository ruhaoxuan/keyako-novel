#!/usr/bin/env python3
"""按确定性规则组装指定章节的写稿上下文，自动剥离作者真相、未登场角色、未来时间线与隐藏设定。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _lib import (  # noqa: E402
    chapter_num,
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_foreshadowing,
    parse_frontmatter,
    resolve_craft_skill_path,
    strip_hidden_sections,
)


def read_if_exists(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def _extract_state_heading_tokens(line: str) -> set[str]:
    """从角色动态快照条目行提取精确的角色名与 ID，避免括号说明中提及他人引发误匹配。"""
    tokens: set[str] = set()
    m_bullet = re.match(r"^\s*-\s+\*\*(.+?)\*\*", line)
    m_heading = re.match(r"^###\s+(.+)$", line)
    label = ""
    if m_bullet:
        label = m_bullet.group(1).strip()
    elif m_heading:
        label = m_heading.group(1).strip()
    if not label:
        return tokens

    # 例："林默（lin-mo）" 或 "lin-mo" 或 "神宫寺汐（秋人的青梅）"
    main_part = re.split(r"[（(]", label, maxsplit=1)[0].strip()
    if main_part:
        tokens.add(main_part)
    for paren in re.findall(r"[（(]([^）)]+)[）)]", label):
        p = paren.strip()
        if p:
            tokens.add(p)
    return tokens


def filter_character_state(
    state_text: str,
    cast_ids: list[str],
    pov_ids: list[str],
    chars_meta: dict[str, dict[str, Any]],
    cur_n: int,
) -> str:
    """按本章 cast 精准过滤 character-state.md，并对非 POV 角色标注防读心边界。"""
    token_to_cid: dict[str, str] = {}
    for cid in cast_ids:
        token_to_cid[cid] = cid
        cname = str(chars_meta.get(cid, {}).get("name", "")).strip()
        if cname:
            token_to_cid[cname] = cid

    pov_set = set(pov_ids)
    lines = state_text.splitlines()
    result: list[str] = []
    in_state_section = False
    keeping_entry = True
    current_entry_cid: str | None = None
    kept_entries = 0

    # 检测时间水位：若最新已同步章节 >= 当前章，提醒作者避免时间穿越
    watermark_warn = ""
    for line in lines:
        m_sync = re.search(r"最新已同步章节\*{0,2}\s*[:：]\s*(ch\d+)", line, re.I)
        if m_sync:
            synced_n = chapter_num(m_sync.group(1))
            if cur_n > 0 and synced_n >= cur_n:
                watermark_warn = (
                    f"> ⚠️ **时间水位提醒**：`character-state.md` 当前记录到 `{m_sync.group(1)}`，"
                    f"已不早于本章 `ch{cur_n:03d}`。若正在返工重写旧章，请以本章细纲与前章末尾为准，勿混入后续章节变化。"
                )
            break

    for line in lines:
        if re.match(r"^##\s+", line):
            in_state_section = "角色实时状态" in line or "Character State" in line
            keeping_entry = True
            current_entry_cid = None
            result.append(line)
            continue

        is_entry_start = in_state_section and (
            bool(re.match(r"^-\s+\*\*", line)) or bool(re.match(r"^###\s+", line))
        )
        if is_entry_start:
            heading_tokens = _extract_state_heading_tokens(line)
            matched_cid: str | None = None
            for tok in heading_tokens:
                if tok in token_to_cid:
                    matched_cid = token_to_cid[tok]
                    break
            keeping_entry = matched_cid is not None
            current_entry_cid = matched_cid
            if keeping_entry:
                kept_entries += 1
                if pov_set and matched_cid not in pov_set:
                    result.append(f"{line}  *(非当前 POV 角色：仅作外在状态参考，视角角色不可读心)*")
                else:
                    result.append(line)
            continue

        if not in_state_section:
            result.append(line)
        elif keeping_entry:
            # 非 POV 角色自动过滤“内心隐秘状态/心理独白”等防读心子字段
            if (
                pov_set
                and current_entry_cid is not None
                and current_entry_cid not in pov_set
                and re.match(r"^\s*-\s+\*\*(?:内心隐秘状态|隐藏心理|心理独白|内心真实想法)\*\*", line)
            ):
                continue
            result.append(line)

    if in_state_section and kept_entries == 0:
        result.append("- （本章 cast 暂无对应的动态快照记录）")

    body = "\n".join(result).strip()
    if watermark_warn:
        return watermark_warn + "\n\n" + body
    return body


def filter_glossary(
    glossary_text: str,
    future_exact_tokens: set[str],
) -> str:
    """按 first_appearance 精准过滤 glossary.md 中尚未登场角色的词条行（仅匹配首列词条名，避免子串误杀）。"""
    if not future_exact_tokens:
        return glossary_text
    filtered: list[str] = []
    for line in glossary_text.splitlines():
        stripped = line.strip()
        is_table_row = stripped.startswith("|") and not re.match(r"^\|[\s:\-|]+\|$", stripped)
        if is_table_row:
            cols = [c.strip() for c in stripped.strip("|").split("|")]
            if cols and cols[0] != "词条":
                term_clean = re.sub(r"\*+", "", cols[0]).strip()
                term_base = re.split(r"[（(]", term_clean, maxsplit=1)[0].strip()
                category = cols[1] if len(cols) > 1 else ""
                is_char_row = any(k in category for k in ("人物", "角色", "配角", "主角"))
                if term_clean in future_exact_tokens or term_base in future_exact_tokens:
                    continue
                if is_char_row and any(tok == term_clean or tok == term_base for tok in future_exact_tokens):
                    continue
        filtered.append(line)
    return "\n".join(filtered).strip()


def filter_reader_known(
    rk_text: str,
    cur_n: int,
    cast_ids: list[str],
    chars_meta: dict[str, dict[str, Any]],
    f_ids: list[str],
    max_entries: int = 40,
    recent_chapters: int = 8,
    include_current: bool = False,
) -> str:
    """按章节水位线过滤 reader-known.md（防重写旧章时间穿越），并在长篇超限时保留近期与高相关条目。"""
    lines = rk_text.splitlines()
    header_lines: list[str] = []
    entries: list[tuple[int | None, str]] = []
    seen_entry = False

    for line in lines:
        m = re.match(r"^\s*-\s+(?:\*\*)?(ch\d+)(?:\*\*)?\s*[:：]", line, re.I)
        if m:
            seen_entry = True
            entries.append((chapter_num(m.group(1)), line))
        elif seen_entry and (line.startswith("  ") or line.startswith("\t")) and entries:
            prev_n, prev_txt = entries[-1]
            entries[-1] = (prev_n, prev_txt + "\n" + line)
        elif not seen_entry:
            header_lines.append(line)
        else:
            # 无章节前缀的普通列表项或分组标题
            entries.append((None, line))

    # 1. 水位线过滤：写第 N 章时默认只保留 < N 的已披露事实
    valid_entries: list[tuple[int | None, str]] = []
    for en, etext in entries:
        if en is not None and cur_n > 0:
            if include_current and en > cur_n:
                continue
            if not include_current and en >= cur_n:
                continue
        valid_entries.append((en, etext))

    # 2. 长篇扩展性裁剪：条目数超过阈值时，保留近期章节 + 与本章 cast/伏笔相关的历史条目
    folded_count = 0
    if max_entries > 0 and len(valid_entries) > max_entries:
        rel_tokens: set[str] = set(cast_ids) | set(f_ids)
        for cid in cast_ids:
            cname = str(chars_meta.get(cid, {}).get("name", "")).strip()
            if cname:
                rel_tokens.add(cname)

        min_recent_ch = max(1, cur_n - recent_chapters)
        kept: list[tuple[int | None, str]] = []
        for en, etext in valid_entries:
            is_recent = en is None or en >= min_recent_ch
            is_related = any(tok and tok in etext for tok in rel_tokens)
            if is_recent or is_related:
                kept.append((en, etext))
            else:
                folded_count += 1
        if len(kept) > max_entries:
            folded_count += len(kept) - max_entries
            kept = kept[-max_entries:]
        valid_entries = kept

    out_lines = list(header_lines)
    if valid_entries:
        out_lines.extend(etext for _, etext in valid_entries)
    elif cur_n > 0:
        out_lines.append(f"- （截至 ch{cur_n:03d} 之前尚无已同步的读者已知记录）")
    if folded_count > 0:
        out_lines.append(f"\n> （已自动折叠 {folded_count} 条早期低相关条目以保持上下文精简）")
    return "\n".join(out_lines).strip()


def filter_rolling_summary(summary_text: str, cur_n: int) -> str:
    """过滤 rolling-summary.md 中 >= 当前章的逐章摘要，防止重写旧章时混入未来剧情。"""
    if cur_n <= 0:
        return summary_text
    result: list[str] = []
    skipping_future_item = False
    for line in summary_text.splitlines():
        m = re.match(r"^\s*-\s+(?:\*\*)?(ch\d+)(?:\*\*)?\s*[:：]", line, re.I)
        if m:
            skipping_future_item = chapter_num(m.group(1)) >= cur_n
            if not skipping_future_item:
                result.append(line)
            continue
        if skipping_future_item and (line.startswith("  ") or line.startswith("\t")):
            continue
        skipping_future_item = False
        result.append(line)
    return "\n".join(result).strip()


def extract_foreshadowing(ledger_path: Path, ids: list[str], cur_n: int) -> str:
    """仅抽取本章涉及的伏笔条目，完整剥离多行 author_truth，并拦截尚未到埋设章的未来伏笔。"""
    if not ids:
        return "（本章未指定触碰伏笔）"
    items = parse_foreshadowing(ledger_path)
    picked: list[str] = []
    missing: list[str] = []
    for fid in ids:
        info = items.get(fid)
        if not info:
            missing.append(fid)
            continue
        status = str(info.get("status", "")).lower()
        planted = chapter_num(info.get("planted_ch", ""))
        if status == "unplanted" and planted > cur_n > 0:
            picked.append(
                f"## {fid} | {info['title']}\n"
                f"- （防剧透拦截：该伏笔计划于 {info.get('planted_ch')} 才埋设，本章不加载其表面线索）"
            )
            continue
        picked.append("\n".join(info["safe_lines"]).strip())
    if missing:
        picked.append(f"（未在台账中找到指定伏笔：{', '.join(missing)}）")
    return "\n\n".join(picked)


def sanitize_beat_for_draft(beat_body: str) -> str:
    """清理 beat.md 中的 author-only 注释块、隐藏小节，并兜底屏蔽旧版‘严禁说破’中的剧透原文。"""
    cleaned = strip_hidden_sections(beat_body)
    safe_lines: list[str] = []
    skipping_legacy_forbidden = False

    for line in cleaned.splitlines():
        if re.match(r"^\s*-\s+\*\*严禁说破\*\*\s*[:：]", line):
            skipping_legacy_forbidden = True
            safe_lines.append(
                "- **行为与披露边界（自动防剧透保护）**：旧版 `严禁说破` 栏可能包含幕后真相原文，已由 `pack_context.py` 自动屏蔽；"
                "请严格按上方 `允许暴露` 与下方场景节拍推进，不擅自延伸未明写的幕后原因。"
            )
            continue
        if skipping_legacy_forbidden:
            if line.startswith("  ") or line.startswith("\t"):
                continue
            skipping_legacy_forbidden = False
        safe_lines.append(line)
    return "\n".join(safe_lines).strip()


def build_earlier_draft_skeleton(earlier_text: str, max_chars: int = 900) -> str:
    """为长章分段续写提取前半段已写内容的场景骨架与锚点，消除末尾 2000 字窗口外的章内记忆黑洞。"""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", earlier_text.strip()) if p.strip()]
    if not paragraphs:
        return ""
    snippets: list[str] = []
    used = 0
    step = max(1, len(paragraphs) // 10)
    for idx, para in enumerate(paragraphs):
        is_heading = para.startswith("#") or para.startswith("---") or para.startswith("***")
        is_sampled = idx == 0 or idx == len(paragraphs) - 1 or (idx % step == 0)
        if not (is_heading or is_sampled):
            continue
        first_line = para.splitlines()[0].strip()
        if not is_heading and len(first_line) > 72:
            first_line = first_line[:72] + "…"
        entry = first_line if is_heading else f"- [P{idx + 1}] {first_line}"
        if used + len(entry) + 1 > max_chars:
            break
        snippets.append(entry)
        used += len(entry) + 1
    return "\n".join(snippets).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="组装指定章节的防剧透写稿上下文")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book 或 workspace/my-book）")
    parser.add_argument("chapter", help="章节目录名（如 ch002）")
    parser.add_argument("--tail-chars", type=int, default=2000, help="每章前情衔接与本章已写末尾截取字数")
    parser.add_argument("--scene", type=int, default=0, help="可选：长章分段写作时标明当前要写的场景编号（如 3）")
    parser.add_argument("--resume", action="store_true", help="显式带入本章已有 draft.md 末尾与骨架用于续写")
    parser.add_argument(
        "--include-current-known",
        action="store_true",
        help="包含当前章已同步的 reader-known 条目（润色已同步旧章时可用）",
    )
    parser.add_argument("--out", default="", help="可选：将上下文输出到指定文件")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    beat_path = book_dir / "manuscript" / "chapters" / args.chapter / "beat.md"
    if not beat_path.exists():
        print(f"错误：找不到本章细纲 -> {beat_path}", file=sys.stderr)
        return 1

    book_cfg, _, _ = load_book_config(book_dir)
    beat_raw = beat_path.read_text(encoding="utf-8")
    meta, beat_body = parse_frontmatter(beat_raw)
    status = str(meta.get("status", "")).strip()
    if status not in ("beat_approved", "drafting", "drafted", "synced"):
        print(
            f"警告：{args.chapter}/beat.md 当前状态为 '{status or '未设置'}'，"
            "建议先通过 chapter-beat 拍板并改为 beat_approved 后再写正文。",
            file=sys.stderr,
        )

    cur_n = chapter_num(args.chapter)
    cast_ids = normalize_str_list(meta.get("cast"))
    pov_ids = normalize_str_list(meta.get("pov"))
    chars_meta = load_characters_meta(book_dir)

    # 尚未登场的角色（first_appearance > 当前章且未出现在本章 cast 中）
    future_exact_tokens: set[str] = set()
    for cid, cinfo in chars_meta.items():
        fa = chapter_num(cinfo.get("first_appearance", ""))
        if fa > cur_n > 0 and cid not in cast_ids:
            future_exact_tokens.add(cid)
            cname = str(cinfo.get("name", "")).strip()
            if cname:
                future_exact_tokens.add(cname)

    scene_banner = f" · 当前聚焦：场景 {args.scene}" if args.scene > 0 else ""
    pov_banner = " / ".join(pov_ids) if pov_ids else "未指定"
    sections: list[str] = [
        f"# 写稿上下文包（{book_dir.name} / {args.chapter}{scene_banner}）",
        (
            "> 本上下文由 `pack_context.py` 自动装配，已物理隔离 `author-truth.md`、后续大纲、"
            "`<!-- author-only -->` 块、未来时间线条目、未登场角色及隐藏设定。\n"
            f"> 本章声明视角（`pov`）：`{pov_banner}`；出场角色（`cast`）：`{', '.join(cast_ids) or '无'}`。"
        ),
    ]

    # 1. 创作宪法（同样剥离隐藏小节与 author-only 块）
    constitution = read_if_exists(book_dir / "constitution.md")
    if constitution:
        sections.append("## [1] 创作宪法\n" + strip_hidden_sections(constitution))

    # 1.5 可选技法 Skill（读取 .novel-kit.yaml 的 enabled_craft_skills）
    craft_skills = normalize_str_list(book_cfg.get("enabled_craft_skills"))
    craft_blocks: list[str] = []
    for sname in craft_skills:
        spath = resolve_craft_skill_path(book_dir, REPO_ROOT, sname)
        if spath:
            _, sbody = parse_frontmatter(spath.read_text(encoding="utf-8"))
            craft_blocks.append(f"### 技法：{sname}\n" + strip_hidden_sections(sbody))
        else:
            craft_blocks.append(f"### 技法：{sname}\n（警告：未在 local-skills/ 或引擎 skills/ 中找到该技法）")
    if craft_blocks:
        sections.append("## [1.5] 本书启用的可选技法（enabled_craft_skills）\n" + "\n\n".join(craft_blocks))

    # 2. 世界观公开部分与专有名词（按 first_appearance 精准过滤未登场角色词条）
    world_raw = read_if_exists(book_dir / "bible" / "world.md")
    if world_raw:
        sections.append("## [2] 世界观公开背景\n" + strip_hidden_sections(world_raw))
    glossary = read_if_exists(book_dir / "bible" / "glossary.md")
    if glossary:
        sections.append("## [3] 专有名词表\n" + filter_glossary(glossary, future_exact_tokens))

    # 3. 读者已知（带章节水位线与长篇裁剪）、滚动摘要（带水位线）与精准过滤的角色动态快照
    f_ids = normalize_str_list(meta.get("foreshadowing_touch"))
    ctx_cfg = book_cfg.get("context", {}) if isinstance(book_cfg.get("context"), dict) else {}
    max_rk = int(ctx_cfg.get("max_reader_known_entries", 40) or 40)
    recent_rk = int(ctx_cfg.get("recent_reader_known_chapters", 8) or 8)

    reader_known = read_if_exists(book_dir / "tracking" / "reader-known.md")
    if reader_known:
        filtered_rk = filter_reader_known(
            reader_known,
            cur_n=cur_n,
            cast_ids=cast_ids,
            chars_meta=chars_meta,
            f_ids=f_ids,
            max_entries=max_rk,
            recent_chapters=recent_rk,
            include_current=args.include_current_known,
        )
        sections.append("## [4] 读者已知事实（已按章节水位线过滤）\n" + filtered_rk)

    summary = read_if_exists(book_dir / "tracking" / "rolling-summary.md")
    if summary:
        sections.append("## [5] 滚动摘要\n" + filter_rolling_summary(summary, cur_n))

    char_state = read_if_exists(book_dir / "tracking" / "character-state.md")
    if char_state:
        filtered_state = filter_character_state(char_state, cast_ids, pov_ids, chars_meta, cur_n)
        sections.append("## [6] 角色当前动态快照（仅含本章 cast）\n" + filtered_state)

    # 4. 本章出场角色卡（仅加载 cast，并剥离任意层级隐藏小节）
    char_blocks: list[str] = []
    for cid in cast_ids:
        cpath = book_dir / "bible" / "characters" / f"{cid}.md"
        if cpath.exists():
            _, cbody = parse_frontmatter(cpath.read_text(encoding="utf-8"))
            char_blocks.append(f"### 角色卡：{cid}\n" + strip_hidden_sections(cbody))
        else:
            char_blocks.append(f"### 角色卡：{cid}\n（警告：未找到角色卡文件 {cpath.name}）")
    if char_blocks:
        sections.append(
            "## [7] 本章出场角色卡（含声线与动作外化；微动作按情绪自然选用，切忌每场机械复读）\n"
            + "\n\n".join(char_blocks)
        )

    # 5. 本章涉及伏笔（仅公开面，完整剥离多行 author_truth）
    ledger_path = book_dir / "tracking" / "foreshadowing.md"
    sections.append("## [8] 本章涉及伏笔（读者可见面）\n" + extract_foreshadowing(ledger_path, f_ids, cur_n))

    # 6. 前 1-2 章正文末尾衔接 + 本章已写段落前序骨架与末尾衔接（支持长章分段续写，防旧章重跑误判）
    chapters_root = book_dir / "manuscript" / "chapters"
    prev_drafts: list[tuple[int, Path]] = []
    if chapters_root.exists():
        for d in chapters_root.iterdir():
            if d.is_dir() and re.match(r"^ch\d+$", d.name):
                n = chapter_num(d.name)
                draft_file = d / "draft.md"
                if 0 < n < cur_n and draft_file.exists():
                    prev_drafts.append((n, draft_file))
    prev_drafts.sort(key=lambda x: x[0])
    tail_blocks: list[str] = []
    for _, dpath in prev_drafts[-2:]:
        content = dpath.read_text(encoding="utf-8").strip()
        tail = content[-args.tail_chars :] if len(content) > args.tail_chars else content
        tail_blocks.append(f"### {dpath.parent.name} 末尾衔接\n{tail}")

    cur_draft = chapters_root / args.chapter / "draft.md"
    should_include_cur_draft = args.resume or status in ("beat_approved", "drafting", "drafted")
    if cur_draft.exists() and should_include_cur_draft:
        cur_content = cur_draft.read_text(encoding="utf-8").strip()
        if cur_content:
            if len(cur_content) > args.tail_chars:
                earlier_skeleton = build_earlier_draft_skeleton(cur_content[: -args.tail_chars])
                if earlier_skeleton:
                    tail_blocks.append(
                        f"### 本章（{args.chapter}）前序已写段落骨架（防长章前半段失忆）\n{earlier_skeleton}"
                    )
            cur_tail = cur_content[-args.tail_chars :] if len(cur_content) > args.tail_chars else cur_content
            tail_blocks.append(f"### 本章（{args.chapter}）已写段落末尾衔接（分段续写用）\n{cur_tail}")

    if tail_blocks:
        sections.append("## [9] 前文与本章已写末尾衔接\n" + "\n\n".join(tail_blocks))

    # 7. 本章细纲（剥离 author-only 与旧版严禁说破中的剧透原文）
    safe_beat = sanitize_beat_for_draft(beat_body)
    scene_hint = (
        f"\n> **分段指令**：本次仅撰写 **场景 {args.scene}**，完成后立即暂停等待作者确认，勿抢写后续场景。\n\n"
        if args.scene > 0
        else ""
    )
    sections.append(f"## [10] 本章细纲（{args.chapter}/beat.md）\n" + scene_hint + safe_beat)

    output = "\n\n".join(sections) + "\n"
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
        print(f"已输出写稿上下文至：{args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
