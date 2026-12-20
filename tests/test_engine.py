#!/usr/bin/env python3
"""keyako-novel 引擎零依赖自动化单元测试套件。"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _lib import (  # noqa: E402
    load_book_config,
    parse_foreshadowing,
    parse_frontmatter,
    strip_hidden_sections,
    yaml_quote,
)
import pack_context  # noqa: E402


def run_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script_name), *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestSharedLib(unittest.TestCase):
    def test_multiline_yaml_list_and_hash_in_quotes(self) -> None:
        raw = """---
chapter: ch002
title: "档案 #02：夜雾" # 行尾注释应被剥离
pov:
  - char-a
  - char-b
cast:
  - char-a
  - char-b
mentions: []
word_target: 3000
---
正文内容
"""
        meta, body = parse_frontmatter(raw)
        self.assertEqual(meta["title"], "档案 #02：夜雾")
        self.assertEqual(meta["pov"], ["char-a", "char-b"])
        self.assertEqual(meta["cast"], ["char-a", "char-b"])
        self.assertEqual(meta["word_target"], 3000)
        self.assertEqual(body.strip(), "正文内容")

    def test_strip_hidden_sections_multilevel_and_author_only(self) -> None:
        md = """# 设定
## 1. 公开的秘密与流言
这里有街坊传闻，不应被误杀。

### 隐藏设定（三级标题也必须剥离）
真正凶手是房东。

### 正常公开三级标题
这一段应该恢复保留。

<!-- author-only
这段策划内部防剧透备忘必须物理删除。
-->

## 4. 隐藏设定与秘密
幕后黑手详情。
"""
        cleaned = strip_hidden_sections(md)
        self.assertIn("街坊传闻", cleaned)
        self.assertIn("这一段应该恢复保留", cleaned)
        self.assertNotIn("真正凶手是房东", cleaned)
        self.assertNotIn("策划内部防剧透备忘", cleaned)
        self.assertNotIn("幕后黑手详情", cleaned)

    def test_multiline_foreshadowing_author_truth_stripped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "foreshadowing.md"
            p.write_text(
                """## F001 | 钥匙
- **status**: active
- **planted_ch**: ch001
- **target_ch**: ch008
- **reader_knows**: 表面线索
- **author_truth**: 真实含义第一行
  - 缩进子行剧透 A
  - 缩进子行剧透 B
""",
                encoding="utf-8",
            )
            items = parse_foreshadowing(p)
            safe = "\n".join(items["F001"]["safe_lines"])
            self.assertIn("表面线索", safe)
            self.assertNotIn("真实含义第一行", safe)
            self.assertNotIn("缩进子行剧透 A", safe)
            self.assertNotIn("缩进子行剧透 B", safe)

    def test_yaml_quote_special_chars(self) -> None:
        self.assertEqual(yaml_quote("雾港: #01 档案"), '"雾港: #01 档案"')
        self.assertEqual(yaml_quote("normal-slug"), "normal-slug")


class TestPackContext(unittest.TestCase):
    def test_glossary_exact_match_no_false_positive(self) -> None:
        glossary = """| 词条 | 类别 | 统一写法与说明 |
| :--- | :--- | :--- |
| 雾港 | 地点 | 主舞台 |
| 白石 | 人物 | 尚未登场的妹妹 |
| 白石栞 | 人物 | 已登场青梅 |
| 白石桥 | 地点 | 老街石桥 |
"""
        filtered = pack_context.filter_glossary(glossary, {"白石", "shiraishi-sister"})
        self.assertNotIn("| 白石 |", filtered)
        self.assertIn("| 白石栞 |", filtered)
        self.assertIn("| 白石桥 |", filtered)

    def test_character_state_exact_heading_and_pov_isolation(self) -> None:
        state = """## 当前时间点
- **最新已同步章节**：ch001

## 角色实时状态
- **鹰原秋人（akito）**
  - **位置**：教室
  - **内心隐秘状态**：其实很紧张
- **白石栞（shiori）**
  - **位置**：图书室
  - **内心隐秘状态**：暗恋秋人多年
- **神宫寺汐（秋人的小学青梅）**
  - **位置**：海外
  - **外在可见状态**：准备转学
"""
        chars_meta = {
            "akito": {"id": "akito", "name": "鹰原秋人"},
            "shiori": {"id": "shiori", "name": "白石栞"},
            "shio": {"id": "shio", "name": "神宫寺汐"},
        }
        filtered = pack_context.filter_character_state(
            state,
            cast_ids=["akito", "shiori"],
            pov_ids=["akito"],
            chars_meta=chars_meta,
            cur_n=2,
        )
        # 未出场的神宫寺汐即使括号里写了“秋人”，也绝不能被误保留
        self.assertNotIn("神宫寺汐", filtered)
        # 非 POV 角色白石栞应被剥离“内心隐秘状态”并标注防读心提示
        self.assertIn("白石栞", filtered)
        self.assertIn("不可读心", filtered)
        self.assertNotIn("暗恋秋人多年", filtered)
        # 当前 POV 角色秋人的内心状态正常保留
        self.assertIn("其实很紧张", filtered)

    def test_reader_known_watermark_prevents_time_travel(self) -> None:
        rk = """# 读者已知
