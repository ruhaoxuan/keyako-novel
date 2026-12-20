#!/usr/bin/env python3
"""按确定性规则组装指定章节的上下文（支持 draft/polish 防剧透物理隔离模式，以及 beat/sync 策划与同步模式）。"""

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
    character_identity_tokens,
    estimate_tokens,
    foreshadowing_last_touch_num,
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_character_timeline_entries,
    parse_foreshadowing,
    parse_frontmatter,
    resolve_craft_skill_path,
    resolve_stage_craft_skills,
    strip_hidden_sections,
    strip_markdown_for_count,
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
    include_current: bool = False,
) -> str:
    """按本章 cast（含 aliases）与章节水位精准过滤 character-state.md（支持历史分章轨迹自动回溯、动态关系过滤与非 POV 防读心）。"""
    token_to_cid: dict[str, str] = {}
    for cid in cast_ids:
        token_to_cid[cid] = cid
        cinfo = chars_meta.get(cid, {})
        for tok in character_identity_tokens(cinfo, include_id=True):
            token_to_cid[tok] = cid

    cast_set = set(cast_ids)
    pov_set = set(pov_ids)
    lines = state_text.splitlines()

    # 解析可选的分章轨迹与动态关系演进，并按章节水位线与 cast 精准过滤
    state_events, rel_events = parse_character_timeline_entries(state_text)

    def _within_watermark(ev_n: int) -> bool:
        if cur_n <= 0 or ev_n <= 0:
            return True
        return ev_n <= cur_n if include_current else ev_n < cur_n

    filtered_state_events = [
        ev for ev in state_events
        if ev["char_id"] in cast_set and _within_watermark(ev["chapter_num"])
    ]
    filtered_rel_events = [
        ev for ev in rel_events
        if ev["char_a"] in cast_set and ev["char_b"] in cast_set and _within_watermark(ev["chapter_num"])
    ]

    # 检测时间水位：若最新已同步章节 >= 当前章，识别为旧章返工/历史审稿
    synced_ch_label = ""
    synced_n = 0
    for line in lines:
        m_sync = re.search(r"最新已同步章节\*{0,2}\s*[:：]\s*(ch\d+)", line, re.I)
        if m_sync:
            synced_ch_label = m_sync.group(1)
            synced_n = chapter_num(synced_ch_label)
            break

    is_historical_rewrite = cur_n > 0 and synced_n >= cur_n and not include_current
    use_history_fallback = is_historical_rewrite and bool(filtered_state_events)

    watermark_banner = ""
    if use_history_fallback:
        watermark_banner = (
            f"> 🕰️ **历史水位自动回溯**：`character-state.md` 最新快照已同步至 `{synced_ch_label}`（不早于本章 `ch{cur_n:03d}`），"
            "已自动屏蔽未来实时快照，改用下方截至本章前的分章状态轨迹与关系记录，防止时间穿越。"
        )
    elif cur_n > 0 and synced_n >= cur_n and not include_current:
        watermark_banner = (
            f"> ⚠️ **时间水位提醒**：`character-state.md` 当前记录到 `{synced_ch_label}`，"
            f"已不早于本章 `ch{cur_n:03d}`。若正在返工重写旧章，请以本章细纲与前章末尾为准，勿混入后续章节变化。"
        )

    result: list[str] = []
    in_state_section = False
    in_timeline_section = False
    keeping_entry = True
    current_entry_cid: str | None = None
    kept_entries = 0

    for line in lines:
        if re.match(r"^##\s+", line):
            in_timeline_section = (
                "分章轨迹" in line
                or "状态轨迹" in line
                or "State History" in line
                or "动态关系" in line
                or "关系演进" in line
                or "Relationships" in line
            )
            if in_timeline_section:
                in_state_section = False
                continue
            in_state_section = "角色实时状态" in line or "Character State" in line
            keeping_entry = True
            current_entry_cid = None
            if not (in_state_section and use_history_fallback):
                result.append(line)
            continue

        if in_timeline_section:
            continue
        if in_state_section and use_history_fallback:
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

    if in_state_section and not use_history_fallback and kept_entries == 0:
        result.append("- （本章 cast 暂无对应的动态快照记录）")

    if filtered_state_events:
        result.append("")
        result.append("## 角色状态分章轨迹（已按章节水位线与 cast 过滤）")
        for ev in filtered_state_events:
            cid = ev["char_id"]
            tag = " *(非 POV：仅作外在状态参考)*" if (pov_set and cid not in pov_set) else ""
            result.append(f"- **{ev['chapter']} | {cid}**：{ev['detail']}{tag}")

    if filtered_rel_events:
        result.append("")
        result.append("## 动态关系演进（已按章节水位线与 cast 内部关系过滤）")
        for ev in filtered_rel_events:
            result.append(f"- **{ev['chapter']} | {ev['char_a']} <-> {ev['char_b']}**：{ev['detail']}")

    body = "\n".join(result).strip()
    if watermark_banner:
        return watermark_banner + "\n\n" + body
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

    # 2. 长篇扩展性裁剪：条目数超过阈值时，保留近期章节 + 与本章 cast（含 aliases）/伏笔相关的历史条目
    folded_count = 0
    if max_entries > 0 and len(valid_entries) > max_entries:
        rel_tokens: set[str] = set(cast_ids) | set(f_ids)
        for cid in cast_ids:
            rel_tokens |= character_identity_tokens(chars_meta.get(cid, {}), include_id=True)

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


