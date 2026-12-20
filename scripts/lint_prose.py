#!/usr/bin/env python3
"""扫描单章或全书正文中的高频 AI 腔、换皮套话、视角提示、标点与修饰词密度、段首同构、角色微动作复读及跨章文风漂移（零第三方依赖）。"""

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
    character_identity_tokens,
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_frontmatter,
    strip_markdown_for_count,
)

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

CORE_STRUCTURAL_PATTERNS: list[tuple[str, str]] = [
    ("not-but-cliche", r"不是[^，。！？\n]{1,18}[，,]而是"),
    ("voice-contrast", r"声音不大[，,]却"),
    ("em-dash-overuse", r"——[^。\n]*——"),
    ("breath-variant", r"(?:极轻|轻轻|悄悄|微微|缓缓)地?(?:吸|呼|吐)了?一口?气"),
    ("pov-camera-hint", r"(?:神色|表情|脸上)看不出(?:什么|半点)?(?:波动|异样|情绪)"),
]

OPTIONAL_TRANSLATIONESE_PATTERN = (
    "translationese-degree",
    r"(?:熟门熟路|熟悉|亲密|默契)的?程度",
)

# 现代日常/都市/校园题材的隐性 AI 散文腔与语域漂移规则（古风/武侠可在 .novel-kit.yaml 设 modern_register_check: false）
MODERN_REGISTER_PATTERNS: list[tuple[str, str]] = [
    ("literary-bian", r"(?:便自然|便像|便卡|便飘|便停|便松|便收|便落|便泛|便觉|便知|便顺)"),
    ("pseudo-quantifier", r"(?:慢|冷|沉|暗|淡|轻|紧|松|低|缓|软|硬|重)了[一二三几半]分"),
    ("prose-filler-idiom", r"(?:不紧不慢|不疾不徐|不慌不忙|若有似无|不动声色|自然而然)"),
    ("commentary-tag", r"(?:接|答|说|笑|回|问)得很(?:顺口|自然|干脆|克制|随意|平静|松弛|从容)"),
]

# 跨题材通用的默认双字叠词阈值（避免用单字“轻/微”误伤武侠“轻功/微臣”；单书可在 .novel-kit.yaml 覆盖）
DEFAULT_DENSITY_LIMITS: dict[str, float] = {
    "轻轻": 3.0,
    "微微": 3.0,
}

# 短语复读检测中的常见停用片段（避免把日常虚词或高频叙事结构误报为复读）
STOP_PHRASE_SUBSTRINGS = (
    "的时候",
    "没有说话",
    "不知道",
    "没什么",
    "怎么了",
    "什么都",
    "了一下",
    "了一会儿",
    "了一句",
    "了一口气",
    "站起身",
    "转过头",
    "摇了摇头",
    "点了点头",
    "抬起头",
    "低下头",
    "回过头",
)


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


def detect_same_paragraph_leads(lines: list[str], max_run: int) -> list[str]:
    """检测连续多个非对话自然段以相同主语/首字起手（AI 常见段落同构）。"""
    if max_run < 2:
        return []
    warns: list[str] = []
    paragraphs: list[tuple[int, str]] = []
    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith(">") or s in ("---", "***"):
            continue
        if s[0] in ("“", '"', "「", "『", "（", "("):
            paragraphs.append((idx, ""))
        else:
            paragraphs.append((idx, s[0]))

    run_char = ""
    run_start = 0
    run_len = 0
    for line_no, lead in paragraphs:
        if lead and lead == run_char:
            run_len += 1
        else:
            if run_char and run_len >= max_run:
                warns.append(f"段落起手同构：自 L{run_start} 起连续 {run_len} 段均以「{run_char}」开头")
            run_char = lead
            run_start = line_no
            run_len = 1 if lead else 0
    if run_char and run_len >= max_run:
        warns.append(f"段落起手同构：自 L{run_start} 起连续 {run_len} 段均以「{run_char}」开头")
    return warns


