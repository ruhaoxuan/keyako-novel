#!/usr/bin/env python3
"""扫描指定章节正文中的高频 AI 腔、换皮套话、视角越界与高频修饰词过载（零第三方依赖）。"""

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
    ("breath-variant", r"(?:极轻|轻轻|悄悄|微微|缓缓)地?(?:吸|呼|吐)了?一口?气"),
    ("translationese-degree", r"(?:熟门熟路|熟悉|亲密|默契)的?程度"),
    ("pov-camera-hint", r"(?:神色|表情|脸上)看不出(?:什么|半点)?(?:波动|异样|情绪)"),  # 仅提示核对：日常滑出宜改，关键问话刻意留白可忽略
]

# 每千字高频修饰词密度阈值（超过即预警，防止 AI 复读“轻轻/微微”）
DENSITY_LIMITS: list[tuple[str, float]] = [
    ("轻", 4.5),
    ("微", 3.5),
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
    parser = argparse.ArgumentParser(description="扫描指定章节正文的高频 AI 腔、视角越界与修饰词过载")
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
    density_warns: list[str] = []
    if char_count >= 500:
        for ch, max_per_k in DENSITY_LIMITS:
            cnt = text.count(ch)
            per_k = cnt / (char_count / 1000.0)
            if per_k > max_per_k:
                density_warns.append(
                    f"高频修饰词「{ch}」过载：共 {cnt} 次（{per_k:.1f} 次/千字，建议 ≤ {max_per_k}）"
                )

    print(
        f"去味扫描完成：{book_dir.name}/{args.chapter}/draft.md"
        f"（净字数 {char_count}，规则命中 {len(hits)} 处，密度预警 {len(density_warns)} 项）"
    )
    for line_no, tag, snippet in hits:
        preview = snippet[:48] + ("…" if len(snippet) > 48 else "")
        print(f"  L{line_no:<4d} [{tag}] {preview}")
    for warn in density_warns:
        print(f"  [WARN] {warn}")
    if not hits and not density_warns:
        print("  [OK] 未命中已知 AI 腔黑名单、视角越界或修饰词过载。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