def render_craft_skills_section(book_dir: Path, book_cfg: dict[str, Any], stage: str) -> str:
    """按阶段加载 enabled_craft_skills（支持旧版扁平列表与分阶段字典）。"""
    craft_skills = resolve_stage_craft_skills(book_cfg, stage)
    if not craft_skills:
        return ""
    craft_blocks: list[str] = []
    for sname in craft_skills:
        spath = resolve_craft_skill_path(book_dir, REPO_ROOT, sname)
        if spath:
            _, sbody = parse_frontmatter(spath.read_text(encoding="utf-8"))
            content = sbody if stage == "beat" else strip_hidden_sections(sbody)
            craft_blocks.append(f"### 技法：{sname}\n" + content.strip())
        else:
            craft_blocks.append(f"### 技法：{sname}\n（警告：未在 local-skills/ 或引擎 skills/ 中找到该技法）")
    return f"## [1.5] 本阶段启用的可选技法（stage={stage}）\n" + "\n\n".join(craft_blocks)


def extract_beat_audit_checklist(safe_beat: str, f_ids: list[str]) -> str:
    """从已脱敏的 beat.md 提取冻结目标验收项，供双轨审稿轨道 A 做 Quote-grounded 核查。"""
    items: list[str] = []
    current_sec = ""
    idx = 0
    for raw in safe_beat.splitlines():
        line = raw.strip()
        if not line:
            continue
        m_head = re.match(r"^#{1,3}\s+(.+)$", line)
        if m_head:
            title = m_head.group(1).strip()
            if "目标" in title or "情绪" in title:
                current_sec = "目标与情绪"
            elif "信息披露" in title or "披露边界" in title:
                current_sec = "信息披露边界"
            elif "场景节拍" in title or "节拍" in title:
                current_sec = "场景节拍"
            elif "钩子" in title:
                current_sec = "章末钩子"
            else:
                current_sec = ""
            continue
        if not current_sec:
            continue
        if re.match(r"^(?:[-*]|\d+\.)\s+", line):
            idx += 1
            clean_item = re.sub(r"^(?:[-*]|\d+\.)\s+", "", line).strip()
            items.append(f"- [ ] **T{idx:02d} [{current_sec}]**：{clean_item}")

    if f_ids:
        idx += 1
        items.append(f"- [ ] **T{idx:02d} [伏笔触碰]**：核查本章声明的伏笔 `{', '.join(f_ids)}` 是否按读者可见面自然落地且未越界说破。")

    if not items:
        return "- （未从 beat.md 识别到标准列表项，请直接对照上方细纲逐段核查核心任务、场景节拍与信息披露边界）"
    return "\n".join(items)


def _extract_outline_anchor(outline_text: str, ch_name: str) -> list[str]:
    """从 outline.md 中提取提及本章编号的锚点行，便于策划快速定位。"""
    anchors: list[str] = []
    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(ch_name)}(?![0-9])", re.I)
    for line in outline_text.splitlines():
        if pattern.search(line):
            cleaned = re.sub(r"^\s*[-*]\s+", "", line).strip()
            anchors.append(cleaned)
    return anchors


def _priority_rank(val: str) -> int:
    return {"high": 0, "medium": 1, "low": 2}.get(str(val or "").strip().lower(), 3)


TENSE_RELATIONSHIP_KEYWORDS = (
    "决裂",
    "敌对",
    "冷战",
    "仇恨",
    "撕破脸",
    "对立",
    "反目",
    "死敌",
    "戒备",
    "疏离",
)


