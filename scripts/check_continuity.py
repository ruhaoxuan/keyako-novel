#!/usr/bin/env python3
"""确定性连续性校验门禁：检查配置版本、死人复活、角色卡与索引缺失、多视角校验、跨章断层、伏笔生命周期与未批先写。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _lib import (  # noqa: E402
    SUPPORTED_SCHEMA_VERSIONS,
    VALID_BEAT_STATUSES,
    VALID_FORESHADOW_STATUSES,
    VALID_REVIEW_STATUSES,
    chapter_num,
    foreshadowing_last_touch_num,
    iter_configured_craft_skills,
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_foreshadowing,
    parse_frontmatter,
    resolve_craft_skill_path,
)


def parse_character_index_ids(index_path: Path) -> set[str]:
    """解析 bible/characters/_index.md 表格中的已登记角色 ID。"""
    if not index_path.exists():
        return set()
    ids: set[str] = set()
    for line in index_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or re.match(r"^\|[\s:\-|]+\|$", stripped):
            continue
        cols = [c.strip().strip("`") for c in stripped.strip("|").split("|")]
        if cols and cols[0] and cols[0] not in ("ID", "id", "（示例）"):
            ids.add(cols[0])
    return ids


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

    # 0. 检查 .novel-kit.yaml 配置与 schema_version
    book_cfg, raw_cfg, cfg_exists = load_book_config(book_dir)
    if not cfg_exists:
        warnings.append("缺少 .novel-kit.yaml 配置文件，已使用默认引擎配置")
    else:
        sv = raw_cfg.get("schema_version")
        if sv not in SUPPORTED_SCHEMA_VERSIONS:
            errors.append(
                f".novel-kit.yaml 的 schema_version={sv!r} 不受当前引擎支持"
                f"（支持版本：{sorted(SUPPORTED_SCHEMA_VERSIONS)}）"
            )
        configured_skills, invalid_stages = iter_configured_craft_skills(book_cfg)
        for bad_stage in invalid_stages:
            warnings.append(
                f".novel-kit.yaml 的 enabled_craft_skills 包含未识别阶段键 '{bad_stage}'"
                "（允许值：all / beat / draft / polish）"
            )
        for sname in configured_skills:
            if not resolve_craft_skill_path(book_dir, REPO_ROOT, sname):
                warnings.append(
                    f".novel-kit.yaml 启用了可选技法 '{sname}'，但未在 local-skills/ 或引擎 skills/ 中找到对应文件"
                )

    # 1. 加载角色卡并核对 _index.md 一致性及别名冲突
    chars = load_characters_meta(book_dir)
    index_path = book_dir / "bible" / "characters" / "_index.md"
    if index_path.exists():
        indexed_ids = parse_character_index_ids(index_path)
        for cid in chars:
            if cid not in indexed_ids:
                warnings.append(f"角色卡 '{cid}' 未登记在 bible/characters/_index.md 索引表中")

    alias_owners: dict[str, list[str]] = {}
    for cid, cinfo in chars.items():
        for alias in normalize_str_list(cinfo.get("aliases")):
            alias_owners.setdefault(alias, []).append(cid)
    for alias, owners in alias_owners.items():
        if len(owners) > 1:
            warnings.append(
                f"角色别名冲突：'{alias}' 同时绑定在多个角色卡中（{', '.join(owners)}），可能导致过滤与关联歧义"
            )

    # 2. 加载伏笔台账
    foreshadows = parse_foreshadowing(book_dir / "tracking" / "foreshadowing.md")

    # 3. 扫描所有章节
    chapters_dir = book_dir / "manuscript" / "chapters"
    chapter_dirs = (
        sorted(
            [d for d in chapters_dir.iterdir() if d.is_dir() and re.match(r"^ch\d+$", d.name)],
            key=lambda p: chapter_num(p.name),
        )
        if chapters_dir.exists()
        else []
    )

    latest_written_ch = 0
    latest_synced_ch = 0
    chapter_states: list[tuple[int, str, str, bool]] = []

    for cdir in chapter_dirs:
        cname = cdir.name
        cnum = chapter_num(cname)
        beat_file = cdir / "beat.md"
        draft_file = cdir / "draft.md"

        if not beat_file.exists():
            warnings.append(f"{cname}: 缺少 beat.md 细纲文件")
            if draft_file.exists():
                latest_written_ch = max(latest_written_ch, cnum)
            continue

        meta, _ = parse_frontmatter(beat_file.read_text(encoding="utf-8"))
        declared_ch = str(meta.get("chapter", "")).strip()
        status = str(meta.get("status", "")).strip()
        pov_ids = normalize_str_list(meta.get("pov"))
        cast_ids = normalize_str_list(meta.get("cast"))
        mention_ids = normalize_str_list(meta.get("mentions"))
        f_ids = normalize_str_list(meta.get("foreshadowing_touch"))

        if declared_ch and declared_ch != cname:
            warnings.append(f"{cname}: beat.md 声明 chapter='{declared_ch}'，与目录名 '{cname}' 不一致")

        if not status:
            warnings.append(f"{cname}: beat.md 缺少 status 字段")
        elif status not in VALID_BEAT_STATUSES:
            errors.append(
                f"{cname}: beat.md 的 status='{status}' 非法"
                f"（允许值：{', '.join(sorted(VALID_BEAT_STATUSES))}）"
            )

        if draft_file.exists() and status == "beat_draft":
            warnings.append(f"{cname}: 已存在 draft.md，但 beat.md 状态仍为 beat_draft（未批先写）")

        if draft_file.exists() or status in ("drafting", "drafted", "synced"):
            latest_written_ch = max(latest_written_ch, cnum)
        if status == "synced":
            latest_synced_ch = max(latest_synced_ch, cnum)

        chapter_states.append((cnum, cname, status, draft_file.exists()))

        for pid in pov_ids:
            if pid not in cast_ids:
                warnings.append(f"{cname}: 视角角色 pov='{pid}' 未列入 cast 中")

        for cid in cast_ids:
            if cid not in chars:
                errors.append(f"{cname}: cast 中引用的角色 '{cid}' 缺少角色卡文件")
                continue
            cinfo = chars[cid]
            death_ch = str(cinfo.get("death_chapter", "")).strip()
            if str(cinfo.get("status", "")).strip() == "dead" and death_ch and cnum > chapter_num(death_ch):
                errors.append(
                    f"{cname}: 角色 '{cid}' 已于 {death_ch} 死亡，却再次出现在 cast 中"
                    "（若是回忆/提及请移至 mentions）"
                )

        for mid in mention_ids:
            if mid not in chars:
                warnings.append(f"{cname}: mentions 中引用的角色 '{mid}' 缺少角色卡文件（请核对拼写或补卡）")

        for fid in f_ids:
            if fid not in foreshadows:
                warnings.append(f"{cname}: foreshadowing_touch 引用了未登记的伏笔 ID '{fid}'")

        review_file = cdir / "review.md"
        if review_file.exists():
            rmeta, _ = parse_frontmatter(review_file.read_text(encoding="utf-8"))
            rstatus = str(rmeta.get("status", "")).strip()
            if not rstatus:
                warnings.append(f"{cname}: review.md 缺少 status 字段")
            elif rstatus not in VALID_REVIEW_STATUSES:
                errors.append(
                    f"{cname}: review.md 的 status='{rstatus}' 非法"
                    f"（允许值：{', '.join(sorted(VALID_REVIEW_STATUSES))}）"
                )
            elif rstatus == "pending_confirmation" and status == "synced":
                warnings.append(
                    f"{cname}: 章节已标记 synced，但 review.md 仍处于 pending_confirmation（存在未确认或未应用的审稿意见）"
                )

    # 3.5 检查跨章状态断层（前章尚未 synced，后章已动笔或写完）
    for idx in range(1, len(chapter_states)):
        prev_num, prev_name, prev_status, _ = chapter_states[idx - 1]
        cur_num, cur_name, cur_status, cur_has_draft = chapter_states[idx]
        if (cur_has_draft or cur_status in ("drafting", "drafted", "synced")) and prev_status != "synced":
            warnings.append(
                f"{cur_name}: 已进入写作/定稿阶段，但前序章节 {prev_name} 当前状态仍为 '{prev_status or '未设置'}'（建议先补做 state-sync）"
            )

    # 4. 检查伏笔生命周期逻辑（含候选态、逾期与长期沉寂提醒）
    fs_cfg = book_cfg.get("foreshadowing", {}) if isinstance(book_cfg.get("foreshadowing"), dict) else {}
    dormant_threshold = int(fs_cfg.get("dormant_chapters", 15) or 0)

    for fid, info in foreshadows.items():
        status = str(info.get("status", "")).strip().lower()
        planted_raw = str(info.get("planted_ch", "")).strip()
        last_touch_raw = str(info.get("last_touched_ch", "")).strip()
        target_raw = str(info.get("target_ch", "")).strip()
        resolved_raw = str(info.get("resolved_ch", "")).strip()
        planted = chapter_num(planted_raw)
        last_touch_explicit = chapter_num(last_touch_raw)
        target = chapter_num(target_raw)
        resolved = chapter_num(resolved_raw)

        if status not in VALID_FORESHADOW_STATUSES:
            errors.append(
                f"伏笔 {fid}: status='{status}' 非法"
                f"（允许值：{', '.join(sorted(VALID_FORESHADOW_STATUSES))}）"
            )
            continue

        if planted and last_touch_explicit and last_touch_explicit < planted:
            warnings.append(
                f"伏笔 {fid}: last_touched_ch({last_touch_raw}) 早于埋设章 planted_ch({planted_raw})"
            )

        if status == "resolved":
            if not resolved:
                errors.append(f"伏笔 {fid}（{info.get('title', '')}）状态为 resolved，但缺少 resolved_ch")
            elif planted and resolved < planted:
                errors.append(f"伏笔 {fid}: 回收章({resolved_raw})早于埋设章({planted_raw})")
        elif status == "active":
            if not planted:
                warnings.append(f"伏笔 {fid}（{info.get('title', '')}）状态为 active，但未填写 planted_ch")
            if target and latest_written_ch > target:
                warnings.append(
                    f"伏笔 {fid}（{info.get('title', '')}）已逾期：计划 {target_raw} 回收，"
                    f"当前正文已推进至 ch{latest_written_ch:03d}"
                )
            elif dormant_threshold > 0 and latest_written_ch > 0:
                last_touch = foreshadowing_last_touch_num(info)
                if last_touch > 0 and (latest_written_ch - last_touch) >= dormant_threshold:
                    warnings.append(
                        f"伏笔 {fid}（{info.get('title', '')}）长期沉寂：最近触碰于 ch{last_touch:03d}，"
                        f"已连续 {latest_written_ch - last_touch} 章未推进（阈值 ≥ {dormant_threshold} 章）"
                    )
        elif status == "unplanted":
            if planted and latest_synced_ch >= planted:
                warnings.append(
                    f"伏笔 {fid}（{info.get('title', '')}）计划于 {planted_raw} 埋设，"
                    f"但 ch{latest_synced_ch:03d} 已完成同步而状态仍为 unplanted（可能漏埋或忘改状态）"
                )
        elif status == "candidate":
            # 候选线索无需填写 target_ch，仅做基础合法性放行
            pass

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
