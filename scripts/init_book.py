#!/usr/bin/env python3
"""在 workspace/<book-slug>/ 下初始化一本新书的完整目录结构（零第三方依赖）。"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_WORKSPACE = REPO_ROOT / "workspace"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="初始化一本新书的目录结构（默认写入 workspace/<book-slug>/）"
    )
    parser.add_argument("slug", help="书稿目录名（建议使用英文/拼音短横线，如 silent-harbor）")
    parser.add_argument("--title", default="", help="小说书名（默认与 slug 相同）")
    parser.add_argument("--genre", default="待定", help="小说题材")
    parser.add_argument(
        "--dest",
        default="",
        help="自定义目标路径（默认 workspace/<slug>）",
    )
    parser.add_argument(
        "--git",
        action="store_true",
        help="为新书目录单独执行 git init，开启双 Git 隔离",
    )
    args = parser.parse_args()

    target_dir = Path(args.dest).resolve() if args.dest else (DEFAULT_WORKSPACE / args.slug)
    if target_dir.exists():
        print(f"错误：目标目录已存在 -> {target_dir}", file=sys.stderr)
        return 1

    if not TEMPLATES_DIR.exists():
        print(f"错误：未找到模板目录 -> {TEMPLATES_DIR}", file=sys.stderr)
        return 1

    shutil.copytree(TEMPLATES_DIR, target_dir)

    title = args.title.strip() or args.slug
    config_path = target_dir / ".novel-kit.yaml"
    if config_path.exists():
        text = config_path.read_text(encoding="utf-8")
        text = text.replace("book_slug: my-novel", f"book_slug: {args.slug}")
        text = text.replace("title: 未命名作品", f"title: {title}")
        text = text.replace("genre: 待定", f"genre: {args.genre}")
        config_path.write_text(text, encoding="utf-8")

    # 在新书目录内添加基础 .gitignore，防止内层 Git 误提交系统临时文件
    book_gitignore = target_dir / ".gitignore"
    if not book_gitignore.exists():
        book_gitignore.write_text(".DS_Store\nThumbs.db\n*.swp\n", encoding="utf-8")

    print(f"已初始化新书目录：{target_dir}")

    if args.git:
        try:
            subprocess.run(["git", "init"], cwd=target_dir, check=True, capture_output=True)
            print(f"已在书稿目录内完成独立 git init：{target_dir}")
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            print(f"警告：内层 git init 失败（不影响目录使用）：{exc}", file=sys.stderr)

    print("\n下一步建议：")
    print(f"  1. 打开 AI 助手，触发 skills/book-init/SKILL.md，针对 {target_dir.name} 共创故事核与大纲")
    print(f"  2. 随时往 {target_dir / 'ideas/inbox.md'} 记录碎片灵感")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