def build_beat_preflight(
    book_dir: Path,
    ch_name: str,
    cur_n: int,
    book_cfg: dict[str, Any],
    chars_meta: dict[str, dict[str, Any]],
    foreshadows: dict[str, dict[str, Any]],
    char_state_text: str,
    existing_beat_meta: dict[str, Any] | None,
) -> tuple[str, list[str]]:
    """生成 --mode beat 写前一致性预检简报与按优先级排序的重点伏笔 ID 列表。"""
    lines: list[str] = []
    warns: list[str] = []

    # 1. 上一章 state-sync 门禁检查
    chapters_root = book_dir / "manuscript" / "chapters"
    if cur_n <= 1:
        lines.append("- **上章同步状态**：本章为第 1 章，无前置同步依赖。")
    else:
        prev_candidates: list[tuple[int, Path]] = []
        if chapters_root.exists():
            for d in chapters_root.iterdir():
                if d.is_dir() and re.match(r"^ch\d+$", d.name):
                    n = chapter_num(d.name)
                    if 0 < n < cur_n:
                        prev_candidates.append((n, d))
        prev_candidates.sort(key=lambda x: x[0])
        if not prev_candidates:
            warns.append(f"未找到 {ch_name} 之前的历史章节目录，请核对章节号是否跳号。")
        else:
            _, prev_dir = prev_candidates[-1]
            prev_beat = prev_dir / "beat.md"
            if not prev_beat.exists():
                warns.append(f"前序章节 `{prev_dir.name}` 缺少 `beat.md`，无法确认是否已完成 `state-sync`。")
            else:
                pmeta, _ = parse_frontmatter(prev_beat.read_text(encoding="utf-8"))
                pstatus = str(pmeta.get("status", "")).strip()
                if pstatus == "synced":
                    lines.append(f"- **上章同步状态**：`{prev_dir.name}` 已完成 `state-sync`（`status: synced`）。")
                else:
                    warns.append(
                        f"前序章节 `{prev_dir.name}` 当前状态为 `{pstatus or '未设置'}`（尚未 `synced`），"
                        "建议先补做 `state-sync` 再策划本章细纲。"
                    )
            prev_review = prev_dir / "review.md"
            if prev_review.exists():
                rmeta, _ = parse_frontmatter(prev_review.read_text(encoding="utf-8"))
                if str(rmeta.get("status", "")).strip() == "pending_confirmation":
                    warns.append(f"前序章节 `{prev_dir.name}` 存在未确认的 `review.md`（`pending_confirmation`）。")

    # 2. 已有 beat.md 草案的快速元数据预检
    draft_cast_ids: list[str] = []
    draft_f_ids: list[str] = []
    if existing_beat_meta:
        draft_cast_ids = normalize_str_list(existing_beat_meta.get("cast"))
        pov_ids = normalize_str_list(existing_beat_meta.get("pov"))
        draft_f_ids = normalize_str_list(existing_beat_meta.get("foreshadowing_touch"))
        for pid in pov_ids:
            if pid not in draft_cast_ids:
                warns.append(f"当前 `{ch_name}/beat.md` 草案的视角角色 `pov={pid}` 未列入 `cast`。")
        for cid in draft_cast_ids:
            if cid not in chars_meta:
                warns.append(f"当前 `{ch_name}/beat.md` 草案的 `cast` 引用了缺失角色卡 `{cid}`。")
                continue
            cinfo = chars_meta[cid]
            cstatus = str(cinfo.get("status", "")).strip().lower()
            death_ch = str(cinfo.get("death_chapter", "")).strip()
            if cstatus == "dead" and (not death_ch or cur_n > chapter_num(death_ch)):
                warns.append(f"死亡冲突：草案 `cast` 包含已死亡角色 `{cid}`（死亡章：{death_ch or '未填'}），若为回忆请移至 `mentions`。")
            elif cstatus == "missing":
                warns.append(f"状态提醒：草案 `cast` 包含当前 `status: missing` 角色 `{cid}`，请确认本章是否安排其重新现身。")
        for fid in draft_f_ids:
            if fid not in foreshadows:
                warns.append(f"当前 `{ch_name}/beat.md` 草案引用了未登记伏笔 `{fid}`。")

    # 3. 非存活角色状态速览（防策划误排死人/失踪角色出场）
    non_alive: list[str] = []
    for cid, cinfo in chars_meta.items():
        st = str(cinfo.get("status", "")).strip().lower()
        if st in ("dead", "missing"):
            cname = str(cinfo.get("name") or cid)
            extra = f"，死亡章：{cinfo.get('death_chapter')}" if st == "dead" and cinfo.get("death_chapter") else ""
            non_alive.append(f"`{cid}`（{cname}：{st}{extra}）")
    if non_alive:
        lines.append("- **非正常存活角色警戒**：" + "、".join(non_alive))
    else:
        lines.append(f"- **角色卡概况**：共加载 {len(chars_meta)} 张角色卡，目前无 `dead`/`missing` 警戒角色。")

    # 3.5 动态关系演进现状与张力/冲突预检
    _, rel_events = parse_character_timeline_entries(char_state_text)
    latest_rels: dict[tuple[str, str], dict[str, Any]] = {}
    for ev in rel_events:
        if cur_n <= 0 or ev["chapter_num"] < cur_n:
            prev = latest_rels.get(ev["pair"])
            if prev is None or ev["chapter_num"] >= prev["chapter_num"]:
                latest_rels[ev["pair"]] = ev

    if latest_rels:
        draft_cast_set = set(draft_cast_ids)
        rel_summary_lines: list[str] = []
        for pair, ev in sorted(latest_rels.items()):
            a_id, b_id = ev["char_a"], ev["char_b"]
            in_draft_cast = bool(draft_cast_set) and a_id in draft_cast_set and b_id in draft_cast_set
            detail = ev["detail"]
            rel_summary_lines.append(f"  - `{a_id} <-> {b_id}`（截至 {ev['chapter']}）：{detail}")
            if any(kw in detail for kw in TENSE_RELATIONSHIP_KEYWORDS):
                if not draft_cast_set or in_draft_cast:
                    warns.append(
                        f"关系张力提醒：`{a_id} <-> {b_id}` 截至 `{ev['chapter']}` 仍处于「{detail}」，"
                        "若本章安排缓和或亲密合作请写足情绪铺垫，避免关系跳变。"
                    )
        lines.append("- **关键动态关系现状（截至本章前）**：\n" + "\n".join(rel_summary_lines))

    # 4. 伏笔优先级调度（漏埋 -> 逾期 -> 本章到期 -> 长期沉寂 -> 3 章内临近 -> 其他活跃 -> 候选线索）
    fs_cfg = book_cfg.get("foreshadowing", {}) if isinstance(book_cfg.get("foreshadowing"), dict) else {}
    dormant_threshold = int(fs_cfg.get("dormant_chapters", 15) or 0)

    unplanted_due: list[dict[str, Any]] = []
    overdue: list[dict[str, Any]] = []
    due_now: list[dict[str, Any]] = []
    dormant: list[dict[str, Any]] = []
    upcoming: list[dict[str, Any]] = []
    other_active: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    for info in foreshadows.values():
        st = str(info.get("status", "")).strip().lower()
        planted = chapter_num(info.get("planted_ch", ""))
        target = chapter_num(info.get("target_ch", ""))
        last_touch = foreshadowing_last_touch_num(info)
        if st == "unplanted" and 0 < planted <= cur_n:
            unplanted_due.append(info)
        elif st == "active":
            if 0 < target < cur_n:
                overdue.append(info)
            elif target == cur_n > 0:
                due_now.append(info)
            elif dormant_threshold > 0 and cur_n > 0 and last_touch > 0 and (cur_n - last_touch) >= dormant_threshold:
                dormant.append(info)
            elif cur_n > 0 and cur_n < target <= cur_n + 3:
                upcoming.append(info)
            else:
                other_active.append(info)
        elif st == "candidate":
            candidates.append(info)

    def sort_key(item: dict[str, Any]) -> tuple[int, int, str]:
        return (_priority_rank(str(item.get("priority", ""))), chapter_num(item.get("target_ch", "")), str(item.get("id", "")))

    for bucket in (unplanted_due, overdue, due_now, dormant, upcoming, other_active, candidates):
        bucket.sort(key=sort_key)

    def fmt_bucket(label: str, bucket: list[dict[str, Any]], show_last_touch: bool = False) -> None:
        if not bucket:
            return
        lines.append(f"- **{label}**：")
        for it in bucket:
            pri = str(it.get("priority") or "-")
            pch = str(it.get("planted_ch") or "-")
            tch = str(it.get("target_ch") or "-")
            extra = ""
            if show_last_touch:
                lt = foreshadowing_last_touch_num(it)
                if lt > 0 and cur_n > lt:
                    extra = f", last_touched=ch{lt:03d}, 沉寂 {cur_n - lt} 章"
            lines.append(f"  - `{it['id']}` | {it['title']}（priority={pri}, planted={pch}, target={tch}{extra}）")

    fmt_bucket("漏埋提醒（unplanted 且已到埋设章）", unplanted_due)
    fmt_bucket("已逾期伏笔（active 且已过 target_ch）", overdue)
    fmt_bucket("本章到期伏笔", due_now)
    fmt_bucket(f"长期沉寂伏笔（连续 ≥ {dormant_threshold} 章未推进）", dormant, show_last_touch=True)
    fmt_bucket("近期临近伏笔（3 章内到期）", upcoming)
    fmt_bucket("其他活跃伏笔（可择机推进）", other_active)
    fmt_bucket("候选线索（candidate，可择机转正 active 或废弃）", candidates)
    if not (unplanted_due or overdue or due_now or dormant or upcoming or other_active or candidates):
        lines.append("- **伏笔调度**：当前无待埋设、活跃或候选伏笔。")

    if warns:
        warn_block = "\n".join(f"- ⚠️ {w}" for w in warns)
        body = "### 预检预警\n" + warn_block + "\n\n### 状态与伏笔调度\n" + "\n".join(lines)
    else:
        body = "### 预检结论\n- ✅ 未发现前置阻塞问题。\n\n### 状态与伏笔调度\n" + "\n".join(lines)

    focus_ids: list[str] = []
    for bucket in (unplanted_due, overdue, due_now, dormant, upcoming):
        focus_ids.extend(str(it["id"]) for it in bucket)
    focus_ids.extend(fid for fid in draft_f_ids if fid in foreshadows)
    focus_ids = list(dict.fromkeys(focus_ids))
    return body, focus_ids


