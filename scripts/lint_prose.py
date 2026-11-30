#!/usr/bin/env python3
"""扫描指定章节正文中的高频 AI 腔、套话与常见句式问题（零第三方依赖）。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_CLICHES = [
    "深吸一口气",
    "命运的齿轮",
    "没有人知道",
    "一切才刚刚开始",
    "眼神中闪过一丝",
    "嘴角勾起一抹",
    "空气仿佛凝固",
    "心中五味杂陈",
    "缓缓说道",
    "微微一笑",
]

STRUCTURAL_PATTERNS: list[tuple[str, str]] = [
    ("not-but-cliche", r"不是[^，。！？\n]{1,18}[，,]而是"),
    ("voice-contrast", r"声音不大[，,]却"),
    ("em-dash-overuse", r"——[^。\n]*——"),
]


def load_custom_blacklist(constitution_path: Path) -> list[str]:
    if not constitution_path.exists():
        return []
    lines = constitution_path.read_text(encoding="utf-8").splitlines()
    in_section = False
    words: list[str] = []
    for line in lines:
        if re.match(r"^##\s+", line):
            in_section = "黑名单" in line or "AI 腔" in line
            continue
        if in_section:
            m = re.match(r"^\s*-\s+(.+)$", line)
            if m:
                word = m.group(1).strip()
                if word:
                    words.append(word)
    return words


def main() -> int:
    parser = argparse.ArgumentParser(description="扫描指定章节正文的高频 AI 腔与套话")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book）")
    parser.add_argument("chapter", help="章节目录名（如 ch001）")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    draft_path = book_dir / "manuscript" / "chapters" / args.chapter / "draft.md"
    if not draft_path.exists():
        print(f"错误：找不到正文文件 -> {draft_path}", file=sys.stderr)
        return 1

    blacklist = list(dict.fromkeys(DEFAULT_CLICHES + load_custom_blacklist(book_dir / "constitution.md")))
    text = draft_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    hits: list[tuple[int, str, str]] = []
    for idx, line in enumerate(lines, start=1):
        for phrase in blacklist:
            if phrase in line:
                hits.append((idx, f"blacklist:{phrase}", line.strip()))
        for rule_name, pattern in STRUCTURAL_PATTERNS:
            if re.search(pattern, line):
                hits.append((idx, f"pattern:{rule_name}", line.strip()))

    char_count = len(re.sub(r"\s+", "", text))
    print(f"去味扫描完成：{book_dir.name}/{args.chapter}/draft.md（净字数 {char_count}，命中 {len(hits)} 处）")
    for line_no, tag, snippet in hits:
        preview = snippet[:48] + ("…" if len(snippet) > 48 else "")
        print(f"  L{line_no:<4d} [{tag}] {preview}")
    if not hits:
        print("  [OK] 未命中已知 AI 腔黑名单或高频套话句式。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
