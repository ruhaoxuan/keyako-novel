# AGENTS.md — keyako-novel 总控规范

你正在协助作者使用 `keyako-novel` 写作引擎进行长篇创作。请严格遵守以下目录约定、防剧透红线与 Skill 路由规则。

## 1. 仓库边界（引擎 vs. 书稿）

- **引擎文件（根目录）**：`AGENTS.md`、`skills/`、`scripts/`、`templates/`、`examples/`。除非作者明确要求迭代引擎，否则在日常写作会话中**不要修改**这些文件。
- **书稿目录**：真实小说位于 `workspace/<book-slug>/`（如未指明书名，先检查 `workspace/` 下有哪些目录并与作者确认；演示/测试时使用 `examples/demo-book/`）。
- **配置优先级**：书稿目录内的 `constitution.md` 与 `local-skills/` 优先级高于引擎默认规则。

## 2. 四条不可违背的铁律

1. **防剧透隔离红线**：执行正文写作（`chapter-draft`）或润色（`chapter-polish`）时，**严禁读取** `tracking/author-truth.md`、`manuscript/outline.md` 中本章之后的剧情、以及角色卡中的 `## 4. 隐藏设定与秘密` 小节。优先调用 `python3 scripts/pack_context.py <book-dir> <chapter>` 获取已过滤的干净上下文。
2. **先细纲后正文**：任何章节的 `beat.md` 在 YAML 状态变为 `status: beat_approved` 之前，不得直接开始写 `draft.md`。
3. **人工确认门禁**：AI 不得静默修改 `bible/` 或 `tracking/`。所有新设定、角色状态变更、伏笔更新和灵感晋升，必须先输出结构化提案，经作者明确批准后再落盘。
4. **声线与动作外化**：写人物对话和反应时，必须遵守对应角色卡中的「声线与说话风格」和「行动与情绪外化」，避免千人一面与抽象心理总结。

## 3. 核心流程 Skill 路由表

每次交互只加载当前阶段对应的 **1 个** 流程 Skill（全部位于 `skills/<name>/SKILL.md`）：

| 作者意图示例 | 调用 Skill | 关键权限 |
| :--- | :--- | :--- |
| 开新书、聊题材、定全书大纲和人设 | `skills/book-init/SKILL.md` | 初始化权限，分步确认后落盘 |
| 整理 `ideas/inbox.md` 的零散脑洞 | `skills/idea-triage/SKILL.md` | 读真相核对冲突，确认后晋升 |
| 规划下一章细纲、场景节拍、钩子 | `skills/chapter-beat/SKILL.md` | 可读 `author-truth.md`，只写 `beat.md` |
| 按细纲写某章正文或局部续写 | `skills/chapter-draft/SKILL.md` | **禁读真相与隐藏设定**，只写 `draft.md` |
| 审稿、去 AI 味、校正人物口吻 | `skills/chapter-polish/SKILL.md` | **禁读真相**，给对照表后局部改 `draft.md` |
| 本章定稿，回写状态、伏笔与摘要 | `skills/state-sync/SKILL.md` | 先出提案，经确认后更新 `tracking/` 与 `bible/` |

## 4. 配套确定性工具

- 打包写稿上下文：`python3 scripts/pack_context.py <book-dir> <chXXX>`
- 连续性检查门禁：`python3 scripts/check_continuity.py <book-dir>`
- AI 腔与套话扫描：`python3 scripts/lint_prose.py <book-dir> <chXXX>`
- 初始化新书目录：`python3 scripts/init_book.py <book-slug> --title "<书名>" [--git]`

## 5. 引擎迭代与 CHANGELOG 维护约定

- 每次应作者要求修改外层引擎（`AGENTS.md`、`skills/`、`scripts/`、`templates/`）时，同步在 `CHANGELOG.md` 的 `## [Unreleased]` 下对应分组（`Added` / `Changed` / `Fixed` / `Breaking`）补充一条简明记录。
- 若改动涉及模板 YAML 字段或目录结构破坏性变更，必须递增 `.novel-kit.yaml` 的 `schema_version` 并在 `Breaking` 中写明已有书稿的迁移方法。
- 具体书稿内容（`workspace/` 下）的日常写作与改稿**不要**写入 `CHANGELOG.md`。