def emit_working_set_report(
    sections: list[str],
    budget_chars: int,
    show_stats: bool,
    mode: str,
) -> None:
    """将上下文工作集的各区块体量与预算预警输出至 stderr（不污染 stdout 正文上下文）。"""
    full_text = "\n\n".join(sections) + "\n"
    total_chars = len(full_text)
    total_tokens = estimate_tokens(full_text)

    breakdown: list[tuple[str, int]] = []
    for sec in sections:
        first_line = sec.splitlines()[0].strip() if sec.strip() else "头部说明"
        if first_line.startswith("## "):
            label = first_line[3:].strip()
        elif first_line.startswith("# "):
            label = "头部声明"
        elif first_line.startswith(">"):
            label = "隔离说明"
        else:
            label = first_line[:24]
        breakdown.append((label, len(sec)))

    over_budget = budget_chars > 0 and total_chars > budget_chars
    if not show_stats and not over_budget:
        return

    sorted_heavy = sorted(breakdown, key=lambda x: x[1], reverse=True)
    top3_str = "、".join(
        f"{lbl}({cnt:,}字/{(cnt / total_chars * 100):.0f}%)"
        for lbl, cnt in sorted_heavy[:3]
        if total_chars > 0
    )

    if over_budget:
        ratio = total_chars / float(budget_chars) * 100.0
        print(
            f"[WARN] 上下文工作集超出预算（mode={mode}）：共 {total_chars:,} 字（约 {total_tokens:,} tokens，"
            f"占预算 {budget_chars:,} 字的 {ratio:.0f}%）。体积前三：{top3_str}",
            file=sys.stderr,
        )

    if show_stats:
        budget_desc = (
            f" / 预算 {budget_chars:,} 字 ({total_chars / float(budget_chars) * 100:.0f}%)"
            if budget_chars > 0
            else "（预算预警已关闭）"
        )
        print(
            f"[STATS] 上下文工作集分布（mode={mode}）：总计 {total_chars:,} 字 · 估算 ~{total_tokens:,} tokens{budget_desc}",
            file=sys.stderr,
        )
        for lbl, cnt in breakdown:
            pct = (cnt / total_chars * 100.0) if total_chars > 0 else 0.0
            print(f"  - {lbl}: {cnt:,} 字 ({pct:.1f}%)", file=sys.stderr)


