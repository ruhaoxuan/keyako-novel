#!/usr/bin/env python3
"""keyako-novel 脚本共享核心库（纯 Python 3 标准库，零第三方依赖）。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

SUPPORTED_SCHEMA_VERSIONS = {1}
VALID_BEAT_STATUSES = {"beat_draft", "beat_approved", "drafting", "drafted", "synced"}
VALID_FORESHADOW_STATUSES = {"candidate", "unplanted", "active", "resolved", "dropped"}
VALID_REVIEW_STATUSES = {"pending_confirmation", "applied", "dismissed"}
VALID_CRAFT_STAGES = {"all", "beat", "draft", "polish"}

DEFAULT_BOOK_CONFIG: dict[str, Any] = {
    "schema_version": 1,
    "book_slug": "",
    "title": "",
    "genre": "",
    "pov": "第三人称限制视角",
    "word_target_per_chapter": 2500,
    "enabled_craft_skills": [],
    "foreshadowing": {
        "dormant_chapters": 15,
    },
    "lint": {
        "density_limits": {},
        "max_em_dash_per_k": 4.5,
        "max_ellipsis_per_k": 6.0,
        "max_same_para_lead": 3,
        "repeat_phrase_min_len": 4,
        "repeat_phrase_threshold": 4,
        "word_target_tolerance": 0.35,
        "enable_translationese_degree": True,
        "modern_register_check": True,
    },
    "context": {
        "max_reader_known_entries": 40,
        "recent_reader_known_chapters": 8,
        "max_total_chars": 18000,
    },
}


def strip_inline_comment(raw: str) -> str:
    """仅剥离引号外的行内 # 注释，避免误截断带 # 的合法标题或字符串。"""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(raw):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if ch == "#" and not in_single and not in_double:
            if idx == 0 or raw[idx - 1].isspace():
                return raw[:idx].rstrip()
    return raw.strip()


def unquote_scalar(raw: str) -> Any:
    """将 YAML 标量值解析为合理的 Python 基础类型（保留带引号字符串原样）。"""
    val = strip_inline_comment(raw).strip()
    if not val:
        return ""
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        quote = val[0]
        inner = val[1:-1]
        if quote == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    lower = val.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "~"):
        return ""
    if re.fullmatch(r"-?\d+", val):
        try:
            return int(val)
        except ValueError:
            return val
    if re.fullmatch(r"-?\d+\.\d+", val):
        try:
            return float(val)
        except ValueError:
            return val
    return val


def split_inline_list(inner: str) -> list[Any]:
    """引号感知地切分 YAML 行内列表 [a, "b, c", d]。"""
    items: list[Any] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    for ch in inner:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            continue
        if ch == "," and not in_single and not in_double:
            token = "".join(buf).strip()
            if token:
                items.append(unquote_scalar(token))
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        items.append(unquote_scalar(tail))
    return items


def parse_inline_mapping(inner: str) -> dict[str, Any]:
    """解析简单的行内字典 {k: v, k2: v2}。"""
    result: dict[str, Any] = {}
    for entry in split_inline_list(inner):
        if isinstance(entry, str) and ":" in entry:
            k, v = entry.split(":", 1)
            result[str(unquote_scalar(k)).strip()] = unquote_scalar(v)
    return result