- **ch001**：第一章线索。
- **ch002**：第二章线索。
- **ch003**：第三章未来线索。
"""
        filtered = pack_context.filter_reader_known(rk, cur_n=2, cast_ids=[], chars_meta={}, f_ids=[])
        self.assertIn("第一章线索", filtered)
        self.assertNotIn("第二章线索", filtered)
        self.assertNotIn("第三章未来线索", filtered)

    def test_pack_context_full_pipeline_and_craft_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "test-book"
            res = run_script("init_book.py", "test-book", "--title", "测试: #1 书名", "--dest", str(book_dir))
            self.assertEqual(res.returncode, 0, res.stderr)
            # 默认不复制 _template.md / _review-template.md 防止版本漂移
            self.assertFalse((book_dir / "bible" / "characters" / "_template.md").exists())
            self.assertFalse((book_dir / "manuscript" / "chapters" / "_review-template.md").exists())
            # 书名带冒号和井号依然能被正确解析
            cfg, _, exists = load_book_config(book_dir)
            self.assertTrue(exists)
            self.assertEqual(cfg["title"], "测试: #1 书名")

            # 添加本地技法并以旧版扁平列表格式启用（验证向下兼容）
            (book_dir / "local-skills" / "dialogue-snap.md").write_text(
                "---\nname: dialogue-snap\n---\n对话要短促有力。", encoding="utf-8"
            )
            cfg_text = (book_dir / ".novel-kit.yaml").read_text(encoding="utf-8")
            cfg_text = re.sub(
                r"enabled_craft_skills:\n(?:\s+\w+:\s*\[\]\n)+",
                "enabled_craft_skills: [dialogue-snap]\n",
                cfg_text,
            )
            (book_dir / ".novel-kit.yaml").write_text(cfg_text, encoding="utf-8")

            # 添加角色卡与长章草稿测试骨架提取 + 严禁说破兜底屏蔽
            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 主角\nstatus: alive\nfirst_appearance: ch001\n---\n"
                "## 1. 声线\n简短。\n## 4. 隐藏设定与秘密\n绝密身世。",
                encoding="utf-8",
            )
            ch_dir = book_dir / "manuscript" / "chapters" / "ch001"
            ch_dir.mkdir(parents=True)
            (ch_dir / "beat.md").write_text(
                """---
chapter: ch001
title: 开篇
status: drafting
drafted_scenes: 1
pov: [hero]
cast: [hero]
foreshadowing_touch: []
word_target: 6000
---
# 信息披露边界
- **允许暴露**：雨夜相遇。
- **严禁说破**：旧版剧透原文绝不应出现。

<!-- author-only
新版剧透备忘也不应出现。
-->

# 场景节拍
1. 场景一。
2. 场景二。
""",
                encoding="utf-8",
            )
            long_draft = "## 场景一\n\n" + ("这是前半段关于红伞道具的重要段落。\n\n" * 60) + "末尾衔接段落。"
            (ch_dir / "draft.md").write_text(long_draft, encoding="utf-8")

            pack = run_script("pack_context.py", str(book_dir), "ch001", "--scene", "2", "--tail-chars", "120")
            self.assertEqual(pack.returncode, 0, pack.stderr)
            out = pack.stdout
            self.assertIn("对话要短促有力", out)
            self.assertIn("当前聚焦：场景 2", out)
            self.assertIn("前序已写段落骨架", out)
            self.assertIn("红伞道具", out)
            self.assertNotIn("旧版剧透原文绝不应出现", out)
            self.assertNotIn("新版剧透备忘也不应出现", out)
            self.assertNotIn("绝密身世", out)

    def test_stage_bound_craft_skills_and_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "stage-book"
            res = run_script("init_book.py", "stage-book", "--title", "分阶段测试书", "--dest", str(book_dir))
            self.assertEqual(res.returncode, 0, res.stderr)

            # 创建四个阶段的本地技法
            (book_dir / "local-skills" / "shared-tone.md").write_text("---\nname: shared-tone\n---\n全阶段通用基调。", encoding="utf-8")
            (book_dir / "local-skills" / "beat-hook.md").write_text("---\nname: beat-hook\n---\n仅策划用悬疑钩子法则。", encoding="utf-8")
            (book_dir / "local-skills" / "draft-sensory.md").write_text("---\nname: draft-sensory\n---\n仅写稿用五感描写技巧。", encoding="utf-8")
            (book_dir / "local-skills" / "polish-trim.md").write_text("---\nname: polish-trim\n---\n仅审稿用对话删冗清单。", encoding="utf-8")

            cfg_text = (book_dir / ".novel-kit.yaml").read_text(encoding="utf-8")
            cfg_text = re.sub(
                r"enabled_craft_skills:\n(?:\s+\w+:\s*\[\]\n)+",
                (
                    "enabled_craft_skills:\n"
                    "  all: [shared-tone]\n"
                    "  beat:\n"
                    "    - beat-hook\n"
                    "  draft: [draft-sensory]\n"
                    "  polish: [polish-trim]\n"
                ),
                cfg_text,
            )
            (book_dir / ".novel-kit.yaml").write_text(cfg_text, encoding="utf-8")

            # 准备角色、真相、大纲、伏笔与 ch001/ch002
            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 林默\nstatus: alive\nfirst_appearance: ch001\n---\n"
                "## 1. 声线\n简短。\n## 4. 隐藏设定与秘密\n角色绝密身世。",
                encoding="utf-8",
            )
            (book_dir / "bible" / "characters" / "fallen.md").write_text(
                "---\nid: fallen\nname: 旧友\nstatus: dead\ndeath_chapter: ch001\n---\n",
                encoding="utf-8",
            )
            (book_dir / "manuscript" / "outline.md").write_text(
                "# 大纲\n- `ch002`：码头冲突。\n- `ch003`：揭开老账本。\n", encoding="utf-8"
            )
            (book_dir / "tracking" / "author-truth.md").write_text(
                "# 幕后真相\n- T001：真正纵火犯是港务局长。\n", encoding="utf-8"
            )
            (book_dir / "tracking" / "reader-known.md").write_text(
                "# 读者已知\n- **ch001**：发现钥匙。\n- **ch002**：开发商上门。\n- **ch003**：未来未知线索。\n",
                encoding="utf-8",
            )
            (book_dir / "tracking" / "foreshadowing.md").write_text(
                "## F001 | 漏埋伏笔\n- **status**: unplanted\n- **planted_ch**: ch002\n- **target_ch**: ch006\n- **priority**: high\n- **reader_knows**: 表面线索A\n- **author_truth**: 真相A\n\n"
                "## F002 | 逾期伏笔\n- **status**: active\n- **planted_ch**: ch001\n- **target_ch**: ch002\n- **priority**: high\n- **reader_knows**: 表面线索B\n- **author_truth**: 真相B\n\n"
                "## F003 | 本章到期伏笔\n- **status**: active\n- **planted_ch**: ch001\n- **target_ch**: ch003\n- **priority**: medium\n- **reader_knows**: 表面线索C\n- **author_truth**: 真相C\n",
                encoding="utf-8",
            )
            ch2 = book_dir / "manuscript" / "chapters" / "ch002"
            ch2.mkdir(parents=True)
            (ch2 / "beat.md").write_text(
                """---