def build_beat_context(book_dir: Path, args: argparse.Namespace) -> tuple[str, list[str]]:
    """组装 --mode beat 策划上下文（含 author-truth、大纲与写前 Preflight，严禁用于写稿/润色）。"""
    book_cfg, _, _ = load_book_config(book_dir)
    cur_n = chapter_num(args.chapter)
    chars_meta = load_characters_meta(book_dir)
    foreshadows = parse_foreshadowing(book_dir / "tracking" / "foreshadowing.md")
    char_state = read_if_exists(book_dir / "tracking" / "character-state.md")

    beat_path = book_dir / "manuscript" / "chapters" / args.chapter / "beat.md"
    existing_beat_meta: dict[str, Any] | None = None
    existing_beat_raw = ""
    if beat_path.exists():
        existing_beat_raw = beat_path.read_text(encoding="utf-8").strip()
        existing_beat_meta, _ = parse_frontmatter(existing_beat_raw)

    preflight_body, focus_f_ids = build_beat_preflight(
        book_dir=book_dir,
        ch_name=args.chapter,
        cur_n=cur_n,
        book_cfg=book_cfg,
        chars_meta=chars_meta,
        foreshadows=foreshadows,
        char_state_text=char_state,
        existing_beat_meta=existing_beat_meta,
    )

    sections: list[str] = [
        f"# 细纲策划上下文包（{book_dir.name} / {args.chapter} · mode=beat）",
        (
            "> ⚠️ **策划级上下文（含 `author-truth.md` 与全书大纲）**：仅限 `chapter-beat` 规划细纲使用！\n"
            "> **严禁**将本上下文传入 `chapter-draft` / `chapter-polish`，且策划完成后**严禁**在当前会话直接动笔写正文；\n"
            "> 写进 `beat.md` 可见区的信息披露边界只能写**角色行为边界**，自查备忘必须放入 `<!-- author-only ... -->` 注释块。"
        ),
        "## [0] 写前一致性预检（Preflight）与伏笔优先级调度\n" + preflight_body,
    ]

    # 1. 创作宪法
    constitution = read_if_exists(book_dir / "constitution.md")
    if constitution:
        sections.append("## [1] 创作宪法\n" + constitution)

    # 1.5 策划阶段启用的可选技法
    craft_sec = render_craft_skills_section(book_dir, book_cfg, stage="beat")
    if craft_sec:
        sections.append(craft_sec)

    # 2. 全书大纲与本章锚点
    outline = read_if_exists(book_dir / "manuscript" / "outline.md")
    if outline:
        anchors = _extract_outline_anchor(outline, args.chapter)
        anchor_hint = ""
        if anchors:
            anchor_hint = "> **本章大纲锚点**：\n" + "\n".join(f"> - {a}" for a in anchors) + "\n\n"
        sections.append("## [2] 全书大纲（manuscript/outline.md）\n" + anchor_hint + outline)

    # 3. 幕后真相账本
    author_truth = read_if_exists(book_dir / "tracking" / "author-truth.md")
    if author_truth:
        sections.append("## [3] 幕后真相账本（tracking/author-truth.md · 严禁抄录进 beat.md 可见区）\n" + author_truth)

    # 4. 读者已知与滚动摘要（按 < cur_n 水位线过滤）
    ctx_cfg = book_cfg.get("context", {}) if isinstance(book_cfg.get("context"), dict) else {}
    max_rk = int(ctx_cfg.get("max_reader_known_entries", 40) or 40)
    recent_rk = int(ctx_cfg.get("recent_reader_known_chapters", 8) or 8)

    reader_known = read_if_exists(book_dir / "tracking" / "reader-known.md")
    if reader_known:
        filtered_rk = filter_reader_known(
            reader_known,
            cur_n=cur_n,
            cast_ids=[],
            chars_meta=chars_meta,
            f_ids=focus_f_ids,
            max_entries=max_rk,
            recent_chapters=recent_rk,
            include_current=False,
        )
        sections.append("## [4] 读者已知事实（截至本章前）\n" + filtered_rk)

    summary = read_if_exists(book_dir / "tracking" / "rolling-summary.md")
    if summary:
        sections.append("## [5] 滚动摘要（截至本章前）\n" + filter_rolling_summary(summary, cur_n))

    # 5. 角色当前动态快照（策划需要全局视角）
    if char_state:
        sections.append("## [6] 角色当前动态快照与演进轨迹（全量）\n" + char_state)

    # 6. 重点关注伏笔完整详情（含 author_truth）
    if focus_f_ids:
        detail_blocks = [foreshadows[fid]["raw_block"] for fid in focus_f_ids if fid in foreshadows]
        sections.append("## [7] 本章重点关注伏笔完整详情（含 author_truth）\n" + "\n\n".join(detail_blocks))

    # 7. 上一章正文末尾衔接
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
    if prev_drafts:
        _, last_draft = prev_drafts[-1]
        content = last_draft.read_text(encoding="utf-8").strip()
        tail = content[-args.tail_chars :] if len(content) > args.tail_chars else content
        sections.append(f"## [8] 上一章末尾衔接（{last_draft.parent.name}）\n{tail}")

    # 8. 角色索引表（便于准确填写 cast / pov / mentions）
    char_index = read_if_exists(book_dir / "bible" / "characters" / "_index.md")
    if char_index:
        sections.append("## [9] 角色索引表（bible/characters/_index.md）\n" + char_index)

    # 9. 本章已有细纲草案（若存在）
    if existing_beat_raw:
        sections.append(f"## [10] 本章已有细纲草案（{args.chapter}/beat.md）\n" + existing_beat_raw)

    return "\n\n".join(sections) + "\n", sections