def extract_micro_action_keywords(
    cast_ids: list[str],
    chars_meta: dict[str, dict[str, Any]],
) -> list[tuple[str, str]]:
    """从出场角色卡的‘微动作习惯’行提取核心动作短语，用于检测角色微动作高频刷屏。"""
    keywords: list[tuple[str, str]] = []
    for cid in cast_ids:
        info = chars_meta.get(cid)
        if not info:
            continue
        body = str(info.get("body", ""))
        cname = str(info.get("name") or cid)
        for line in body.splitlines():
            if "微动作" not in line:
                continue
            content = re.sub(r"^.*?[:：]", "", line).strip()
            parts = re.split(r"[，。；、！？（）()：:\s]|时会立刻|时会|前会|后会|时|就会|并|或|且", content)
            for p in parts:
                p = re.sub(r"^(?:习惯|喜欢|总是|经常|下意识|无意识|顺手|反复|狠狠|小声|立刻|一边|会)", "", p.strip())
                cjk_runs = re.findall(r"[\u4e00-\u9fff]{3,}", p)
                for run in cjk_runs:
                    if run in ("微动作", "行为底线", "动作幅度"):
                        continue
                    if 3 <= len(run) <= 6:
                        keywords.append((cname, run))
                    elif len(run) > 6:
                        keywords.append((cname, run[-4:]))
    seen: set[tuple[str, str]] = set()
    uniq: list[tuple[str, str]] = []
    for item in keywords:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def load_glossary_terms(glossary_path: Path) -> set[str]:
    """提取 glossary.md 中的已登记专有名词，避免把合法高频地名/物件误报为短语复读。"""
    if not glossary_path.exists():
        return set()
    terms: set[str] = set()
    for line in glossary_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|") or re.match(r"^\|[\s:\-|]+\|$", s):
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if cols and cols[0] and cols[0] not in ("词条", "（示例）"):
            term = re.sub(r"\*+", "", cols[0]).strip()
            if len(term) >= 2:
                terms.add(term)
    return terms


def count_candidate_phrases(
    text: str,
    exempt_terms: set[str],
    min_len: int = 4,
) -> Counter[str]:
    """统计单章内非豁免具象中文短语频次（供单章复读检测与跨章复读趋势共享）。"""
    if min_len < 3:
        return Counter()
    _, body = parse_frontmatter(text)
    chunks = re.findall(r"[\u4e00-\u9fff]{4,}", body)
    counter: Counter[str] = Counter()
    for chunk in chunks:
        n = len(chunk)
        for i in range(0, n - min_len + 1):
            gram = chunk[i : i + min_len]
            if any(term and term in gram for term in exempt_terms):
                continue
            if any(stop in gram for stop in STOP_PHRASE_SUBSTRINGS):
                continue
            counter[gram] += 1
    return counter


def _dedup_overlapping_grams(items: list[tuple[str, int]], limit: int = 5) -> list[tuple[str, int]]:
    reported: list[tuple[str, int]] = []
    for gram, cnt in items:
        if any(
            gram in prev or prev in gram or gram[:3] == prev[1:] or prev[:3] == gram[1:]
            for prev, _ in reported
        ):
            continue
        reported.append((gram, cnt))
        if len(reported) >= limit:
            break
    return reported


def detect_repeated_phrases(
    text: str,
    cast_names: set[str],
    min_len: int = 4,
    threshold: int = 4,
) -> list[str]:
    """扫描单章内异常高频复读的具象中文短语（如反复刷同一动作或物件描写）。"""
    if threshold < 2 or min_len < 3:
        return []
    counter = count_candidate_phrases(text, cast_names, min_len=min_len)
    candidates = [(gram, cnt) for gram, cnt in counter.most_common(30) if cnt >= threshold]
    reported = _dedup_overlapping_grams(candidates, limit=5)
    return [f"高频短语复读：「{gram}」本章共出现 {cnt} 次（建议检查是否机械重复）" for gram, cnt in reported]


