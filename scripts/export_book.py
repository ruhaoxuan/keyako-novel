#!/usr/bin/env python3
"""将书稿各章 draft.md 合并导出为可阅读或可发书的整本 Markdown / 纯文本 TXT（零第三方依赖）。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _lib import (  # noqa: E402
    chapter_num,
    load_book_config,
    parse_frontmatter,
    strip_markdown_for_count,
    strip_spoiler_comments,
)


def clean_draft_body(raw_text: str, fmt: str) -> str:
    """清理正文中的 Frontmatter、HTML 注释，并在 txt 模式下移除 Markdown 标记。"""
    _, body = parse_frontmatter(raw_text)
    body = strip_spoiler_comments(body)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)

    lines = body.splitlines()
    # 若正文首行本身已带与章节标题重复的一级标题，在导出时去掉以免双标题
    if lines and re.match(r"^#\s+", lines[0].strip()):
        lines = lines[1:]

    if fmt == "txt":
        cleaned: list[str] = []
        for ln in lines:
            s = ln.strip()
            if re.match(r"^(?:---|\*\*\*|___)\s*$", s):
                cleaned.append("")
                continue
            m_head = re.match(r"^#{1,6}\s+(.+)$", s)
            if m_head:
                cleaned.append(m_head.group(1).strip())
                continue
            # 去掉轻量行内强调标记（保留正文标点与中文引号）
            txt_ln = re.sub(r"\*\*(.+?)\*\*", r"\1", ln)
            txt_ln = re.sub(r"`([^`]+)`", r"\1", txt_ln)
            cleaned.append(txt_ln)
        body = "\n".join(cleaned)
    else:
        body = "\n".join(lines)

    return re.sub(r"\n{3,}", "\n\n", body).strip()


def export_book(
    book_dir: Path,
    fmt: str = "md",
    from_ch: str = "",
    to_ch: str = "",
    only_synced: bool = False,
) -> tuple[str, int, int]:
    """合并导出指定范围内的章节正文，返回 (导出全文, 导出章数, 净字数合计)。"""
    book_cfg, _, _ = load_book_config(book_dir)
    book_title = str(book_cfg.get("title") or book_dir.name).strip()

    min_n = chapter_num(from_ch) if from_ch else 0
    max_n = chapter_num(to_ch) if to_ch else 0

    chapters_root = book_dir / "manuscript" / "chapters"
    chapter_dirs = (
        sorted(
            [d for d in chapters_root.iterdir() if d.is_dir() and re.match(r"^ch\d+$", d.name)],
            key=lambda p: chapter_num(p.name),
        )
        if chapters_root.exists()
        else []
    )

    blocks: list[str] = []
    if fmt == "md":
        blocks.append(f"# {book_title}")
    else:
        blocks.append(book_title)

    exported_count = 0
    total_chars = 0

    for cdir in chapter_dirs:
        cnum = chapter_num(cdir.name)
        if min_n > 0 and cnum < min_n:
            continue
        if max_n > 0 and cnum > max_n:
            continue

        draft_file = cdir / "draft.md"
        if not draft_file.exists():
            continue

        beat_file = cdir / "beat.md"
        bmeta: dict[str, object] = {}
        if beat_file.exists():
            bmeta, _ = parse_frontmatter(beat_file.read_text(encoding="utf-8"))

        if only_synced and str(bmeta.get("status", "")).strip() != "synced":
            continue

        raw_draft = draft_file.read_text(encoding="utf-8")
        cleaned = clean_draft_body(raw_draft, fmt=fmt)
        if not cleaned:
            continue

        ch_title = str(bmeta.get("title", "")).strip()
        if fmt == "md":
            heading = f"## 第 {cnum} 章：{ch_title}" if ch_title else f"## 第 {cnum} 章"
        else:
            heading = f"第 {cnum} 章 {ch_title}" if ch_title else f"第 {cnum} 章"

        blocks.append(f"{heading}\n\n{cleaned}")
        exported_count += 1
        total_chars += len(strip_markdown_for_count(raw_draft))

    sep = "\n\n---\n\n" if fmt == "md" else "\n\n\n"
    if len(blocks) == 1:
        output = blocks[0] + "\n"
    else:
        output = blocks[0] + "\n\n" + sep.join(blocks[1:]) + "\n"
    return output, exported_count, total_chars


def main() -> int:
    parser = argparse.ArgumentParser(description="将各章 draft.md 合并导出为整本 Markdown 或纯文本 TXT")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book 或 workspace/my-book）")
    parser.add_argument("--format", choices=("md", "txt"), default="md", dest="fmt", help="导出格式：md（默认）或 txt")
    parser.add_argument("--from", default="", dest="from_ch", help="起始章节（如 ch001）")
    parser.add_argument("--to", default="", dest="to_ch", help="结束章节（如 ch010）")
    parser.add_argument("--only-synced", action="store_true", help="仅导出 beat.md 状态为 synced 的已定稿章节")
    parser.add_argument("--out", default="", help="输出文件路径（留空则打印到标准输出）")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    if not book_dir.exists():
        print(f"错误：找不到书稿目录 -> {book_dir}", file=sys.stderr)
        return 1

    output, count, total_chars = export_book(
        book_dir=book_dir,
        fmt=args.fmt,
        from_ch=args.from_ch,
        to_ch=args.to_ch,
        only_synced=args.only_synced,
    )
    if count == 0:
        print("错误：未找到符合条件的章节 draft.md 可供导出。", file=sys.stderr)
        return 1

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"已导出 {count} 章（净字数 {total_chars:,} 字，格式 {args.fmt}）至：{out_path}")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