def _count_recent_summary_items(summary_text: str) -> int:
    """统计 rolling-summary.md 中‘近期逐章摘要’区域的条目数，提示是否需要触发 8 章滑动窗口折叠。"""
    in_recent = False
    count = 0
    for line in summary_text.splitlines():
        if re.match(r"^##\s+", line):
            in_recent = "近期逐章摘要" in line or "Recent" in line
            continue
        if in_recent and re.match(r"^\s*-\s+(?:\*\*)?ch\d+(?:\*\*)?\s*[:：]", line, re.I):
            count += 1
    return count


def build_sync_context(book_dir: Path, args: argparse.Namespace) -> tuple[str, list[str], int]:
    """组装 --mode sync 章后状态提取上下文（含定稿正文、细纲与全部台账基线，严禁用于写稿/润色）。"""
    ch_dir = book_dir / "manuscript" / "chapters" / args.chapter
    draft_path = ch_dir / "draft.md"
    if not draft_path.exists():
        print(f"错误：sync 模式需要本章定稿正文 -> {draft_path}", file=sys.stderr)
        return "", [], 1

    cur_n = chapter_num(args.chapter)
    chars_meta = load_characters_meta(book_dir)
    foreshadows = parse_foreshadowing(book_dir / "tracking" / "foreshadowing.md")

    draft_raw = draft_path.read_text(encoding="utf-8").strip()
    net_chars = len(strip_markdown_for_count(draft_raw))

    beat_path = ch_dir / "beat.md"
    beat_raw = beat_path.read_text(encoding="utf-8").strip() if beat_path.exists() else ""
    beat_meta, _ = parse_frontmatter(beat_raw) if beat_raw else ({}, "")
    beat_status = str(beat_meta.get("status", "")).strip()
    cast_ids = normalize_str_list(beat_meta.get("cast"))
    f_ids = normalize_str_list(beat_meta.get("foreshadowing_touch"))

    warns: list[str] = []
    infos: list[str] = [
        f"- **本章定稿净字数**：`{net_chars:,}` 字；`beat.md` 当前状态：`{beat_status or '未设置'}`。",
        f"- **声明出场角色（`cast`）**：`{', '.join(cast_ids) or '无'}`；**声明触碰伏笔**：`{', '.join(f_ids) or '无'}`。",
    ]

    if not beat_path.exists():
        warns.append(f"缺少 `{args.chapter}/beat.md`，无法对照细纲元数据核验。")
    elif beat_status == "synced":
        warns.append(
            f"`{args.chapter}/beat.md` 状态已是 `synced`；若本次属于推翻重写已同步旧章，请优先走 `revision-rollback` 审计影响面。"
        )
    elif beat_status == "beat_draft":
        warns.append(f"`{args.chapter}/beat.md` 状态仍为 `beat_draft`（未批先写），请核对细纲状态。")

    review_path = ch_dir / "review.md"
    if review_path.exists():
        rmeta, _ = parse_frontmatter(review_path.read_text(encoding="utf-8"))
        rstatus = str(rmeta.get("status", "")).strip()
        if rstatus == "pending_confirmation":
            warns.append(f"`{args.chapter}/review.md` 仍处于 `pending_confirmation`，请确认是否还有未应用的审稿修改。")
        else:
            infos.append(f"- **审稿快照状态**：`review.md` 状态为 `{rstatus or '未设置'}`。")

    if cur_n > 1:
        chapters_root = book_dir / "manuscript" / "chapters"
        prev_dirs = sorted(
            [d for d in chapters_root.iterdir() if d.is_dir() and re.match(r"^ch\d+$", d.name) and 0 < chapter_num(d.name) < cur_n],
            key=lambda p: chapter_num(p.name),
        )
        if prev_dirs:
            prev_beat = prev_dirs[-1] / "beat.md"
            if prev_beat.exists():
                pmeta, _ = parse_frontmatter(prev_beat.read_text(encoding="utf-8"))
                pstatus = str(pmeta.get("status", "")).strip()
                if pstatus != "synced":
                    warns.append(f"前序章节 `{prev_dirs[-1].name}` 尚未 `synced`（当前 `{pstatus or '未设置'}`），建议按章节顺序同步。")

    for cid in cast_ids:
        if cid not in chars_meta:
            warns.append(f"`cast` 中引用了尚未建卡的角色 `{cid}`，请在提案 C 块给出新建角色卡草案。")
    for fid in f_ids:
        if fid not in foreshadows:
            warns.append(f"`foreshadowing_touch` 引用了未登记伏笔 `{fid}`，请在提案 B 块核对或新增条目。")

    summary_raw = read_if_exists(book_dir / "tracking" / "rolling-summary.md")
    recent_summary_count = _count_recent_summary_items(summary_raw) if summary_raw else 0
    if recent_summary_count >= 8:
        warns.append(
            f"`rolling-summary.md` 的「近期逐章摘要」已有 {recent_summary_count} 条（≥ 8 章），"
            "本次提案 D 块必须将最旧章节折叠并入「分卷/阶段定稿摘要」以维持滑动窗口。"
        )
    else:
        infos.append(f"- **滚动摘要窗口**：近期逐章摘要当前 {recent_summary_count} / 8 条。")

    preflight_parts: list[str] = []
    if warns:
        preflight_parts.append("### 同步前预警\n" + "\n".join(f"- ⚠️ {w}" for w in warns))
    else:
        preflight_parts.append("### 同步前结论\n- ✅ 未发现前置阻塞问题。")
    preflight_parts.append("### 本章基线概览\n" + "\n".join(infos))

    sections: list[str] = [
        f"# 章后同步上下文包（{book_dir.name} / {args.chapter} · mode=sync）",
        (
            "> ⚠️ **章后同步上下文（含 `author-truth.md`）**：仅限 `state-sync` 提取《状态变更提案》使用！\n"
            "> **严禁**用于 `chapter-draft` / `chapter-polish`；遵循「作者事实 vs. 派生投影」铁律——"
            "先输出只读 6 块提案，不得静默覆盖作者已手改的事实，冲突项必须显式标出由作者拍板。"
        ),
        "## [0] 同步前预检（Sync Preflight）\n" + "\n\n".join(preflight_parts),
    ]

    if beat_raw:
        sections.append(f"## [1] 本章细纲（{args.chapter}/beat.md）\n" + beat_raw)
    sections.append(f"## [2] 本章定稿正文（{args.chapter}/draft.md）\n" + draft_raw)

    author_truth = read_if_exists(book_dir / "tracking" / "author-truth.md")
    if author_truth:
        sections.append("## [3] 幕后真相账本（tracking/author-truth.md · 核对揭示状态）\n" + author_truth)

    reader_known = read_if_exists(book_dir / "tracking" / "reader-known.md")
    if reader_known:
        sections.append("## [4] 读者已知基线（tracking/reader-known.md）\n" + reader_known)

    foreshadow_raw = read_if_exists(book_dir / "tracking" / "foreshadowing.md")
    if foreshadow_raw:
        sections.append("## [5] 伏笔台账基线（tracking/foreshadowing.md · 触碰活跃伏笔务必同步 last_touched_ch）\n" + foreshadow_raw)

    char_state = read_if_exists(book_dir / "tracking" / "character-state.md")
    if char_state:
        sections.append("## [6] 角色动态快照与轨迹基线（tracking/character-state.md）\n" + char_state)

    if summary_raw:
        sections.append("## [7] 三层滚动摘要基线（tracking/rolling-summary.md）\n" + summary_raw)

    static_refs: list[str] = []
    char_index = read_if_exists(book_dir / "bible" / "characters" / "_index.md")
    if char_index:
        static_refs.append("### 角色索引（bible/characters/_index.md）\n" + char_index)
    glossary = read_if_exists(book_dir / "bible" / "glossary.md")
    if glossary:
        static_refs.append("### 专有名词表（bible/glossary.md）\n" + glossary)
    if static_refs:
        sections.append("## [8] 静态设定索引（用于 E 块词条锚定与新角色核对）\n" + "\n\n".join(static_refs))

    return "\n\n".join(sections) + "\n", sections, 0


