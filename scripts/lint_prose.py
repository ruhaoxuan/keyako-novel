#!/usr/bin/env python3
"""扫描指定章节正文中的高频 AI 腔、换皮套话、视角提示、标点与修饰词密度、段首同构及角色微动作复读（零第三方依赖）。"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _lib import (  # noqa: E402
    load_book_config,
    load_characters_meta,
    normalize_str_list,
    parse_frontmatter,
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


def strip_markdown_for_count(text: str) -> str:
    """剥离 YAML Frontmatter、Markdown 标题符与空白，统计纯正文净字数。"""
    _, body = parse_frontmatter(text)
    cleaned_lines = [
        ln for ln in body.splitlines()
        if not re.match(r"^\s*#{1,6}\s+", ln) and not re.match(r"^\s*(?:---|\*\*\*)\s*$", ln)
    ]
    return re.sub(r"\s+", "", "\n".join(cleaned_lines))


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


def detect_repeated_phrases(
    text: str,
    cast_names: set[str],
    min_len: int = 4,
    threshold: int = 4,
) -> list[str]:
    """扫描单章内异常高频复读的具象中文短语（如反复刷同一动作或物件描写）。"""
    if threshold < 2 or min_len < 3:
        return []
    # 只扫描叙事文本，去掉 Markdown 标题与标点分块
    _, body = parse_frontmatter(text)
    chunks = re.findall(r"[\u4e00-\u9fff]{4,}", body)
    counter: Counter[str] = Counter()
    for chunk in chunks:
        n = len(chunk)
        for i in range(0, n - min_len + 1):
            gram = chunk[i : i + min_len]
            if any(name and name in gram for name in cast_names):
                continue
            if any(stop in gram for stop in STOP_PHRASE_SUBSTRINGS):
                continue
            counter[gram] += 1

    # 按频次降序并抑制高度重叠的相邻子串（只报告最具代表性的短语）
    reported: list[tuple[str, int]] = []
    for gram, cnt in counter.most_common(30):
        if cnt < threshold:
            break
        if any(gram in prev or prev in gram or gram[:3] == prev[1:] or prev[:3] == gram[1:] for prev, _ in reported):
            continue
        reported.append((gram, cnt))
        if len(reported) >= 5:
            break

    return [f"高频短语复读：「{gram}」本章共出现 {cnt} 次（建议检查是否机械重复）" for gram, cnt in reported]


def main() -> int:
    parser = argparse.ArgumentParser(description="扫描指定章节正文的高频 AI 腔、视角提示、密度与复读问题")
    parser.add_argument("book_dir", help="书稿目录路径（如 examples/demo-book）")
    parser.add_argument("chapter", help="章节目录名（如 ch001）")
    args = parser.parse_args()

    book_dir = Path(args.book_dir).resolve()
    ch_dir = book_dir / "manuscript" / "chapters" / args.chapter
    draft_path = ch_dir / "draft.md"
    if not draft_path.exists():
        print(f"错误：找不到正文文件 -> {draft_path}", file=sys.stderr)
        return 1

    book_cfg, _, _ = load_book_config(book_dir)
    lint_cfg = book_cfg.get("lint", {}) if isinstance(book_cfg.get("lint"), dict) else {}

    beat_meta: dict[str, Any] = {}
    beat_path = ch_dir / "beat.md"
    if beat_path.exists():
        beat_meta, _ = parse_frontmatter(beat_path.read_text(encoding="utf-8"))

    blacklist = list(dict.fromkeys(DEFAULT_CLICHES + load_custom_blacklist(book_dir / "constitution.md")))
    patterns = list(CORE_STRUCTURAL_PATTERNS)
    if lint_cfg.get("enable_translationese_degree", True):
        patterns.append(OPTIONAL_TRANSLATIONESE_PATTERN)
    if lint_cfg.get("modern_register_check", True):
        patterns.extend(MODERN_REGISTER_PATTERNS)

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

    # 1. 修饰词密度检测（优先使用 .novel-kit.yaml 的 lint.density_limits，否则使用跨题材双字默认阈值）
    cfg_density = lint_cfg.get("density_limits")
    if isinstance(cfg_density, dict) and cfg_density:
        density_limits = {str(k): float(v) for k, v in cfg_density.items() if float(v) > 0}
    else:
        density_limits = DEFAULT_DENSITY_LIMITS

    if char_count >= 500:
        per_k_div = char_count / 1000.0
        for token, max_per_k in density_limits.items():
            cnt = text.count(token)
            per_k = cnt / per_k_div
            if per_k > max_per_k:
                warns.append(f"高频修饰词「{token}」过载：共 {cnt} 次（{per_k:.1f} 次/千字，阈值 ≤ {max_per_k}）")

        # 2. 全文标点密度（破折号与省略号）
        max_em = float(lint_cfg.get("max_em_dash_per_k", 4.5))
        max_el = float(lint_cfg.get("max_ellipsis_per_k", 6.0))
        em_cnt = text.count("——")
        el_cnt = text.count("……")
        if max_em > 0 and (em_cnt / per_k_div) > max_em:
            warns.append(f"破折号「——」密度偏高：共 {em_cnt} 次（{em_cnt / per_k_div:.1f} 次/千字，建议 ≤ {max_em}）")
        if max_el > 0 and (el_cnt / per_k_div) > max_el:
            warns.append(f"省略号「……」密度偏高：共 {el_cnt} 次（{el_cnt / per_k_div:.1f} 次/千字，建议 ≤ {max_el}）")

    # 3. 段落起手同构检测
    max_lead = int(lint_cfg.get("max_same_para_lead", 3) or 3)
    warns.extend(detect_same_paragraph_leads(lines, max_lead))

    # 4. 角色微动作复读与高频短语复读检测
    chars_meta = load_characters_meta(book_dir)
    cast_ids = normalize_str_list(beat_meta.get("cast"))
    cast_names = {
        str(chars_meta.get(cid, {}).get("name", "")).strip()
        for cid in cast_ids
        if str(chars_meta.get(cid, {}).get("name", "")).strip()
    }
    for cname, kw in extract_micro_action_keywords(cast_ids, chars_meta):
        cnt = text.count(kw)
        if cnt >= 3:
            warns.append(f"角色微动作高频复读（{cname}）：「{kw}」本章出现 {cnt} 次（避免脸谱化刷动作）")

    if char_count >= 800:
        min_len = int(lint_cfg.get("repeat_phrase_min_len", 4) or 4)
        rep_th = int(lint_cfg.get("repeat_phrase_threshold", 4) or 4)
        exempt_terms = cast_names | load_glossary_terms(book_dir / "bible" / "glossary.md")
        warns.extend(detect_repeated_phrases(text, exempt_terms, min_len=min_len, threshold=rep_th))

    # 5. 目标字数偏差友好提示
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

    print(
        f"去味扫描完成：{book_dir.name}/{args.chapter}/draft.md"
        f"（净字数 {char_count}，规则命中 {len(hits)} 处，密度/结构预警 {len(warns)} 项）"
    )
    for line_no, tag, snippet in hits:
        preview = snippet[:48] + ("…" if len(snippet) > 48 else "")
        print(f"  L{line_no:<4d} [{tag}] {preview}")
    for warn in warns:
        print(f"  [WARN] {warn}")
    for info in infos:
        print(f"  [INFO] {info}")
    if not hits and not warns:
        print("  [OK] 未命中已知 AI 腔黑名单、视角越界或修饰词/动作复读过载。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