chapter: ch002
title: 码头冲突
status: drafted
pov: hero
cast: [hero]
foreshadowing_touch: [F002]
word_target: 2000
---
# 本章目标与情绪走向
- **核心任务**：试探修表匠口风。
# 信息披露边界
- **允许暴露**：开发商急于收店。
<!-- author-only
隐藏自查：绝不能提港务局长。
-->
# 场景节拍
1. **场景 1**：修表铺交锋。
# 章末钩子
- 西装男盯上青铜钥匙。
""",
                encoding="utf-8",
            )
            (ch2 / "draft.md").write_text("第二章正文内容。", encoding="utf-8")
            (ch2 / "review.md").write_text(
                "---\nchapter: ch002\nstatus: pending_confirmation\n---\n- [x] P1：修改第一句。\n",
                encoding="utf-8",
            )

            # 1) --mode beat：ch003/beat.md 尚未创建也应正常运行，包含 Preflight、大纲锚点、真相与 beat 技法
            beat_pack = run_script("pack_context.py", str(book_dir), "ch003", "--mode", "beat")
            self.assertEqual(beat_pack.returncode, 0, beat_pack.stderr)
            bout = beat_pack.stdout
            self.assertIn("全阶段通用基调", bout)
            self.assertIn("仅策划用悬疑钩子法则", bout)
            self.assertNotIn("仅写稿用五感描写技巧", bout)
            self.assertNotIn("仅审稿用对话删冗清单", bout)
            self.assertIn("尚未 `synced`", bout)
            self.assertIn("fallen", bout)
            self.assertIn("漏埋提醒", bout)
            self.assertIn("已逾期伏笔", bout)
            self.assertIn("本章到期伏笔", bout)
            self.assertIn("揭开老账本", bout)
            self.assertIn("真正纵火犯是港务局长", bout)

            # 2) --mode draft：物理防剧透隔离 + 仅加载 all + draft 技法
            draft_pack = run_script("pack_context.py", str(book_dir), "ch002", "--mode", "draft")
            self.assertEqual(draft_pack.returncode, 0, draft_pack.stderr)
            dout = draft_pack.stdout
            self.assertIn("全阶段通用基调", dout)
            self.assertIn("仅写稿用五感描写技巧", dout)
            self.assertNotIn("仅策划用悬疑钩子法则", dout)
            self.assertNotIn("仅审稿用对话删冗清单", dout)
            self.assertNotIn("真正纵火犯是港务局长", dout)
            self.assertNotIn("隐藏自查", dout)
            self.assertNotIn("角色绝密身世", dout)

            # 3) --mode polish：物理防剧透隔离 + 仅加载 all + polish 技法 + 冻结验收清单 + review.md 快照 + 含本章水位 reader-known
            polish_pack = run_script("pack_context.py", str(book_dir), "ch002", "--mode", "polish")
            self.assertEqual(polish_pack.returncode, 0, polish_pack.stderr)
            pout = polish_pack.stdout
            self.assertIn("全阶段通用基调", pout)
            self.assertIn("仅审稿用对话删冗清单", pout)
            self.assertNotIn("仅策划用悬疑钩子法则", pout)
            self.assertNotIn("仅写稿用五感描写技巧", pout)
            self.assertIn("本章冻结目标验收清单", pout)
            self.assertIn("T01 [目标与情绪]", pout)
            self.assertIn("[伏笔触碰]", pout)
            self.assertIn("已有审稿意见快照", pout)
            self.assertIn("P1：修改第一句", pout)
            self.assertIn("开发商上门", pout)
            self.assertNotIn("未来未知线索", pout)
            self.assertNotIn("真正纵火犯是港务局长", pout)
            self.assertNotIn("真相B", pout)
            self.assertNotIn("隐藏自查", pout)

    def test_character_history_watermark_and_relationship_preflight(self) -> None:
        state = """## 当前时间点
- **最新已同步章节**：ch005

## 角色实时状态
- **鹰原秋人（akito）**
  - **位置**：市立医院病房
  - **外在可见状态**：右臂骨折打着石膏
- **白石栞（shiori）**
  - **位置**：车站
  - **外在可见状态**：拖着行李箱

## 角色状态分章轨迹（可选 · 供历史水位回溯）
- **ch001 | akito**：位置=高二A班；状态=正常，初次发现旧信封
- **ch002 | akito**：位置=图书室；状态=轻微擦伤
- **ch004 | akito**：位置=码头；状态=右臂骨折
- **ch001 | shiori**：位置=图书室；状态=神情平静
- **ch001 | shio**：位置=海外；状态=未登场