def analyze_chapter(
    book_dir: Path,
    chapter: str,
    book_cfg: dict[str, Any],
    chars_meta: dict[str, dict[str, Any]],
    glossary_terms: set[str],
    blacklist: list[str],
    patterns: list[tuple[str, str]],
) -> dict[str, Any]:
    """对单章正文执行全量去味扫描并返回结构化结果（供单章与全书趋势汇总共享）。"""
    lint_cfg = book_cfg.get("lint", {}) if isinstance(book_cfg.get("lint"), dict) else {}
    ch_dir = book_dir / "manuscript" / "chapters" / chapter
    draft_path = ch_dir / "draft.md"

    beat_meta: dict[str, Any] = {}
    beat_path = ch_dir / "beat.md"
    if beat_path.exists():
        beat_meta, _ = parse_frontmatter(beat_path.read_text(encoding="utf-8"))

    text = draft_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    hits: list[tuple[int, str, str]] = []
    for idx, line in enumerate(lines, start=1):
        for phrase in blacklist:
            if phrase in line:
                hits.append((idx, f"blacklist:{phrase}", line.strip()))
        for rule_name, pattern in patterns:
            if re.search(pattern, line):
                hits.append((idx, f"pattern:{rule_name}", line.strip()))

    pure_text = strip_markdown_for_count(text)
    char_count = len(pure_text)
    warns: list[str] = []
    infos: list[str] = []

    cfg_density = lint_cfg.get("density_limits")
    if isinstance(cfg_density, dict) and cfg_density:
        density_limits = {str(k): float(v) for k, v in cfg_density.items() if float(v) > 0}
    else:
        density_limits = DEFAULT_DENSITY_LIMITS

    per_k_div = (char_count / 1000.0) if char_count > 0 else 0.0
    em_dash_per_k = round(text.count("——") / per_k_div, 2) if per_k_div > 0 else 0.0
    ellipsis_per_k = round(text.count("……") / per_k_div, 2) if per_k_div > 0 else 0.0
    density_per_k: dict[str, float] = {}
    for token in density_limits:
        density_per_k[token] = round(text.count(token) / per_k_div, 2) if per_k_div > 0 else 0.0

    if char_count >= 500:
        for token, max_per_k in density_limits.items():
            cnt = text.count(token)
            per_k = cnt / per_k_div
            if per_k > max_per_k:
                warns.append(f"高频修饰词「{token}」过载：共 {cnt} 次（{per_k:.1f} 次/千字，阈值 ≤ {max_per_k}）")

        max_em = float(lint_cfg.get("max_em_dash_per_k", 4.5))
        max_el = float(lint_cfg.get("max_ellipsis_per_k", 6.0))
        em_cnt = text.count("——")
        el_cnt = text.count("……")
        if max_em > 0 and (em_cnt / per_k_div) > max_em:
            warns.append(f"破折号「——」密度偏高：共 {em_cnt} 次（{em_cnt / per_k_div:.1f} 次/千字，建议 ≤ {max_em}）")
        if max_el > 0 and (el_cnt / per_k_div) > max_el:
            warns.append(f"省略号「……」密度偏高：共 {el_cnt} 次（{el_cnt / per_k_div:.1f} 次/千字，建议 ≤ {max_el}）")

    # 段落起手同构检测
    max_lead = int(lint_cfg.get("max_same_para_lead", 3) or 3)
    warns.extend(detect_same_paragraph_leads(lines, max_lead))

    # 角色微动作复读与高频短语复读检测（豁免 cast + mentions 的本名及全部 aliases 与 glossary 词条）
    cast_ids = normalize_str_list(beat_meta.get("cast"))
    mention_ids = normalize_str_list(beat_meta.get("mentions"))
    identity_ids = list(dict.fromkeys(cast_ids + mention_ids))
    exempt_identities: set[str] = set()
    for cid in identity_ids:
        for tok in character_identity_tokens(chars_meta.get(cid, {}), include_id=False):
            if len(tok) >= 2:
                exempt_identities.add(tok)

    micro_action_counts: dict[tuple[str, str], int] = {}
    for cname, kw in extract_micro_action_keywords(cast_ids, chars_meta):
        cnt = text.count(kw)
        if cnt >= 1:
            micro_action_counts[(cname, kw)] = cnt
        if cnt >= 3:
            warns.append(f"角色微动作高频复读（{cname}）：「{kw}」本章出现 {cnt} 次（避免脸谱化刷动作）")

    min_len = int(lint_cfg.get("repeat_phrase_min_len", 4) or 4)
    rep_th = int(lint_cfg.get("repeat_phrase_threshold", 4) or 4)
    exempt_terms = exempt_identities | glossary_terms
    phrase_counter = count_candidate_phrases(text, exempt_terms, min_len=min_len) if char_count >= 300 else Counter()
    if char_count >= 800:
        candidates = [(gram, cnt) for gram, cnt in phrase_counter.most_common(30) if cnt >= rep_th]
        for gram, cnt in _dedup_overlapping_grams(candidates, limit=5):
            warns.append(f"高频短语复读：「{gram}」本章共出现 {cnt} 次（建议检查是否机械重复）")

    # 目标字数偏差友好提示
    word_target = beat_meta.get("word_target") or book_cfg.get("word_target_per_chapter")
    tol = float(lint_cfg.get("word_target_tolerance", 0.35))
    if isinstance(word_target, (int, float)) and word_target > 0 and tol > 0:
        ratio = abs(char_count - word_target) / float(word_target)
        if ratio > tol:
            direction = "偏长" if char_count > word_target else "偏短"
            infos.append(
                f"字数偏差提示：正文净字数 {char_count}，相对目标 {int(word_target)} {direction} {ratio * 100:.0f}%"
                "（长章分段进行中可忽略）"
            )

    return {
        "chapter": chapter,
        "char_count": char_count,
        "hits": hits,
        "warns": warns,
        "infos": infos,
        "em_dash_per_k": em_dash_per_k,
        "ellipsis_per_k": ellipsis_per_k,
        "density_per_k": density_per_k,
        "micro_action_counts": micro_action_counts,
        "phrase_counter": phrase_counter,
    }


