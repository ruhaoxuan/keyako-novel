# Changelog

本文件记录 `keyako-novel` 写作引擎仓库的所有重要迭代历史，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范与语义化版本号（`0.x.y` 开发期：向下兼容的新增能力与修复递增修订号 `z`，涉及书稿格式/目录破坏性不兼容变更递增次版本 `y`）。

> 说明：本文件仅记录**外层引擎仓**（规则、Skill、脚本、模板与示例书）的演进；`workspace/` 下的具体书稿不在此记录。

## [Unreleased]

### Added
- 

### Changed
- **`templates/bible/characters/_template.md` 增加「称呼与内心指代」字段**：在角色卡「声线与说话风格」下新增固定子项，明确角色口头称呼与本人 POV 视角内心指代规则，防止交叉视角写作时直呼熟人全名产生疏离感。

### Fixed
- 

## [0.1.1] - 2026-12-05

### Changed
- **`scripts/pack_context.py` 防剧透与长章续写增强**：新增按 `beat.md` 的 `cast` 过滤 `tracking/character-state.md` 角色动态快照、按角色卡 `first_appearance` 过滤 `bible/glossary.md` 未登场角色；默认衔接截取放宽至 2000 字，并自动带入本章已写段落末尾以支持长章分段续写。
- **`scripts/lint_prose.py` 质检维度升级**：新增高频修饰词密度预警（每千字「轻」> 4.5 次或「微」> 3.5 次自动报警）、呼吸套话换皮正则、翻译腔“……程度”正则，以及人工复核级第三人称限制视角提示（`pov-camera-hint`）。
- **`skills/chapter-beat` & 细纲模板升级**：确立“单章优先围绕 1 条贯穿事件/连续动线展开（硬切 ≤ 1 次）”与“为日常闲笔留足呼吸感”原则；细纲模板新增场景建议篇幅与衔接方式占位。
- **`skills/chapter-draft` & `skills/chapter-polish` 实战规则沉淀**：新增反设定报幕（As You Know, Bob）、反行程播报式硬衔接、长章（≥ 5000 字）按场景分 3–4 批协作机制、物理常识与单场道具一致性核查；校准第三人称限制视角规则，明确区分“日常无意滑出”与“关键被追问时主动抽离为客观/偏对方视角留白”。
- **`skills/state-sync` 增加静态设定与词条锚定项**：章后《状态变更提案》由 5 块扩展为 6 块，新增「E. 静态设定与词条锚定」，回捞正文中敲定的社团名、人数、时间细节及常驻配角词条写入 `bible/`，防止后续章节吃书。
- **`README.md` 文档同步**：全面更新工作流步骤、6 个 Skill 速查表与脚本说明，与 `v0.1.1` 引擎能力保持一致。

## [0.1.0] - 2026-11-30

### Added
- **双 Git 隔离架构**：配置 `.gitignore` 屏蔽 `workspace/*`（保留 `workspace/.gitkeep`），实现引擎迭代与真实书稿的物理及 Git 历史隔离。
- **总控与跨工具兼容**：新增 `AGENTS.md` 与 `CLAUDE.md -> AGENTS.md` 软链接，明确防剧透红线、人工审批门禁与 Skill 路由表。
- **6 个核心流程 Skill（`skills/`）**：`book-init`（开书共创定纲）、`idea-triage`（灵感整理晋升）、`chapter-beat`（章纲场景节拍）、`chapter-draft`（防剧透正文写作）、`chapter-polish`（审稿去 AI 味）、`state-sync`（章后状态提案与审批回写）。
- **人机双友好模板（`templates/`）**：包含 `.novel-kit.yaml`（`schema_version: 1`）、`constitution.md`（含 AI 腔黑名单）、灵感收集箱、双时间线（`author-truth.md` / `reader-known.md`）、伏笔台账及带「声线与说话风格」「行动与情绪外化」「隐藏设定隔离」的角色卡模板。
- **零依赖 Python 确定性工具（`scripts/`）**：`init_book.py`、`pack_context.py`（自动剥离作者真相与隐藏设定）、`check_continuity.py`（连续性门禁）与 `lint_prose.py`（高频 AI 腔扫描）。
- **文档与回归样例**：新增完整工作流说明 `README.md` 及 2 章演示样例书 `examples/demo-book/`（《雾港旧书店》）。
