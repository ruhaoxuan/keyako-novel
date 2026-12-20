#!/usr/bin/env python3
"""全书进度、字数偏差、审稿与伏笔健康度总览仪表盘（纯 Python 3 标准库，零依赖）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _lib import (  # noqa: E402
    chapter_num,
    foreshadowing_last_touch_num,
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_foreshadowing,
    parse_frontmatter,
    strip_markdown_for_count,
)


def collect_book_stats(book_dir: Path) -> dict[str, Any]:
    book_cfg, _, _ = load_book_config(book_dir)
    default_target = int(book_cfg.get("word_target_per_chapter", 2500) or 0)
    fs_cfg = book_cfg.get("foreshadowing", {}) if isinstance(book_cfg.get("foreshadowing"), dict) else {}
    dormant_threshold = int(fs_cfg.get("dormant_chapters", 15) or 0)

    chapters_root = book_dir / "manuscript" / "chapters"
    chapter_dirs = (
        sorted(
            [d for d in chapters_root.iterdir() if d.is_dir() and re.match(r"^ch\d+$", d.name)],
            key=lambda p: chapter_num(p.name),
        )
        if chapters_root.exists()
        else []
    )

    chapter_rows: list[dict[str, Any]] = []
    total_chars = 0
    written_count = 0
    synced_count = 0
    pending_reviews: list[str] = []
    latest_written_ch = 0
    latest_synced_ch = 0

    for cdir in chapter_dirs:
        cname = cdir.name
        cnum = chapter_num(cname)
        beat_file = cdir / "beat.md"
        draft_file = cdir / "draft.md"
        review_file = cdir / "review.md"

        bmeta: dict[str, Any] = {}
        if beat_file.exists():
            bmeta, _ = parse_frontmatter(beat_file.read_text(encoding="utf-8"))

        rmeta: dict[str, Any] = {}
        if review_file.exists():
            rmeta, _ = parse_frontmatter(review_file.read_text(encoding="utf-8"))

        bstatus = str(bmeta.get("status", "")).strip() or ("missing_beat" if not beat_file.exists() else "unset")
        rstatus = str(rmeta.get("status", "")).strip() if review_file.exists() else "-"
        if rstatus == "pending_confirmation":
            pending_reviews.append(cname)

        title = str(bmeta.get("title", "")).strip() or "-"
        pov_list = normalize_str_list(bmeta.get("pov"))
        word_target = int(bmeta.get("word_target") or default_target or 0)

        net_chars = 0
        if draft_file.exists():
            net_chars = len(strip_markdown_for_count(draft_file.read_text(encoding="utf-8")))
            if net_chars > 0:
                written_count += 1
                total_chars += net_chars
                latest_written_ch = max(latest_written_ch, cnum)
        elif bstatus in ("drafting", "drafted", "synced"):
            latest_written_ch = max(latest_written_ch, cnum)

        if bstatus == "synced":
            synced_count += 1
            latest_synced_ch = max(latest_synced_ch, cnum)

        deviation_pct: float | None = None
        if word_target > 0 and net_chars > 0:
            deviation_pct = round(((net_chars - word_target) / float(word_target)) * 100.0, 1)

        chapter_rows.append(
            {
                "chapter": cname,
                "title": title,
                "beat_status": bstatus,
                "review_status": rstatus,
                "net_chars": net_chars,
                "word_target": word_target,
                "deviation_pct": deviation_pct,
                "pov": pov_list,
            }
        )

    # 角色卡概况
    chars_meta = load_characters_meta(book_dir)
    char_status_counts: Counter[str] = Counter()
    for cinfo in chars_meta.values():
        st = str(cinfo.get("status", "")).strip().lower() or "unspecified"
        char_status_counts[st] += 1

    # 伏笔健康度
    foreshadows = parse_foreshadowing(book_dir / "tracking" / "foreshadowing.md")
    fs_counts: Counter[str] = Counter()
    overdue_ids: list[str] = []
    dormant_ids: list[str] = []
    unplanted_due_ids: list[str] = []

    for fid, info in foreshadows.items():
        st = str(info.get("status", "")).strip().lower() or "unspecified"
        fs_counts[st] += 1
        planted = chapter_num(info.get("planted_ch", ""))
        target = chapter_num(info.get("target_ch", ""))
        if st == "active":
            if target and latest_written_ch > target:
                overdue_ids.append(fid)
            elif dormant_threshold > 0 and latest_written_ch > 0:
                last_touch = foreshadowing_last_touch_num(info)
                if last_touch > 0 and (latest_written_ch - last_touch) >= dormant_threshold:
                    dormant_ids.append(fid)
        elif st == "unplanted":
            if planted and latest_synced_ch >= planted:
                unplanted_due_ids.append(fid)

    avg_chars = round(total_chars / written_count) if written_count else 0

    return {
        "book": {
            "slug": book_cfg.get("book_slug") or book_dir.name,
            "title": book_cfg.get("title") or book_dir.name,
            "genre": book_cfg.get("genre") or "待定",
            "pov": book_cfg.get("pov") or "待定",
            "word_target_per_chapter": default_target,
        },
        "summary": {
            "total_chapter_dirs": len(chapter_rows),
            "written_chapters": written_count,
            "synced_chapters": synced_count,
            "total_net_chars": total_chars,
            "avg_net_chars_per_written_chapter": avg_chars,
            "pending_review_chapters": pending_reviews,
        },
        "chapters": chapter_rows,
        "characters": {
            "total": len(chars_meta),
            "by_status": dict(char_status_counts),
        },
        "foreshadowing": {
            "total": len(foreshadows),
            "by_status": dict(fs_counts),
            "unplanted_due": unplanted_due_ids,
            "overdue": overdue_ids,
            "dormant": dormant_ids,
            "dormant_threshold": dormant_threshold,
        },
    }


def render_markdown_report(data: dict[str, Any]) -> str:
    bk = data["book"]
    sm = data["summary"]
    ch_rows = data["chapters"]
    ch_meta = data["characters"]
    fs = data["foreshadowing"]

    lines: list[str] = [
        f"# 书稿进度与健康度总览：{bk['title']}（`{bk['slug']}`）",
        "",
        "## 一、核心进度",
        f"- **题材 / 视角**：{bk['genre']} / {bk['pov']}",
        f"- **章节统计**：共 {sm['total_chapter_dirs']} 章目录（已动笔 {sm['written_chapters']} 章 · 已定稿同步 {sm['synced_chapters']} 章）",
        f"- **全书净字数**：{sm['total_net_chars']:,} 字（已写章均 {sm['avg_net_chars_per_written_chapter']:,} 字；默认单章目标 {bk['word_target_per_chapter']:,} 字）",
    ]
    if sm["pending_review_chapters"]:
        lines.append(f"- **待确认审稿快照**：{', '.join(sm['pending_review_chapters'])}（`review.md` 处于 `pending_confirmation`）")

    lines.extend(["", "## 二、逐章状态与字数矩阵"])
    if not ch_rows:
        lines.append("- （暂无章节目录）")
    else:
        lines.append("| 章节 | 标题 | beat 状态 | review 状态 | 净字数 | 目标 | 偏差 | POV |")
        lines.append("| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |")
        for r in ch_rows:
            dev_str = (
                f"{r['deviation_pct']:+.1f}%"
                if isinstance(r["deviation_pct"], (int, float))
                else "-"
            )
            pov_str = ", ".join(r["pov"]) if r["pov"] else "-"
            lines.append(
                f"| `{r['chapter']}` | {r['title']} | `{r['beat_status']}` | `{r['review_status']}` "
                f"| {r['net_chars']:,} | {r['word_target']:,} | {dev_str} | {pov_str} |"
            )

    fs_by = fs["by_status"]
    lines.extend(
        [
            "",
            "## 三、伏笔与角色健康度",
            (
                f"- **伏笔台账（共 {fs['total']} 条）**："
                f"candidate={fs_by.get('candidate', 0)} · "
                f"unplanted={fs_by.get('unplanted', 0)} · "
                f"active={fs_by.get('active', 0)} · "
                f"resolved={fs_by.get('resolved', 0)} · "
                f"dropped={fs_by.get('dropped', 0)}"
            ),
            f"- **伏笔风险项**：漏埋 {len(fs['unplanted_due'])} 条（{', '.join(fs['unplanted_due']) or '无'}）"
            f" · 逾期 {len(fs['overdue'])} 条（{', '.join(fs['overdue']) or '无'}）"
            f" · 长期沉寂（≥{fs['dormant_threshold']}章）{len(fs['dormant'])} 条（{', '.join(fs['dormant']) or '无'}）",
            (
                f"- **角色卡（共 {ch_meta['total']} 张）**："
                + (
                    " · ".join(f"{k}={v}" for k, v in sorted(ch_meta["by_status"].items()))
                    if ch_meta["by_status"]
                    else "无"
                )
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="统计并展示全书进度、字数偏差、审稿与伏笔健康度")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book 或 workspace/my-book）")
    parser.add_argument("--json", action="store_true", dest="as_json", help="以 JSON 格式输出统计结果")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    if not book_dir.exists():
        print(f"错误：找不到书稿目录 -> {book_dir}", file=sys.stderr)
        return 1

    data = collect_book_stats(book_dir)
    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render_markdown_report(data), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