def analyze_cross_chapter_trends(
    reports: list[dict[str, Any]],
    window: int = 5,
) -> tuple[list[str], list[str]]:
    """分析全书跨章文风漂移与近 window 章微动作/短语连续复读。"""
    drift_warns: list[str] = []
    cross_warns: list[str] = []

    # 1. 文风漂移检测（至少 4 章净字数 >= 500 时，对比近 2 章与前序基线均值）
    valid = [r for r in reports if r["char_count"] >= 500]
    if len(valid) >= 4:
        baseline = valid[:-2]
        recent = valid[-2:]

        def _check_metric(label: str, base_vals: list[float], rec_vals: list[float]) -> None:
            b_avg = sum(base_vals) / len(base_vals)
            r_avg = sum(rec_vals) / len(rec_vals)
            if r_avg >= 2.5 and (r_avg - b_avg) >= 2.0 and r_avg >= max(1.0, b_avg) * 1.6:
                drift_warns.append(
                    f"{label}密度近期明显漂移：前序 {len(baseline)} 章均值 {b_avg:.1f}/千字 → 近 2 章均值 {r_avg:.1f}/千字"
                )

        _check_metric("破折号「——」", [r["em_dash_per_k"] for r in baseline], [r["em_dash_per_k"] for r in recent])
        _check_metric("省略号「……」", [r["ellipsis_per_k"] for r in baseline], [r["ellipsis_per_k"] for r in recent])
        density_keys = list(valid[0]["density_per_k"].keys())
        for tok in density_keys:
            _check_metric(
                f"修饰词「{tok}」",
                [float(r["density_per_k"].get(tok, 0.0)) for r in baseline],
                [float(r["density_per_k"].get(tok, 0.0)) for r in recent],
            )

    # 2. 近 window 章跨章微动作刷屏与高频短语连续复读
    recent_slice = reports[-window:] if window > 0 else reports
    if len(recent_slice) >= 3:
        action_chapters: dict[tuple[str, str], list[tuple[str, int]]] = {}
        phrase_chapters: dict[str, list[tuple[str, int]]] = {}

        for r in recent_slice:
            ch = r["chapter"]
            for (cname, kw), cnt in r["micro_action_counts"].items():
                action_chapters.setdefault((cname, kw), []).append((ch, cnt))
            for gram, cnt in r["phrase_counter"].items():
                if cnt >= 2:
                    phrase_chapters.setdefault(gram, []).append((ch, cnt))

        for (cname, kw), occ in sorted(action_chapters.items()):
            total_cnt = sum(c for _, c in occ)
            if len(occ) >= 3 and total_cnt >= 5:
                chs = ", ".join(f"{ch}({c})" for ch, c in occ)
                cross_warns.append(
                    f"跨章微动作连续复读（{cname}）：「{kw}」在近 {len(recent_slice)} 章内出现于 {len(occ)} 章、累计 {total_cnt} 次 [{chs}]"
                )

        cross_phrase_candidates: list[tuple[str, int]] = []
        phrase_occ_map: dict[str, list[tuple[str, int]]] = {}
        for gram, occ in phrase_chapters.items():
            total_cnt = sum(c for _, c in occ)
            if len(occ) >= 3 and total_cnt >= 6:
                cross_phrase_candidates.append((gram, total_cnt))
                phrase_occ_map[gram] = occ
        cross_phrase_candidates.sort(key=lambda x: (-x[1], x[0]))
        for gram, total_cnt in _dedup_overlapping_grams(cross_phrase_candidates, limit=5):
            occ = phrase_occ_map[gram]
            chs = ", ".join(f"{ch}({c})" for ch, c in occ)
            cross_warns.append(
                f"跨章高频短语复读：「{gram}」在近 {len(recent_slice)} 章内连续出现于 {len(occ)} 章、累计 {total_cnt} 次 [{chs}]"
            )

    return drift_warns, cross_warns