def parse_simple_yaml(raw_yaml: str) -> dict[str, Any]:
    """解析轻量 YAML（支持标量、行内/多行列表、以及最多 3 层缩进字典）。"""
    lines = raw_yaml.splitlines()
    root: dict[str, Any] = {}
    # 栈元素：(indent, container, parent_dict, parent_key)
    stack: list[tuple[int, Any]] = [(-1, root)]

    idx = 0
    total = len(lines)
    while idx < total:
        raw_line = lines[idx]
        idx += 1
        stripped_no_comment = strip_inline_comment(raw_line)
        if not stripped_no_comment.strip():
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        content = stripped_no_comment.strip()

        # 回退栈至当前缩进的父容器
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        container = stack[-1][1]

        # 列表项 "- value"
        if content.startswith("- ") or content == "-":
            item_raw = content[1:].strip()
            if isinstance(container, list):
                container.append(unquote_scalar(item_raw))
            continue

        if ":" not in content:
            continue

        key_raw, val_raw = content.split(":", 1)
        key = str(unquote_scalar(key_raw)).strip()
        val_str = val_raw.strip()

        if not isinstance(container, dict):
            continue

        if val_str == "":
            # 预看下一个非空非注释行，判断是子列表还是子字典
            next_kind = "empty"
            look = idx
            while look < total:
                peek = strip_inline_comment(lines[look])
                if peek.strip():
                    peek_indent = len(lines[look]) - len(lines[look].lstrip(" "))
                    if peek_indent > indent:
                        next_kind = "list" if peek.strip().startswith("-") else "dict"
                    break
                look += 1
            if next_kind == "list":
                new_list: list[Any] = []
                container[key] = new_list
                stack.append((indent, new_list))
            elif next_kind == "dict":
                new_dict: dict[str, Any] = {}
                container[key] = new_dict
                stack.append((indent, new_dict))
            else:
                container[key] = ""
        elif val_str.startswith("[") and val_str.endswith("]"):
            container[key] = split_inline_list(val_str[1:-1].strip())
        elif val_str.startswith("{") and val_str.endswith("}"):
            container[key] = parse_inline_mapping(val_str[1:-1].strip())
        else:
            container[key] = unquote_scalar(val_str)

    return root


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """解析 Markdown 开头的 YAML Frontmatter，返回 (meta, body)。"""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not match:
        return {}, text
    return parse_simple_yaml(match.group(1)), match.group(2)


def yaml_quote(value: str) -> str:
    """安全序列化单行 YAML 字符串，避免冒号/井号/引号破坏语法。"""
    s = str(value)
    needs_quote = (
        not s
        or s != s.strip()
        or any(ch in s for ch in (":", "#", "[", "]", "{", "}", ",", '"', "'", "\n"))
        or s.lower() in ("true", "false", "null", "~")
    )
    if not needs_quote:
        return s
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_book_config(book_dir: Path) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """读取 <book_dir>/.novel-kit.yaml，返回 (合并后配置, 原始配置, 文件是否存在)。"""
    cfg_path = book_dir / ".novel-kit.yaml"
    if not cfg_path.exists():
        return _deep_merge(DEFAULT_BOOK_CONFIG, {}), {}, False
    raw = parse_simple_yaml(cfg_path.read_text(encoding="utf-8"))
    merged = _deep_merge(DEFAULT_BOOK_CONFIG, raw)
    return merged, raw, True


def normalize_str_list(val: Any) -> list[str]:
    """将单值字符串或列表统一规范化为去空后的字符串列表。"""
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if val is None:
        return []
    s = str(val).strip()
    return [s] if s else []


def chapter_num(ch: Any) -> int:
    m = re.search(r"(\d+)", str(ch or ""))
    return int(m.group(1)) if m else 0


def strip_markdown_for_count(text: str) -> str:
    """剥离 YAML Frontmatter、HTML 注释、Markdown 标题符与空白，统计纯正文净字数。"""
    _, body = parse_frontmatter(text)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    cleaned_lines = [
        ln for ln in body.splitlines()
        if not re.match(r"^\s*#{1,6}\s+", ln) and not re.match(r"^\s*(?:---|\*\*\*)\s*$", ln)
    ]
    return re.sub(r"\s+", "", "\n".join(cleaned_lines))


def estimate_tokens(text: str) -> int:
    """粗略估算中英混排 Markdown 文本的 Token 数（用于工作集预算观测，非精确分词器）。"""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = len(re.sub(r"[\u4e00-\u9fff\s]", "", text))
    return int(round(cjk * 0.75 + other * 0.3))


def character_identity_tokens(cinfo: dict[str, Any], include_id: bool = True) -> set[str]:
    """返回单个角色的稳定身份标识集合（id、name 与全部 aliases）。"""
    tokens: set[str] = set()
    if include_id:
        cid = str(cinfo.get("id") or "").strip()
        if cid:
            tokens.add(cid)
    cname = str(cinfo.get("name") or "").strip()
    if cname:
        tokens.add(cname)
    for alias in normalize_str_list(cinfo.get("aliases")):
        if alias:
            tokens.add(alias)
    return tokens


def foreshadowing_last_touch_num(info: dict[str, Any]) -> int:
    """获取伏笔最近触碰章节号（优先 last_touched_ch，缺省回退 planted_ch）。"""
    last_n = chapter_num(info.get("last_touched_ch", ""))
    if last_n > 0:
        return last_n
    return chapter_num(info.get("planted_ch", ""))