## 动态关系演进（可选 · 供写前 Preflight 冲突预警）
- **ch001 | akito <-> shiori**：关系=试探拉近（共用旧伞）
- **ch003 | akito <-> shiori**：关系=彻底决裂（因隐瞒旧信爆发争吵）
- **ch004 | akito <-> shio**：关系=久别重逢（转学归来）
"""
        chars_meta = {
            "akito": {"id": "akito", "name": "鹰原秋人", "status": "alive"},
            "shiori": {"id": "shiori", "name": "白石栞", "status": "alive"},
            "shio": {"id": "shio", "name": "神宫寺汐", "status": "alive"},
        }
        # 返工重写 ch002 时，应自动启用历史水位回溯，屏蔽 ch005 未来实时快照（医院/骨折）与 ch003 决裂
        rewritten = pack_context.filter_character_state(
            state,
            cast_ids=["akito", "shiori"],
            pov_ids=["akito"],
            chars_meta=chars_meta,
            cur_n=2,
            include_current=False,
        )
        self.assertIn("历史水位自动回溯", rewritten)
        self.assertNotIn("右臂骨折", rewritten)
        self.assertNotIn("市立医院病房", rewritten)
        self.assertIn("初次发现旧信封", rewritten)
        self.assertNotIn("轻微擦伤", rewritten)
        self.assertNotIn("| shio**", rewritten)
        self.assertNotIn("未登场", rewritten)
        self.assertNotIn("久别重逢", rewritten)
        self.assertIn("试探拉近", rewritten)
        self.assertNotIn("彻底决裂", rewritten)

        # --mode beat 在 ch005 策划时，应对截至 ch003 的“彻底决裂”发出关系张力提醒
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "rel-book"
            run_script("init_book.py", "rel-book", "--dest", str(book_dir))
            (book_dir / "tracking" / "character-state.md").write_text(state, encoding="utf-8")
            (book_dir / "bible" / "characters" / "akito.md").write_text(
                "---\nid: akito\nname: 鹰原秋人\nstatus: alive\n---\n", encoding="utf-8"
            )
            (book_dir / "bible" / "characters" / "shiori.md").write_text(
                "---\nid: shiori\nname: 白石栞\nstatus: alive\n---\n", encoding="utf-8"
            )
            beat_res = run_script("pack_context.py", str(book_dir), "ch005", "--mode", "beat")
            self.assertEqual(beat_res.returncode, 0, beat_res.stderr)
            self.assertIn("关系张力提醒", beat_res.stdout)
            self.assertIn("彻底决裂", beat_res.stdout)

    def test_pack_context_sync_mode_preflight_and_window_alert(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "sync-book"
            run_script("init_book.py", "sync-book", "--dest", str(book_dir))
            (book_dir / "tracking" / "rolling-summary.md").write_text(
                "# 滚动摘要\n\n## 近期逐章摘要\n"
                + "\n".join(f"- **ch{i:03d}**：第 {i} 章剧情摘要。" for i in range(1, 9))
                + "\n",
                encoding="utf-8",
            )
            ch8 = book_dir / "manuscript" / "chapters" / "ch008"
            ch9 = book_dir / "manuscript" / "chapters" / "ch009"
            ch8.mkdir(parents=True)
            ch9.mkdir(parents=True)
            (ch8 / "beat.md").write_text("---\nchapter: ch008\nstatus: drafted\n---\n", encoding="utf-8")
            (ch9 / "beat.md").write_text(
                "---\nchapter: ch009\nstatus: drafted\npov: hero\ncast: [hero]\nforeshadowing_touch: [F009]\n---\n细纲正文\n",
                encoding="utf-8",
            )
            (ch9 / "review.md").write_text(
                "---\nchapter: ch009\nstatus: pending_confirmation\n---\n", encoding="utf-8"
            )

            # 缺少 draft.md 时应报错返回非零退出码
            missing = run_script("pack_context.py", str(book_dir), "ch009", "--mode", "sync")
            self.assertNotEqual(missing.returncode, 0)

            (ch9 / "draft.md").write_text("第九章定稿正文内容，用于验证章后同步一键打包。", encoding="utf-8")
            sync_pack = run_script("pack_context.py", str(book_dir), "ch009", "--mode", "sync")
            self.assertEqual(sync_pack.returncode, 0, sync_pack.stderr)
            sout = sync_pack.stdout
            self.assertIn("章后同步上下文包", sout)
            self.assertIn("已有 8 条（≥ 8 章）", sout)
            self.assertIn("pending_confirmation", sout)
            self.assertIn("前序章节 `ch008` 尚未 `synced`", sout)
            self.assertIn("第九章定稿正文内容", sout)
            self.assertIn("作者事实 vs. 派生投影", sout)

    def test_character_aliases_across_pack_lint_and_continuity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "alias-book"
            run_script("init_book.py", "alias-book", "--dest", str(book_dir))
            # 设置较小的 max_reader_known_entries 以测试别名相关性召回
            cfg_path = book_dir / ".novel-kit.yaml"
            cfg_path.write_text(
                cfg_path.read_text(encoding="utf-8")
                .replace("max_reader_known_entries: 40", "max_reader_known_entries: 4")
                .replace("recent_reader_known_chapters: 8", "recent_reader_known_chapters: 1"),
                encoding="utf-8",
            )
            (book_dir / "bible" / "characters" / "lin-mo.md").write_text(
                "---\nid: lin-mo\nname: 林默\naliases: [小林]\nstatus: alive\nfirst_appearance: ch001\n---\n## 1. 声线\n简短。\n",
                encoding="utf-8",
            )
            (book_dir / "bible" / "characters" / "chen-yu.md").write_text(
                "---\nid: chen-yu\nname: 陈屿\naliases: [修表匠, 老陈]\nstatus: alive\nfirst_appearance: ch001\n---\n## 1. 声线\n平淡。\n",
                encoding="utf-8",
            )
            (book_dir / "bible" / "characters" / "future-boss.md").write_text(
                "---\nid: future-boss\nname: 周启明\naliases: [港务局长]\nstatus: alive\nfirst_appearance: ch010\n---\n",
                encoding="utf-8",
            )
            (book_dir / "bible" / "glossary.md").write_text(
                "| 词条 | 类别 | 说明 |\n| :--- | :--- | :--- |\n"
                "| 修表匠 | 人物 | 隔壁铺子老板 |\n"
                "| 港务局长 | 人物 | 尚未登场的幕后人物 |\n",
                encoding="utf-8",
            )
            (book_dir / "tracking" / "reader-known.md").write_text(
                "# 读者已知\n"
                "- **ch001**：老陈在雨夜借出黑伞。\n"
                "- **ch002**：路人甲买了份报纸。\n"
                "- **ch003**：巷口便利店打折。\n"
                "- **ch004**：码头工人换班。\n"
                "- **ch005**：昨天开始起雾。\n",
                encoding="utf-8",
            )
            (book_dir / "tracking" / "character-state.md").write_text(
                "## 当前时间点\n- **最新已同步章节**：ch005\n\n## 角色实时状态\n"
                "- **老陈**\n  - **位置**：修表铺\n  - **内心隐秘状态**：其实认出了钥匙\n",
                encoding="utf-8",
            )
            ch6 = book_dir / "manuscript" / "chapters" / "ch006"
            ch6.mkdir(parents=True)
            (ch6 / "beat.md").write_text(
                "---\nchapter: ch006\nstatus: beat_approved\npov: lin-mo\ncast: [lin-mo, chen-yu]\nmentions: []\n---\n# 场景节拍\n1. 对话。\n",
                encoding="utf-8",
            )

            pack = run_script("pack_context.py", str(book_dir), "ch006")
            self.assertEqual(pack.returncode, 0, pack.stderr)
            # 1) 未登场角色别名“港务局长”被 glossary 过滤，已登场别名“修表匠”保留
            self.assertNotIn("港务局长", pack.stdout)
            self.assertIn("修表匠", pack.stdout)
            # 2) 超限折叠时，仅提及别名“老陈”的 ch001 条目仍因相关性被保留
            self.assertIn("老陈在雨夜借出黑伞", pack.stdout)
            # 3) character-state 中用别名“老陈”作标题也能识别为非 POV 角色并剥离内心隐秘状态
            self.assertIn("不可读心", pack.stdout)
            self.assertNotIn("其实认出了钥匙", pack.stdout)

            # 4) lint_prose 应豁免别名“修表匠”，不把高频出现的“修表匠说”误报为短语复读
            filler = "潮湿海风吹过老街青石板路，远处汽笛低鸣，铺面玻璃沾满细碎水珠。" * 30
            (ch6 / "draft.md").write_text(
                ("修表匠说今天还会下雨，老陈顺手把桌上的发条收好。" * 6) + "\n\n" + filler,
                encoding="utf-8",
            )
            lint = run_script("lint_prose.py", str(book_dir), "ch006")
            self.assertEqual(lint.returncode, 0, lint.stderr)
            self.assertNotIn("修表匠", lint.stdout)

            # 5) 两个角色卡绑定同一别名应触发 check_continuity 警告
            (book_dir / "bible" / "characters" / "future-boss.md").write_text(
                "---\nid: future-boss\nname: 周启明\naliases: [老陈]\nstatus: alive\nfirst_appearance: ch010\n---\n",
                encoding="utf-8",
            )
            chk = run_script("check_continuity.py", str(book_dir), "--strict")
            self.assertNotEqual(chk.returncode, 0)
            self.assertIn("角色别名冲突：'老陈'", chk.stdout)

    def test_pack_context_working_set_stats_and_budget_warning(self) -> None:
        res = run_script(
            "pack_context.py", "examples/demo-book", "ch002", "--mode", "draft", "--stats", "--budget-chars", "500"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        # stderr 应包含工作集统计与超预算预警，stdout 保持纯净不被污染
        self.assertIn("[WARN] 上下文工作集超出预算", res.stderr)
        self.assertIn("体积前三", res.stderr)
        self.assertIn("[STATS] 上下文工作集分布", res.stderr)
        self.assertIn("估算 ~", res.stderr)
        self.assertNotIn("[STATS]", res.stdout)
        self.assertNotIn("[WARN] 上下文工作集超出预算", res.stdout)

        # 关闭预算预警（--budget-chars 0）后不应触发超预算 WARN
        res_off = run_script("pack_context.py", "examples/demo-book", "ch002", "--budget-chars", "0")
        self.assertEqual(res_off.returncode, 0, res_off.stderr)
        self.assertNotIn("[WARN] 上下文工作集超出预算", res_off.stderr)


class TestContinuityAndLint(unittest.TestCase):
    def test_demo_book_full_regression(self) -> None:
        chk = run_script("check_continuity.py", "examples/demo-book", "--strict")
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
        lint1 = run_script("lint_prose.py", "examples/demo-book", "ch001")
        self.assertEqual(lint1.returncode, 0, lint1.stdout + lint1.stderr)
        lint2 = run_script("lint_prose.py", "examples/demo-book", "ch002")
        self.assertEqual(lint2.returncode, 0, lint2.stdout + lint2.stderr)
        self.assertIn("规则命中 0 处", lint2.stdout)

    def test_continuity_catches_dead_unplanted_invalid_status_and_multipov(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "err-book"
            run_script("init_book.py", "err-book", "--dest", str(book_dir))
            (book_dir / "bible" / "characters" / "a.md").write_text(
                "---\nid: a\nname: 甲\nstatus: dead\ndeath_chapter: ch001\n---\n", encoding="utf-8"
            )
            (book_dir / "bible" / "characters" / "b.md").write_text(
                "---\nid: b\nname: 乙\nstatus: alive\n---\n", encoding="utf-8"
            )
            (book_dir / "tracking" / "foreshadowing.md").write_text(
                "## F001 | 漏埋伏笔\n- **status**: unplanted\n- **planted_ch**: ch001\n- **target_ch**: ch005\n",
                encoding="utf-8",
            )
            ch1 = book_dir / "manuscript" / "chapters" / "ch001"
            ch2 = book_dir / "manuscript" / "chapters" / "ch002"
            ch1.mkdir(parents=True)
            ch2.mkdir(parents=True)
            (ch1 / "beat.md").write_text(
                "---\nchapter: ch001\nstatus: synced\npov: [a, b]\ncast: [a, b]\n---\n", encoding="utf-8"
            )
            (ch1 / "draft.md").write_text("第一章正文", encoding="utf-8")
            (ch2 / "beat.md").write_text(
                "---\nchapter: ch002\nstatus: bad_status\npov: [b]\ncast: [a, b]\nmentions: [ghost]\n---\n",
                encoding="utf-8",
            )
            chk = run_script("check_continuity.py", str(book_dir))
            self.assertNotEqual(chk.returncode, 0)
            self.assertIn("已于 ch001 死亡", chk.stdout)
            self.assertIn("status='bad_status' 非法", chk.stdout)
            self.assertIn("仍为 unplanted", chk.stdout)
            self.assertIn("mentions 中引用的角色 'ghost'", chk.stdout)
            # ch001 的多视角 pov: [a, b] 全部在 cast 中，不应误报 pov 警告
            self.assertNotIn("ch001: 视角角色", chk.stdout)

    def test_lint_custom_config_micro_action_and_para_lead(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "wuxia-book"
            run_script("init_book.py", "wuxia-book", "--dest", str(book_dir))
            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 沈炼\nstatus: alive\n---\n"
                "## 2. 行动与情绪外化\n- **微动作习惯**：思考时摩挲刀柄。\n",
                encoding="utf-8",
            )
            ch1 = book_dir / "manuscript" / "chapters" / "ch001"
            ch1.mkdir(parents=True)
            (ch1 / "beat.md").write_text(
                "---\nchapter: ch001\nstatus: drafted\npov: hero\ncast: [hero]\nword_target: 800\n---\n",
                encoding="utf-8",
            )
            # 武侠高频“轻功/微臣”在默认双字阈值下不应误报，但连刷 3 次“摩挲刀柄”和连续 3 段“他”开头应预警
            draft_text = (
                "他施展轻功掠过屋脊，微臣奉命前来巡夜，轻功步法稳健，微风吹动衣袂，轻衫猎猎作响，微雨斜飞，轻步落地，微光照见巷口。\n\n"
                "他低头摩挲刀柄，仔细打量石阶上的脚印，又运起轻功跃上高墙，微弱灯火映出长街寂静。\n\n"
                "他再次摩挲刀柄，目光扫过屋檐，心中思量前夜微末线索与轻重缓急。\n\n"
                "城楼钟声响起，沈炼第三次摩挲刀柄，转身步入夜色。" + ("长街寂静无声，只有更夫敲梆走过青石巷口。" * 18)
            )
            (ch1 / "draft.md").write_text(draft_text, encoding="utf-8")

            lint = run_script("lint_prose.py", str(book_dir), "ch001")
            self.assertEqual(lint.returncode, 0, lint.stderr)
            self.assertNotIn("高频修饰词「轻」过载", lint.stdout)
            self.assertNotIn("高频修饰词「微」过载", lint.stdout)
            self.assertIn("段落起手同构", lint.stdout)
            self.assertIn("角色微动作高频复读（沈炼）：「摩挲刀柄」", lint.stdout)

    def test_lint_modern_register_check_and_toggle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "campus-book"
            run_script("init_book.py", "campus-book", "--dest", str(book_dir))
            ch1 = book_dir / "manuscript" / "chapters" / "ch001"
            ch1.mkdir(parents=True)
            (ch1 / "beat.md").write_text(
                "---\nchapter: ch001\nstatus: drafted\npov: hero\ncast: []\n---\n", encoding="utf-8"
            )
            (ch1 / "draft.md").write_text(
                "他手里拎着便当和便签，哪怕即便再方便也不急。\n"
                "秋人接得很顺口。他不紧不慢地往前走，脚步便自然放慢了一分，空气里浮着若有似无的花香。\n",
                encoding="utf-8",
            )
            # 默认 modern_register_check: true 应命中四类隐性 AI 腔，且不误杀 便当/便签/方便/即便
            lint_on = run_script("lint_prose.py", str(book_dir), "ch001")
            self.assertEqual(lint_on.returncode, 0, lint_on.stderr)
            self.assertIn("pattern:literary-bian", lint_on.stdout)
            self.assertIn("pattern:pseudo-quantifier", lint_on.stdout)
            self.assertIn("pattern:prose-filler-idiom", lint_on.stdout)
            self.assertIn("pattern:commentary-tag", lint_on.stdout)
            self.assertNotIn("L1 ", lint_on.stdout)

            # 古风/武侠书在 .novel-kit.yaml 中关闭 modern_register_check 后，不再触发这四类规则
            cfg_path = book_dir / ".novel-kit.yaml"
            cfg_path.write_text(
                cfg_path.read_text(encoding="utf-8").replace(
                    "modern_register_check: true", "modern_register_check: false"
                ),
                encoding="utf-8",
            )
            lint_off = run_script("lint_prose.py", str(book_dir), "ch001")
            self.assertEqual(lint_off.returncode, 0, lint_off.stderr)
            self.assertIn("规则命中 0 处", lint_off.stdout)

    def test_continuity_validates_stage_skills_and_review_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "rev-book"
            run_script("init_book.py", "rev-book", "--dest", str(book_dir))
            cfg_path = book_dir / ".novel-kit.yaml"
            cfg_text = re.sub(
                r"enabled_craft_skills:\n(?:\s+\w+:\s*\[\]\n)+",
                (
                    "enabled_craft_skills:\n"
                    "  beat: [missing-skill]\n"
                    "  typo_stage: []\n"
                ),
                cfg_path.read_text(encoding="utf-8"),
            )
            cfg_path.write_text(cfg_text, encoding="utf-8")

            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 主角\nstatus: alive\n---\n", encoding="utf-8"
            )
            (book_dir / "bible" / "characters" / "_index.md").write_text(
                "| ID | 姓名 | 角色定位 | 状态 | 首次登场 |\n"
                "| :--- | :--- | :--- | :--- | :--- |\n"
                "| hero | 主角 | protagonist | alive | ch001 |\n",
                encoding="utf-8",
            )
            ch1 = book_dir / "manuscript" / "chapters" / "ch001"
            ch1.mkdir(parents=True)
            (ch1 / "beat.md").write_text(
                "---\nchapter: ch001\nstatus: synced\npov: hero\ncast: [hero]\n---\n", encoding="utf-8"
            )
            (ch1 / "draft.md").write_text("第一章正文", encoding="utf-8")
            (ch1 / "review.md").write_text(
                "---\nchapter: ch001\nstatus: pending_confirmation\n---\n", encoding="utf-8"
            )
            chk = run_script("check_continuity.py", str(book_dir), "--strict")
            self.assertNotEqual(chk.returncode, 0)
            self.assertIn("未识别阶段键 'typo_stage'", chk.stdout)
            self.assertIn("启用了可选技法 'missing-skill'", chk.stdout)
            self.assertIn("review.md 仍处于 pending_confirmation", chk.stdout)

            # 非法 review status 应报 ERROR
            (ch1 / "review.md").write_text(
                "---\nchapter: ch001\nstatus: wrong_val\n---\n", encoding="utf-8"
            )
            chk2 = run_script("check_continuity.py", str(book_dir))
            self.assertNotEqual(chk2.returncode, 0)
            self.assertIn("review.md 的 status='wrong_val' 非法", chk2.stdout)

    def test_foreshadowing_dormant_and_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "fs-book"
            run_script("init_book.py", "fs-book", "--dest", str(book_dir))
            cfg_path = book_dir / ".novel-kit.yaml"
            cfg_path.write_text(
                cfg_path.read_text(encoding="utf-8").replace("dormant_chapters: 15", "dormant_chapters: 5"),
                encoding="utf-8",
            )
            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 主角\nstatus: alive\n---\n", encoding="utf-8"
            )
            (book_dir / "bible" / "characters" / "_index.md").write_text(
                "| ID | 姓名 | 角色定位 | 状态 | 首次登场 |\n"
                "| :--- | :--- | :--- | :--- | :--- |\n"
                "| hero | 主角 | protagonist | alive | ch001 |\n",
                encoding="utf-8",
            )
            (book_dir / "tracking" / "foreshadowing.md").write_text(
                "## F001 | 长线沉寂伏笔\n"
                "- **status**: active\n"
                "- **planted_ch**: ch001\n"
                "- **last_touched_ch**: ch002\n"
                "- **target_ch**: ch030\n"
                "- **priority**: high\n"
                "- **reader_knows**: 旧怀表停在三点。\n"
                "- **author_truth**: 案发时刻。\n\n"
                "## F002 | 候选自然细节\n"
                "- **status**: candidate\n"
                "- **planted_ch**: ch004\n"
                "- **priority**: low\n"
                "- **reader_knows**: 门卫左耳有疤。\n",
                encoding="utf-8",
            )
            ch8 = book_dir / "manuscript" / "chapters" / "ch008"
            ch8.mkdir(parents=True)
            (ch8 / "beat.md").write_text(
                "---\nchapter: ch008\nstatus: synced\npov: hero\ncast: [hero]\n---\n", encoding="utf-8"
            )
            (ch8 / "draft.md").write_text("第八章正文", encoding="utf-8")

            # ch008 - ch002 = 6 >= 5 应触发沉寂警告；candidate 不应报错
            chk = run_script("check_continuity.py", str(book_dir), "--strict")
            self.assertNotEqual(chk.returncode, 0)
            self.assertIn("长期沉寂", chk.stdout)
            self.assertIn("F001", chk.stdout)
            self.assertNotIn("F002", chk.stdout)

            # --mode beat 策划 ch009 应把 F001 归入长期沉寂桶、F002 归入候选线索桶
            beat_pack = run_script("pack_context.py", str(book_dir), "ch009", "--mode", "beat")
            self.assertEqual(beat_pack.returncode, 0, beat_pack.stderr)
            self.assertIn("长期沉寂伏笔", beat_pack.stdout)
            self.assertIn("候选线索（candidate", beat_pack.stdout)
            self.assertIn("案发时刻", beat_pack.stdout)

            # 更新 last_touched_ch 到 ch007 后（8 - 7 = 1 < 5），沉寂警告应消除
            fs_path = book_dir / "tracking" / "foreshadowing.md"
            fs_path.write_text(
                fs_path.read_text(encoding="utf-8").replace("last_touched_ch**: ch002", "last_touched_ch**: ch007"),
                encoding="utf-8",
            )
            chk_ok = run_script("check_continuity.py", str(book_dir), "--strict")
            self.assertEqual(chk_ok.returncode, 0, chk_ok.stdout + chk_ok.stderr)

    def test_book_stats_and_export_book(self) -> None:
        # 1. book_stats.py Markdown 与 JSON 输出
        st_md = run_script("book_stats.py", "examples/demo-book")
        self.assertEqual(st_md.returncode, 0, st_md.stderr)
        self.assertIn("雾港旧书店", st_md.stdout)
        self.assertIn("ch001", st_md.stdout)
        self.assertIn("ch002", st_md.stdout)

        st_json = run_script("book_stats.py", "examples/demo-book", "--json")
        self.assertEqual(st_json.returncode, 0, st_json.stderr)
        payload = json.loads(st_json.stdout)
        self.assertEqual(payload["summary"]["written_chapters"], 2)
        self.assertEqual(payload["summary"]["synced_chapters"], 1)
        self.assertEqual(payload["summary"]["total_net_chars"], 1914)
        self.assertEqual(payload["foreshadowing"]["by_status"]["active"], 2)

        # 2. export_book.py：全书 MD、--only-synced 过滤与纯文本 TXT 输出
        with tempfile.TemporaryDirectory() as tmp:
            md_out = Path(tmp) / "full.md"
            ex_md = run_script("export_book.py", "examples/demo-book", "--format", "md", "--out", str(md_out))
            self.assertEqual(ex_md.returncode, 0, ex_md.stderr)
            md_text = md_out.read_text(encoding="utf-8")
            self.assertIn("# 雾港旧书店", md_text)
            self.assertIn("## 第 1 章：", md_text)
            self.assertIn("## 第 2 章：", md_text)

            ex_synced = run_script("export_book.py", "examples/demo-book", "--format", "txt", "--only-synced")
            self.assertEqual(ex_synced.returncode, 0, ex_synced.stderr)
            self.assertIn("第 1 章", ex_synced.stdout)
            self.assertNotIn("第 2 章", ex_synced.stdout)
            self.assertNotIn("## ", ex_synced.stdout)

    def test_lint_prose_all_mode_drift_and_cross_chapter_repetition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            book_dir = Path(tmp) / "drift-book"
            run_script("init_book.py", "drift-book", "--dest", str(book_dir))
            (book_dir / "bible" / "characters" / "hero.md").write_text(
                "---\nid: hero\nname: 沈炼\nstatus: alive\n---\n"
                "## 2. 行动与情绪外化\n- **微动作习惯**：思索时摩挲刀柄。\n",
                encoding="utf-8",
            )
            # 为每章生成互不重复的填充段落（保证净字数 > 500 且不干扰跨章短语复读排名）
            chapter_fillers = [
                "".join(f"第甲卷第{k}段记录城南茶馆清晨卖浆煮豆花与老掌柜拨算盘的琐碎见闻。" for k in range(1, 22)),
                "".join(f"第乙卷第{k}段描写码头搬运工扛麻袋卸盐包并听轮船拉响汽笛的忙碌景象。" for k in range(1, 22)),
                "".join(f"第丙卷第{k}段记述书铺伙计整理泛黄线装旧籍并修补虫蛀封皮的安静午后。" for k in range(1, 22)),
                "".join(f"第丁卷第{k}段描绘西市铁匠铺炉火通红挥锤锻打农具并冒出白烟的傍晚街角。" for k in range(1, 22)),
                "".join(f"第戊卷第{k}段写到北城钟楼守夜人点亮风灯巡视城墙垛口与石阶的深夜片刻。" for k in range(1, 22)),
            ]
            for i in range(1, 6):
                ch_dir = book_dir / "manuscript" / "chapters" / f"ch{i:03d}"
                ch_dir.mkdir(parents=True)
                (ch_dir / "beat.md").write_text(
                    f"---\nchapter: ch{i:03d}\nstatus: drafted\npov: hero\ncast: [hero]\n---\n",
                    encoding="utf-8",
                )
                extra = ""
                # ch002..ch005 每章仅 2 次“摩挲刀柄”（单章不超 3 次，但跨 4 章累计 8 次应触发跨章微动作预警）
                if i >= 2:
                    extra += "他站定摩挲刀柄，片刻后又摩挲刀柄。\n\n"
                # ch003..ch005 每章 2 次“冷雨打湿”（累计 6 次应触发跨章高频短语复读）
                if i >= 3:
                    extra += "巷口冷雨打湿青砖，檐角冷雨打湿长衫。\n\n"
                # ch004..ch005 破折号突然飙升（每千字 > 5 次，相对前 3 章 0 次应触发漂移预警）
                if i >= 4:
                    extra += "门开了——风灌进来——灯光晃动——人影闪过——脚步顿住。\n\n"
                (ch_dir / "draft.md").write_text(extra + chapter_fillers[i - 1], encoding="utf-8")

            res = run_script("lint_prose.py", str(book_dir), "--all", "--window", "5")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("全书去味与文风漂移体检", res.stdout)
            self.assertIn("[DRIFT]", res.stdout)
            self.assertIn("破折号「——」", res.stdout)
            self.assertIn("[CROSS-WARN]", res.stdout)
            self.assertIn("跨章微动作连续复读（沈炼）：「摩挲刀柄」", res.stdout)
            self.assertIn("跨章高频短语复读：「冷雨打湿」", res.stdout)

            # JSON 模式校验
            res_json = run_script("lint_prose.py", str(book_dir), "--all", "--json")
            self.assertEqual(res_json.returncode, 0, res_json.stderr)
            payload = json.loads(res_json.stdout)
            self.assertEqual(payload["chapters_scanned"], 5)
            self.assertTrue(any("破折号" in w for w in payload["drift_warnings"]))
            self.assertTrue(any("摩挲刀柄" in w for w in payload["cross_chapter_warnings"]))


if __name__ == "__main__":
    unittest.main()