def main() -> int:
    parser = argparse.ArgumentParser(description="扫描单章或全书正文的高频 AI 腔、视角提示、密度、复读与跨章文风漂移")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book）")
    parser.add_argument("chapter", nargs="?", default="", help="章节目录名（如 ch001；若启用 --all 可省略）")
    parser.add_argument("--all", action="store_true", dest="scan_all", help="扫描全书全部已写章节并输出跨章文风漂移与复读趋势")
    parser.add_argument("--window", type=int, default=5, help="--all 模式下跨章复读检测的滑动窗口章数（默认 5）")
    parser.add_argument("--json", action="store_true", dest="as_json", help="以 JSON 格式输出扫描结果")
    args = parser.parse_args()

    if not args.scan_all and not args.chapter:
        print("错误：请指定章节名（如 ch001），或传入 --all 扫描全书。", file=sys.stderr)
        return 1

    book_dir = Path(args.book_dir).resolve()
    book_cfg, _, _ = load_book_config(book_dir)
    lint_cfg = book_cfg.get("lint", {}) if isinstance(book_cfg.get("lint"), dict) else {}

    blacklist = list(dict.fromkeys(DEFAULT_CLICHES + load_custom_blacklist(book_dir / "constitution.md")))
    patterns = list(CORE_STRUCTURAL_PATTERNS)
    if lint_cfg.get("enable_translationese_degree", True):
        patterns.append(OPTIONAL_TRANSLATIONESE_PATTERN)
    if lint_cfg.get("modern_register_check", True):
        patterns.extend(MODERN_REGISTER_PATTERNS)

    chars_meta = load_characters_meta(book_dir)
    glossary_terms = load_glossary_terms(book_dir / "bible" / "glossary.md")

    if not args.scan_all:
        draft_path = book_dir / "manuscript" / "chapters" / args.chapter / "draft.md"
        if not draft_path.exists():
            print(f"错误：找不到正文文件 -> {draft_path}", file=sys.stderr)
            return 1
        res = analyze_chapter(book_dir, args.chapter, book_cfg, chars_meta, glossary_terms, blacklist, patterns)
        if args.as_json:
            payload = {
                "book": book_dir.name,
                "chapter": res["chapter"],
                "char_count": res["char_count"],
                "hits": [{"line": ln, "tag": tag, "text": txt} for ln, tag, txt in res["hits"]],
                "warns": res["warns"],
                "infos": res["infos"],
                "em_dash_per_k": res["em_dash_per_k"],
                "ellipsis_per_k": res["ellipsis_per_k"],
                "density_per_k": res["density_per_k"],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0

        print(
            f"去味扫描完成：{book_dir.name}/{args.chapter}/draft.md"
            f"（净字数 {res['char_count']}，规则命中 {len(res['hits'])} 处，密度/结构预警 {len(res['warns'])} 项）"
        )
        for line_no, tag, snippet in res["hits"]:
            preview = snippet[:48] + ("…" if len(snippet) > 48 else "")
            print(f"  L{line_no:<4d} [{tag}] {preview}")
        for warn in res["warns"]:
            print(f"  [WARN] {warn}")
        for info in res["infos"]:
            print(f"  [INFO] {info}")
        if not res["hits"] and not res["warns"]:
            print("  [OK] 未命中已知 AI 腔黑名单、视角越界或修饰词/动作复读过载。")
        return 0

    # 全书 --all 模式
    chapters_root = book_dir / "manuscript" / "chapters"
    chapter_dirs = (
        sorted(
            [
                d for d in chapters_root.iterdir()
                if d.is_dir() and re.match(r"^ch\d+$", d.name) and (d / "draft.md").exists()
            ],
            key=lambda p: chapter_num(p.name),
        )
        if chapters_root.exists()
        else []
    )
    if not chapter_dirs:
        print(f"错误：未在 {book_dir} 找到任何章节 draft.md。", file=sys.stderr)
        return 1

    reports = [
        analyze_chapter(book_dir, d.name, book_cfg, chars_meta, glossary_terms, blacklist, patterns)
        for d in chapter_dirs
    ]
    drift_warns, cross_warns = analyze_cross_chapter_trends(reports, window=args.window)

    if args.as_json:
        payload = {
            "book": book_dir.name,
            "chapters_scanned": len(reports),
            "window": args.window,
            "chapters": [
                {
                    "chapter": r["chapter"],
                    "char_count": r["char_count"],
                    "hit_count": len(r["hits"]),
                    "warn_count": len(r["warns"]),
                    "em_dash_per_k": r["em_dash_per_k"],
                    "ellipsis_per_k": r["ellipsis_per_k"],
                    "density_per_k": r["density_per_k"],
                }
                for r in reports
            ],
            "drift_warnings": drift_warns,
            "cross_chapter_warnings": cross_warns,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    total_hits = sum(len(r["hits"]) for r in reports)
    total_warns = sum(len(r["warns"]) for r in reports)
    print(f"# 全书去味与文风漂移体检：{book_dir.name}（共扫描 {len(reports)} 章，累计命中 {total_hits} 处，单章预警 {total_warns} 项）\n")
    print("| 章节 | 净字数 | 规则命中 | 单章预警 | 破折号(/k) | 省略号(/k) | 修饰词(/k) |")
    print("| :--- | ---: | ---: | ---: | ---: | ---: | :--- |")
    for r in reports:
        dens_str = " / ".join(f"{k}:{v:.1f}" for k, v in r["density_per_k"].items()) or "-"
        print(
            f"| `{r['chapter']}` | {r['char_count']:,} | {len(r['hits'])} | {len(r['warns'])} "
            f"| {r['em_dash_per_k']:.1f} | {r['ellipsis_per_k']:.1f} | {dens_str} |"
        )

    print("")
    if not drift_warns and not cross_warns:
        print("[OK] 未检测到明显跨章文风漂移或连续多章高频复读。")
    else:
        for dw in drift_warns:
            print(f"[DRIFT] {dw}")
        for cw in cross_warns:
            print(f"[CROSS-WARN] {cw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