def main() -> int:
    parser = argparse.ArgumentParser(description="组装指定章节的上下文（draft/polish 防剧透隔离；beat/sync 策划与同步）")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book 或 workspace/my-book）")
    parser.add_argument("chapter", help="章节目录名（如 ch002）")
    parser.add_argument(
        "--mode",
        choices=("draft", "polish", "beat", "sync"),
        default="draft",
        help="上下文模式：draft（默认，防剧透写稿）、polish（防剧透双轨审稿）、beat（策划预检，含真相）、sync（章后同步，含真相）",
    )
    parser.add_argument("--tail-chars", type=int, default=2000, help="每章前情衔接与本章已写末尾截取字数")
    parser.add_argument("--scene", type=int, default=0, help="可选：长章分段写作时标明当前要写的场景编号（如 3）")
    parser.add_argument("--resume", action="store_true", help="显式带入本章已有 draft.md 末尾与骨架用于续写")
    parser.add_argument(
        "--include-current-known",
        action="store_true",
        help="包含当前章已同步的 reader-known 条目（polish 模式下默认自动开启）",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="在 stderr 输出上下文工作集各区块字符占比与估算 Token 分布（不污染 stdout）",
    )
    parser.add_argument(
        "--budget-chars",
        type=int,
        default=-1,
        help="覆盖 .novel-kit.yaml 的 context.max_total_chars 工作集字符数预警上限（0 为关闭预警）",
    )
    parser.add_argument("--out", default="", help="可选：将上下文输出到指定文件")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    book_cfg, _, _ = load_book_config(book_dir)
    ctx_cfg = book_cfg.get("context", {}) if isinstance(book_cfg.get("context"), dict) else {}
    budget_chars = (
        args.budget_chars
        if args.budget_chars >= 0
        else int(ctx_cfg.get("max_total_chars", 18000) or 0)
    )

    if args.mode == "beat":
        output, beat_sections = build_beat_context(book_dir, args)
        emit_working_set_report(beat_sections, budget_chars=budget_chars, show_stats=args.stats, mode="beat")
        if args.out:
            Path(args.out).write_text(output, encoding="utf-8")
            print(f"已输出策划上下文至：{args.out}")
        else:
            print(output)
        return 0
    if args.mode == "sync":
        output, sync_sections, code = build_sync_context(book_dir, args)
        if code != 0:
            return code
        emit_working_set_report(sync_sections, budget_chars=budget_chars, show_stats=args.stats, mode="sync")
        if args.out:
            Path(args.out).write_text(output, encoding="utf-8")
            print(f"已输出同步上下文至：{args.out}")
        else:
            print(output)
        return 0

    beat_path = book_dir / "manuscript" / "chapters" / args.chapter / "beat.md"
    if not beat_path.exists():
        print(f"错误：找不到本章细纲 -> {beat_path}", file=sys.stderr)
        return 1

    beat_raw = beat_path.read_text(encoding="utf-8")
    meta, beat_body = parse_frontmatter(beat_raw)
    status = str(meta.get("status", "")).strip()
    if args.mode == "draft" and status not in ("beat_approved", "drafting", "drafted", "synced"):
        print(
            f"警告：{args.chapter}/beat.md 当前状态为 '{status or '未设置'}'，"
            "建议先通过 chapter-beat 拍板并改为 beat_approved 后再写正文。",
            file=sys.stderr,
        )

    cur_n = chapter_num(args.chapter)
    cast_ids = normalize_str_list(meta.get("cast"))
    pov_ids = normalize_str_list(meta.get("pov"))
    chars_meta = load_characters_meta(book_dir)

    # 尚未登场的角色（first_appearance > 当前章且未出现在本章 cast 中；包含其全部 aliases，同时豁免当前已出场角色名）
    present_tokens: set[str] = set()
    for cid in cast_ids:
        present_tokens |= character_identity_tokens(chars_meta.get(cid, {}), include_id=True)
    future_exact_tokens: set[str] = set()
    for cid, cinfo in chars_meta.items():
        fa = chapter_num(cinfo.get("first_appearance", ""))
        if fa > cur_n > 0 and cid not in cast_ids:
            future_exact_tokens |= character_identity_tokens(cinfo, include_id=True)
    future_exact_tokens -= present_tokens

    mode_label = "审稿润色上下文包" if args.mode == "polish" else "写稿上下文包"
    scene_banner = f" · 当前聚焦：场景 {args.scene}" if (args.mode == "draft" and args.scene > 0) else ""
    pov_banner = " / ".join(pov_ids) if pov_ids else "未指定"
    sections: list[str] = [
        f"# {mode_label}（{book_dir.name} / {args.chapter}{scene_banner} · mode={args.mode}）",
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

    # 1.5 可选技法 Skill（按 stage 加载 enabled_craft_skills）
    craft_sec = render_craft_skills_section(book_dir, book_cfg, stage=args.mode)
    if craft_sec:
        sections.append(craft_sec)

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
    include_current_known = args.include_current_known or args.mode == "polish"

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
            include_current=include_current_known,
        )
        sections.append("## [4] 读者已知事实（已按章节水位线过滤）\n" + filtered_rk)

    summary = read_if_exists(book_dir / "tracking" / "rolling-summary.md")
    if summary:
        sections.append("## [5] 滚动摘要\n" + filter_rolling_summary(summary, cur_n))

    char_state = read_if_exists(book_dir / "tracking" / "character-state.md")
    if char_state:
        filtered_state = filter_character_state(
            char_state,
            cast_ids,
            pov_ids,
            chars_meta,
            cur_n,
            include_current=include_current_known,
        )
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

    # 6. 前 1-2 章正文末尾衔接 + 本章已写段落前序骨架与末尾衔接（polish 模式不重复拼接截断版草稿）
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

    if args.mode == "draft":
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
        tail_title = "## [9] 前文末尾衔接" if args.mode == "polish" else "## [9] 前文与本章已写末尾衔接"
        sections.append(tail_title + "\n" + "\n\n".join(tail_blocks))

    # 7. 本章细纲（剥离 author-only 与旧版严禁说破中的剧透原文）
    safe_beat = sanitize_beat_for_draft(beat_body)
    scene_hint = (
        f"\n> **分段指令**：本次仅撰写 **场景 {args.scene}**，完成后立即暂停等待作者确认，勿抢写后续场景。\n\n"
        if (args.mode == "draft" and args.scene > 0)
        else ""
    )
    sections.append(f"## [10] 本章细纲（{args.chapter}/beat.md）\n" + scene_hint + safe_beat)

    # 8. polish 模式专属：冻结目标验收清单 + 已有 review.md 快照
    if args.mode == "polish":
        checklist = extract_beat_audit_checklist(safe_beat, f_ids)
        sections.append(
            "## [10.5] 本章冻结目标验收清单（供双轨审稿轨道 A 逐项 Quote 核查）\n" + checklist
        )
        review_path = chapters_root / args.chapter / "review.md"
        if review_path.exists():
            review_raw = review_path.read_text(encoding="utf-8").strip()
            if review_raw:
                sections.append(
                    f"## [11] 已有审稿意见快照（{args.chapter}/review.md · 供跨会话核对已勾选确认项）\n" + review_raw
                )

    output = "\n\n".join(sections) + "\n"
    emit_working_set_report(sections, budget_chars=budget_chars, show_stats=args.stats, mode=args.mode)
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
        print(f"已输出{mode_label}至：{args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
