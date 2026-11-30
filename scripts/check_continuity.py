#!/usr/bin/env python3
"""确定性连续性校验门禁：检查死人复活、角色卡缺失、伏笔时间倒置或逾期、未批先写。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def parse_frontmatter(text: str) -> dict[str, object]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not match:
        return {}
    meta: dict[str, object] = {}
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = re.sub(r"\s+#.*$", "", val).strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [x.strip().strip("'\"") for x in inner.split(",") if x.strip()]
        else:
            meta[key] = val.strip("'\"")
    return meta


def ch_num(ch: str) -> int:
    m = re.search(r"(\d+)", str(ch or ""))
    return int(m.group(1)) if m else 0


def parse_foreshadowing(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    blocks = re.split(r"(?=^##\s+)", text, flags=re.M)
    items: dict[str, dict[str, str]] = {}
    for block in blocks:
        m = re.match(r"^##\s+([A-Za-z0-9_-]+)\s*\|\s*(.+)", block.strip())
        if not m:
            continue
        fid = m.group(1)
        info: dict[str, str] = {"title": m.group(2).strip()}
        for ln in block.splitlines()[1:]:
            kv = re.match(r"^\s*-\s*\*\*([a-zA-Z0-9_]+)\*\*\s*:\s*(.*)$", ln)
            if kv:
                val = re.sub(r"\s+#.*$", "", kv.group(2)).strip()
                info[kv.group(1)] = val
        items[fid] = info
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description="运行全书连续性检查门禁")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book）")
    parser.add_argument("--strict", action="store_true", help="将 warning 也视为失败退出码")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    if not book_dir.exists():
        print(f"错误：找不到书稿目录 -> {book_dir}", file=sys.stderr)
        return 1

    errors: list[str] = []
    warnings: list[str] = []

    # 1. 加载角色卡
    chars: dict[str, dict[str, object]] = {}
    char_dir = book_dir / "bible" / "characters"
    if char_dir.exists():
        for f in sorted(char_dir.glob("*.md")):
            if f.name.startswith("_"):
                continue
            meta = parse_frontmatter(f.read_text(encoding="utf-8"))
            cid = str(meta.get("id") or f.stem)
            chars[cid] = meta

    # 2. 加载伏笔台账
    foreshadows = parse_foreshadowing(book_dir / "tracking" / "foreshadowing.md")

    # 3. 扫描所有章节
    chapters_dir = book_dir / "manuscript" / "chapters"
    chapter_dirs = (
        sorted(
            [d for d in chapters_dir.iterdir() if d.is_dir() and re.match(r"^ch\d+$", d.name)],
            key=lambda p: ch_num(p.name),
        )
        if chapters_dir.exists()
        else []
    )

    latest_ch_num = max((ch_num(d.name) for d in chapter_dirs), default=0)

    for cdir in chapter_dirs:
        cname = cdir.name
        cnum = ch_num(cname)
        beat_file = cdir / "beat.md"
        draft_file = cdir / "draft.md"

        if not beat_file.exists():
            warnings.append(f"{cname}: 缺少 beat.md 细纲文件")
            continue

        meta = parse_frontmatter(beat_file.read_text(encoding="utf-8"))
        status = str(meta.get("status", ""))
        pov = str(meta.get("pov", ""))
        cast = meta.get("cast", [])
        cast_ids = cast if isinstance(cast, list) else []
        f_touch = meta.get("foreshadowing_touch", [])
        f_ids = f_touch if isinstance(f_touch, list) else []

        if draft_file.exists() and status == "beat_draft":
            warnings.append(f"{cname}: 已存在 draft.md，但 beat.md 状态仍为 beat_draft")

        if pov and pov not in cast_ids:
            warnings.append(f"{cname}: 视角角色 pov='{pov}' 未列入 cast 中")

        for cid in cast_ids:
            if cid not in chars:
                errors.append(f"{cname}: cast 中引用的角色 '{cid}' 缺少角色卡文件")
                continue
            cmeta = chars[cid]
            death_ch = str(cmeta.get("death_chapter", ""))
            if str(cmeta.get("status", "")) == "dead" and death_ch and cnum > ch_num(death_ch):
                errors.append(
                    f"{cname}: 角色 '{cid}' 已于 {death_ch} 死亡，却再次出现在 cast 中"
                    "（若是回忆/提及请移至 mentions）"
                )

        for fid in f_ids:
            if fid not in foreshadows:
                warnings.append(f"{cname}: foreshadowing_touch 引用了未登记的伏笔 ID '{fid}'")

    # 4. 检查伏笔生命周期逻辑
    for fid, info in foreshadows.items():
        status = info.get("status", "")
        planted = ch_num(info.get("planted_ch", ""))
        target = ch_num(info.get("target_ch", ""))
        resolved = ch_num(info.get("resolved_ch", ""))

        if status == "resolved" and planted and resolved and resolved < planted:
            errors.append(f"伏笔 {fid}: 回收章({info.get('resolved_ch')})早于埋设章({info.get('planted_ch')})")
        if status == "active" and target and latest_ch_num > target:
            warnings.append(
                f"伏笔 {fid}（{info.get('title', '')}）已逾期：计划 {info.get('target_ch')} 回收，"
                f"当前已推进至 ch{latest_ch_num:03d}"
            )

    # 5. 输出报告
    print(f"连续性检查完成：{book_dir.name}（共扫描 {len(chapter_dirs)} 章、{len(chars)} 张角色卡、{len(foreshadows)} 条伏笔）")
    for e in errors:
        print(f"  [ERROR] {e}")
    for w in warnings:
        print(f"  [WARN]  {w}")
    if not errors and not warnings:
        print("  [OK] 未发现连续性错误或警告。")

    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