def parse_character_timeline_entries(state_text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """解析 character-state.md 中可选的「角色状态分章轨迹」与「动态关系演进」条目。"""
    state_events: list[dict[str, Any]] = []
    rel_events: list[dict[str, Any]] = []
    section = ""

    for raw in state_text.splitlines():
        if re.match(r"^##\s+", raw):
            if "分章轨迹" in raw or "State History" in raw or "状态轨迹" in raw:
                section = "state_history"
            elif "动态关系" in raw or "关系演进" in raw or "Relationships" in raw:
                section = "relationships"
            else:
                section = ""
            continue
        if not section:
            continue

        stripped = raw.strip()
        if not stripped.startswith("-"):
            continue

        if section == "state_history":
            # 格式：- **ch001 | lin-mo**：位置=…；状态=…
            m = re.match(
                r"^-\s+\*\*(ch\d+)\s*\|\s*([A-Za-z0-9_-]+)(?:[（(][^）)]*[）)])?\*\*\s*[:：]\s*(.+)$",
                stripped,
                re.I,
            )
            if m:
                state_events.append(
                    {
                        "chapter": m.group(1).lower(),
                        "chapter_num": chapter_num(m.group(1)),
                        "char_id": m.group(2).strip(),
                        "detail": m.group(3).strip(),
                        "raw": raw,
                    }
                )
        elif section == "relationships":
            # 格式：- **ch001 | lin-mo <-> chen-yu**：关系=试探戒备（说明）
            m = re.match(
                r"^-\s+\*\*(ch\d+)\s*\|\s*([A-Za-z0-9_-]+)\s*(?:<->|↔|—|--|-)\s*([A-Za-z0-9_-]+)\*\*\s*[:：]\s*(.+)$",
                stripped,
                re.I,
            )
            if m:
                a_id = m.group(2).strip()
                b_id = m.group(3).strip()
                pair = tuple(sorted((a_id, b_id)))
                rel_events.append(
                    {
                        "chapter": m.group(1).lower(),
                        "chapter_num": chapter_num(m.group(1)),
                        "char_a": a_id,
                        "char_b": b_id,
                        "pair": pair,
                        "detail": m.group(4).strip(),
                        "raw": raw,
                    }
                )

    return state_events, rel_events


def strip_spoiler_comments(text: str) -> str:
    """物理剥离 <!-- author-only ... --> 单注释块或 <!-- author-only -->...<!-- /author-only --> 双标签块。"""
    cleaned = re.sub(
        r"<!--\s*author-only\s*-->.*?<!--\s*/author-only\s*-->",
        "",
        text,
        flags=re.S | re.I,
    )
    cleaned = re.sub(
        r"<!--\s*author-only\b.*?-->",
        "",
        cleaned,
        flags=re.S | re.I,
    )
    # 清理多余连续空行
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


_HIDDEN_HEADING_RE = re.compile(
    r"(隐藏|幕后真相|Author\s*Truth|Spoiler|写稿隔离|保密设定|与秘密|的秘密$|^秘密)",
    re.I,
)


def strip_hidden_sections(md_text: str) -> str:
    """移除任意层级的隐藏/秘密/写稿隔离小节以及 author-only 注释块（防剧透）。"""
    text = strip_spoiler_comments(md_text)
    lines = text.splitlines()
    result: list[str] = []
    skip_level: int | None = None

    for line in lines:
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if skip_level is not None and level <= skip_level:
                skip_level = None
            if skip_level is None and _HIDDEN_HEADING_RE.search(title):
                skip_level = level
                continue
        if skip_level is None:
            result.append(line)

    return re.sub(r"\n{3,}", "\n\n", "\n".join(result)).strip()


def load_characters_meta(book_dir: Path) -> dict[str, dict[str, Any]]:
    """读取全部角色卡的基础元数据（id / name / aliases / status / first_appearance / death_chapter / path）。"""
    chars: dict[str, dict[str, Any]] = {}
    char_dir = book_dir / "bible" / "characters"
    if not char_dir.exists():
        return chars
    for f in sorted(char_dir.glob("*.md")):
        if f.name.startswith("_"):
            continue
        raw = f.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        cid = str(meta.get("id") or f.stem).strip()
        chars[cid] = {
            "id": cid,
            "name": str(meta.get("name") or "").strip(),
            "aliases": normalize_str_list(meta.get("aliases")),
            "role": str(meta.get("role") or "").strip(),
            "status": str(meta.get("status") or "").strip(),
            "first_appearance": str(meta.get("first_appearance") or "").strip(),
            "death_chapter": str(meta.get("death_chapter") or "").strip(),
            "path": f,
            "meta": meta,
            "body": body,
        }
    return chars


def parse_foreshadowing(path: Path) -> dict[str, dict[str, Any]]:
    """解析 tracking/foreshadowing.md，完整保留多行缩进字段并分离 author_truth。"""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    # 剥离示例 HTML 注释块，避免模板示例干扰
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    blocks = re.split(r"(?=^##\s+)", text, flags=re.M)
    items: dict[str, dict[str, Any]] = {}

    for block in blocks:
        stripped_block = block.strip()
        m = re.match(r"^##\s+([A-Za-z0-9_-]+)\s*\|\s*(.+)", stripped_block)
        if not m:
            continue
        fid = m.group(1).strip()
        info: dict[str, Any] = {
            "id": fid,
            "title": m.group(2).strip(),
            "raw_block": stripped_block,
            "safe_lines": [stripped_block.splitlines()[0]],
        }
        current_key: str | None = None
        for ln in stripped_block.splitlines()[1:]:
            kv = re.match(r"^\s*-\s*\*\*([a-zA-Z0-9_]+)\*\*\s*[:：]\s*(.*)$", ln)
            if kv:
                current_key = kv.group(1).strip().lower()
                val = strip_inline_comment(kv.group(2)).strip()
                info[current_key] = val
                if current_key != "author_truth":
                    info["safe_lines"].append(ln)
            else:
                # 延续上一字段的缩进子行或续行
                if current_key is not None and (ln.startswith("  ") or ln.startswith("\t") or not ln.strip()):
                    if current_key != "author_truth":
                        info["safe_lines"].append(ln)
                        if ln.strip():
                            prev = str(info.get(current_key, ""))
                            info[current_key] = (prev + "\n" + ln.strip()).strip()
                elif current_key != "author_truth":
                    info["safe_lines"].append(ln)
        items[fid] = info
    return items


def resolve_stage_craft_skills(book_cfg: dict[str, Any], stage: str) -> list[str]:
    """按阶段解析 enabled_craft_skills（向下兼容旧版扁平列表，也支持 all/beat/draft/polish 分阶段字典）。"""
    raw = book_cfg.get("enabled_craft_skills")
    if isinstance(raw, dict):
        combined = normalize_str_list(raw.get("all")) + normalize_str_list(raw.get(stage))
        return list(dict.fromkeys(combined))
    # 旧版扁平列表（或单值字符串）默认注入 draft 与 polish，不污染 beat 策划
    if stage in ("draft", "polish"):
        return list(dict.fromkeys(normalize_str_list(raw)))
    return []


def iter_configured_craft_skills(book_cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    """返回配置中声明的全部去重技法名及未知阶段键列表，供 check_continuity.py 校验。"""
    raw = book_cfg.get("enabled_craft_skills")
    if isinstance(raw, dict):
        all_skills: list[str] = []
        invalid_stages: list[str] = []
        for k, v in raw.items():
            stage_key = str(k).strip()
            if stage_key not in VALID_CRAFT_STAGES:
                invalid_stages.append(stage_key)
            all_skills.extend(normalize_str_list(v))
        return list(dict.fromkeys(all_skills)), invalid_stages
    return list(dict.fromkeys(normalize_str_list(raw))), []


def resolve_craft_skill_path(book_dir: Path, repo_root: Path, skill_name: str) -> Path | None:
    """按优先级解析 enabled_craft_skills 对应的技能文件路径（本书 local-skills 优先于引擎 skills）。"""
    candidates = [
        book_dir / "local-skills" / skill_name / "SKILL.md",
        book_dir / "local-skills" / f"{skill_name}.md",
        repo_root / "skills" / skill_name / "SKILL.md",
    ]
    for path in candidates:
        if path.exists() and path.is_file():
            return path
    return None
