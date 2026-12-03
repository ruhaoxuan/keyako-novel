#!/usr/bin/env python3
"""按确定性规则组装指定章节的写稿上下文，自动剥离作者真相、未登场角色与隐藏设定。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """解析轻量 YAML Frontmatter（支持标量与行内列表 [a, b]）。"""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not match:
        return {}, text
    raw_meta, body = match.group(1), match.group(2)
    meta: dict[str, object] = {}
    for line in raw_meta.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = re.sub(r"\s+#.*$", "", val).strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [item.strip().strip("'\"") for item in inner.split(",") if item.strip()]
            meta[key] = items
        else:
            meta[key] = val.strip("'\"")
    return meta, body


def strip_hidden_sections(md_text: str) -> str:
    """移除标题包含“隐藏”或“秘密”的二级小节（防剧透）。"""
    lines = md_text.splitlines()
    result: list[str] = []
    skipping = False
    for line in lines:
        if re.match(r"^##\s+", line):
            skipping = bool(re.search(r"(隐藏|秘密|Author Truth|Spoiler)", line, re.I))
        if not skipping:
            result.append(line)
    return "\n".join(result).strip()


def chapter_num(ch: str) -> int:
    m = re.search(r"(\d+)", str(ch or ""))
    return int(m.group(1)) if m else 0


def load_characters_meta(book_dir: Path) -> dict[str, dict[str, str]]:
    """读取全部角色卡的基础元数据（id / name / first_appearance）。"""
    chars: dict[str, dict[str, str]] = {}
    char_dir = book_dir / "bible" / "characters"
    if not char_dir.exists():
        return chars
    for f in sorted(char_dir.glob("*.md")):
        if f.name.startswith("_"):
            continue
        meta, _ = parse_frontmatter(f.read_text(encoding="utf-8"))
        cid = str(meta.get("id") or f.stem)
        chars[cid] = {
            "id": cid,
            "name": str(meta.get("name") or ""),
            "first_appearance": str(meta.get("first_appearance") or ""),
        }
    return chars


def filter_character_state(
    state_text: str,
    cast_ids: list[str],
    chars_meta: dict[str, dict[str, str]],
) -> str:
    """按本章 cast 过滤 character-state.md，仅保留出场角色的动态快照。"""
    cast_tokens: set[str] = set()
    for cid in cast_ids:
        cast_tokens.add(cid)
        cname = chars_meta.get(cid, {}).get("name", "")
        if cname:
            cast_tokens.add(cname)

    lines = state_text.splitlines()
    result: list[str] = []
    in_state_section = False
    keeping_entry = True
    kept_entries = 0

    for line in lines:
        if re.match(r"^##\s+", line):
            in_state_section = "角色实时状态" in line or "Character State" in line
            keeping_entry = True
            result.append(line)
            continue

        if in_state_section and re.match(r"^-\s+\*\*", line):
            keeping_entry = any(tok and tok in line for tok in cast_tokens)
            if keeping_entry:
                kept_entries += 1
                result.append(line)
            continue

        if not in_state_section or keeping_entry:
            result.append(line)

    if in_state_section and kept_entries == 0:
        result.append("- （本章 cast 暂无对应的动态快照记录）")
    return "\n".join(result).strip()


def filter_glossary(glossary_text: str, future_tokens: list[str]) -> str:
    """按 first_appearance 过滤 glossary.md 中尚未登场角色的词条行。"""
    if not future_tokens:
        return glossary_text
    filtered: list[str] = []
    for line in glossary_text.splitlines():
        stripped = line.strip()
        is_table_row = stripped.startswith("|") and not re.match(r"^\|[\s:\-|]+\|$", stripped)
        if is_table_row and "词条" not in stripped and any(tok in stripped for tok in future_tokens):
            continue
        filtered.append(line)
    return "\n".join(filtered).strip()


def extract_foreshadowing(ledger_text: str, ids: list[str]) -> str:
    """仅抽取本章涉及的伏笔条目，并剥离 author_truth 行。"""
    if not ids:
        return "（本章未指定触碰伏笔）"
    wanted = set(ids)
    blocks = re.split(r"(?=^##\s+)", ledger_text, flags=re.M)
    picked: list[str] = []
    for block in blocks:
        header = re.match(r"^##\s+([A-Za-z0-9_-]+)\s*\|", block.strip())
        if header and header.group(1) in wanted:
            safe_lines = [
                ln for ln in block.strip().splitlines()
                if not re.match(r"^\s*-\s*\*\*author_truth\*\*\s*:", ln, re.I)
            ]
            picked.append("\n".join(safe_lines))
    return "\n\n".join(picked) if picked else f"（未在台账中找到指定伏笔：{', '.join(ids)}）"


def read_if_exists(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def main() -> int:
    parser = argparse.ArgumentParser(description="组装指定章节的防剧透写稿上下文")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book 或 workspace/my-book）")
    parser.add_argument("chapter", help="章节目录名（如 ch002）")
    parser.add_argument("--tail-chars", type=int, default=2000, help="每章前情衔接与本章已写末尾截取字数")
    parser.add_argument("--out", default="", help="可选：将上下文输出到指定文件")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    beat_path = book_dir / "manuscript" / "chapters" / args.chapter / "beat.md"
    if not beat_path.exists():
        print(f"错误：找不到本章细纲 -> {beat_path}", file=sys.stderr)
        return 1

    beat_raw = beat_path.read_text(encoding="utf-8")
    meta, beat_body = parse_frontmatter(beat_raw)
    status = str(meta.get("status", ""))
    if status not in ("beat_approved", "drafted", "synced"):
        print(
            f"警告：{args.chapter}/beat.md 当前状态为 '{status or '未设置'}'，"
            "建议先通过 chapter-beat 拍板并改为 beat_approved 后再写正文。",
            file=sys.stderr,
        )

    cur_n = chapter_num(args.chapter)
    cast = meta.get("cast", [])
    cast_ids = cast if isinstance(cast, list) else []
    chars_meta = load_characters_meta(book_dir)

    # 尚未登场的角色（first_appearance > 当前章且未出现在本章 cast 中）
    future_tokens: list[str] = []
    for cid, cinfo in chars_meta.items():
        fa = chapter_num(cinfo.get("first_appearance", ""))
        if fa > cur_n and cid not in cast_ids:
            future_tokens.append(cid)
            if cinfo.get("name"):
                future_tokens.append(cinfo["name"])

    sections: list[str] = [
        f"# 写稿上下文包（{book_dir.name} / {args.chapter}）",
        "> 本上下文由 pack_context.py 自动装配，已隔离 `author-truth.md`、后续大纲、未登场角色及隐藏设定。",
    ]

    # 1. 创作宪法
    constitution = read_if_exists(book_dir / "constitution.md")
    if constitution:
        sections.append("## [1] 创作宪法\n" + constitution)

    # 2. 世界观公开部分与专有名词（按 first_appearance 过滤未登场角色词条）
    world_raw = read_if_exists(book_dir / "bible" / "world.md")
    if world_raw:
        sections.append("## [2] 世界观公开背景\n" + strip_hidden_sections(world_raw))
    glossary = read_if_exists(book_dir / "bible" / "glossary.md")
    if glossary:
        sections.append("## [3] 专有名词表\n" + filter_glossary(glossary, future_tokens))

    # 3. 读者已知、滚动摘要与按 cast 过滤后的角色动态快照
    reader_known = read_if_exists(book_dir / "tracking" / "reader-known.md")
    if reader_known:
        sections.append("## [4] 读者已知事实\n" + reader_known)
    summary = read_if_exists(book_dir / "tracking" / "rolling-summary.md")
    if summary:
        sections.append("## [5] 双层滚动摘要\n" + summary)
    char_state = read_if_exists(book_dir / "tracking" / "character-state.md")
    if char_state:
        filtered_state = filter_character_state(char_state, cast_ids, chars_meta)
        sections.append("## [6] 角色当前动态快照（仅含本章 cast）\n" + filtered_state)

    # 4. 本章出场角色卡（仅加载 cast，并剥离隐藏小节）
    char_blocks: list[str] = []
    for cid in cast_ids:
        cpath = book_dir / "bible" / "characters" / f"{cid}.md"
        if cpath.exists():
            _, cbody = parse_frontmatter(cpath.read_text(encoding="utf-8"))
            char_blocks.append(f"### 角色卡：{cid}\n" + strip_hidden_sections(cbody))
        else:
            char_blocks.append(f"### 角色卡：{cid}\n（警告：未找到角色卡文件 {cpath.name}）")
    if char_blocks:
        sections.append("## [7] 本章出场角色卡（含声线与动作外化）\n" + "\n\n".join(char_blocks))

    # 5. 本章涉及伏笔（仅公开面）
    f_touch = meta.get("foreshadowing_touch", [])
    f_ids = f_touch if isinstance(f_touch, list) else []
    ledger = read_if_exists(book_dir / "tracking" / "foreshadowing.md")
    sections.append("## [8] 本章涉及伏笔（读者可见面）\n" + extract_foreshadowing(ledger, f_ids))

    # 6. 前 1-2 章正文末尾衔接 + 本章已写段落末尾衔接（支持长章分段续写）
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
    if cur_draft.exists():
        cur_content = cur_draft.read_text(encoding="utf-8").strip()
        if cur_content:
            cur_tail = cur_content[-args.tail_chars :] if len(cur_content) > args.tail_chars else cur_content
            tail_blocks.append(f"### 本章（{args.chapter}）已写段落末尾衔接（分段续写用）\n{cur_tail}")
    if tail_blocks:
        sections.append("## [9] 前文与本章已写末尾衔接\n" + "\n\n".join(tail_blocks))

    # 7. 本章细纲
    sections.append(f"## [10] 本章细纲（{args.chapter}/beat.md）\n" + beat_body.strip())

    output = "\n\n".join(sections) + "\n"
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
        print(f"已输出写稿上下文至：{args.out}")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
