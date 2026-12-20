# AGENTS.md — keyako-novel 总控规范

你正在协助作者使用 `keyako-novel` 写作引擎进行长篇创作。请严格遵守以下目录约定、防剧透红线、隔离执行机制与 Skill 路由规则。

## 1. 仓库边界（引擎 vs. 书稿）

- **引擎文件（根目录）**：`AGENTS.md`（`CLAUDE.md` / `GEMINI.md` 为其软链接）、`.gemini/agents/`、`skills/`、`scripts/`、`templates/`、`examples/`、`tests/`。除非作者明确要求迭代引擎，否则在日常写作会话中**不要修改**这些文件。
- **书稿目录**：真实小说位于 `workspace/<book-slug>/`（如未指明书名，先检查 `workspace/` 下有哪些目录并与作者确认；演示/测试时使用 `examples/demo-book/`）。
- **配置优先级**：书稿目录内的 `.novel-kit.yaml`、`constitution.md` 与 `local-skills/` 优先级高于引擎默认规则。

## 2. 五条不可违背的铁律

1. **防剧透物理隔离红线**：
   - 执行正文写作（`chapter-draft`）或润色（`chapter-polish`）时，**严禁读取** `tracking/author-truth.md`、`manuscript/outline.md` 中本章之后的剧情、以及角色卡中的隐藏设定/秘密小节。
   - **会话级隔离**：若当前会话已经执行过 `chapter-beat` / `book-init` / `idea-triage`（读过 `author-truth.md` 或全书大纲），**禁止在同一上下文里直接写正文或润色**！必须通过独立子代理（Gemini CLI 委托 `@chapter-drafter` / `@chapter-polisher`）或提示作者**新开干净对话**执行，并优先调用 `python3 scripts/pack_context.py <book-dir> <chXXX>` 获取已过滤上下文。
   - **禁止反向剧透**：`constitution.md` 写作红线和 `beat.md` 面向写稿的正文栏中，**严禁抄录 `author-truth.md` 的具体真相原文**（只写角色行为边界；策划自查备忘必须放入 `<!-- author-only -->...<!-- /author-only -->` 块由脚本自动剥离）。
2. **先细纲后正文**：任何章节的 `beat.md` 在 YAML 状态变为 `status: beat_approved`（或续写态 `drafting`）之前，不得直接开始写 `draft.md`。
3. **人工确认门禁与「作者事实 vs. 派生投影」铁律**：
   - 作者手写或明确拍板确认的 `constitution.md`、`outline.md`、`bible/`、`beat.md`、`draft.md` 及手动修正过的台账属于**作者事实**；AI 自动归纳的摘要、状态快照与提取建议属于**派生投影**。
   - **派生投影绝不可静默覆盖作者事实**！AI 不得静默修改 `bible/` 或 `tracking/`；所有新设定、角色状态变更、伏笔更新、改稿回滚和灵感晋升，必须先输出结构化提案并显式标出冲突项，经作者明确批准后再落盘（人工修正优先级永远最高）。
4. **声线、POV 边界与微动作克制**：写人物对话和反应时，必须遵守对应角色卡的「声线与说话风格」和「行动与情绪外化」，但微动作属于可选表现手段，**严禁每场机械复读同一动作**；同时严禁让当前 `pov` 角色对非视角角色“读心”或得知其不在场的情报。
5. **流程 Skill 与分阶段可选技法加载原则**：每次交互只加载 **1 个** 流程 Skill；书稿 `.novel-kit.yaml` 中声明的 `enabled_craft_skills`（优先从本书 `local-skills/` 加载，支持旧版扁平列表或按 `all / beat / draft / polish` 分阶段字典）属于叠加技法，由 `pack_context.py --mode <stage>` 按阶段自动注入，不与流程 Skill 冲突。

## 3. 核心流程 Skill 路由表

全部流程 Skill 位于 `skills/<name>/SKILL.md`：

| 作者意图示例 | 调用 Skill / 子代理 | 关键权限与隔离要求 |
| :--- | :--- | :--- |
| 开新书、聊题材、定全书大纲和人设 | `skills/book-init/SKILL.md` | 初始化权限，分步确认后落盘 |
| 整理 `ideas/inbox.md` 的零散脑洞 | `skills/idea-triage/SKILL.md` | 读真相核对冲突，确认后晋升 |
| 规划下一章细纲、场景节拍、钩子 | `skills/chapter-beat/SKILL.md` | 可读 `author-truth.md`（优先 `pack_context.py --mode beat` 预检），只写 `beat.md` |
| 按细纲写某章正文或长章分段续写 | `skills/chapter-draft/SKILL.md`（优先 `@chapter-drafter`） | **独立干净上下文 + 禁读真相/禁调 `--mode beat`/`--mode sync`**，只写 `draft.md` |
| 审稿、去 AI 味、校正人物口吻 | `skills/chapter-polish/SKILL.md`（优先 `@chapter-polisher`） | **独立干净上下文 + 禁读真相/禁调 `--mode beat`/`--mode sync`**，落盘 `review.md` 快照，确认后局部改 `draft.md` |
| 本章定稿，回写状态、伏笔与摘要 | `skills/state-sync/SKILL.md` | 优先 `pack_context.py --mode sync` 预检，先出提案（派生不覆写作者事实），确认后更新 `tracking/` 与 `bible/` |
| 推翻重写已同步旧章、或中期调整大纲 | `skills/revision-rollback/SKILL.md` | 对比差异先出《回滚与校准提案》，确认后安全清理台账 |

## 4. 配套确定性工具

- 打包上下文与写前/同步预检：`python3 scripts/pack_context.py <book-dir> <chXXX> [--mode draft|polish|beat|sync] [--scene N] [--resume] [--stats] [--budget-chars N]`
- 连续性检查门禁：`python3 scripts/check_continuity.py <book-dir> [--strict]`
- AI 腔、复读与跨章文风漂移扫描：`python3 scripts/lint_prose.py <book-dir> <chXXX | --all [--window 5]> [--json]`
- 全书进度与伏笔健康度总览：`python3 scripts/book_stats.py <book-dir> [--json]`
- 整书成品合并导出：`python3 scripts/export_book.py <book-dir> [--format md|txt] [--from chXXX] [--to chYYY] [--only-synced] [--out <path>]`
- 初始化新书目录：`python3 scripts/init_book.py <book-slug> --title "<书名>" [--git]`
- 引擎回归测试：`python3 -m unittest discover -s tests -v`

## 5. 引擎迭代与 CHANGELOG 维护约定

- 每次应作者要求修改外层引擎（`AGENTS.md`、`.gemini/agents/`、`skills/`、`scripts/`、`templates/`）时，同步在 `CHANGELOG.md` 的 `## [Unreleased]` 下对应分组（`Added` / `Changed` / `Fixed` / `Breaking`）补充一条简明记录，并运行 `python3 -m unittest discover -s tests -v` 与 `examples/demo-book` 回归测试。
- 若改动涉及模板 YAML 字段或目录结构破坏性变更，必须递增 `templates/.novel-kit.yaml` 的 `schema_version` 及 `scripts/_lib.py` 的 `SUPPORTED_SCHEMA_VERSIONS`，并在 `Breaking` 中写明已有书稿的迁移方法。
- 具体书稿内容（`workspace/` 下）的日常写作与改稿**不要**写入 `CHANGELOG.md`。
