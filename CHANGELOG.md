# Changelog

本文件记录 `keyako-novel` 写作引擎仓库的所有重要迭代历史，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范与语义化版本号。

> 说明：本文件仅记录**外层引擎仓**（规则、Skill、脚本、模板与示例书）的演进；`workspace/` 下的具体书稿不在此记录。

## [Unreleased]

### Added
- 

### Changed
- **`skills/state-sync` 增加静态设定与词条锚定项**：章后《状态变更提案》由 5 块扩展为 6 块，新增「E. 静态设定与词条锚定」，专门回捞正文中自然敲定的社团名、人数、时间细节及常驻配角词条写入 `bible/`，防止后续章节吃书。
- **外层视角规则校准（`skills/chapter-draft`、`skills/chapter-polish`、`scripts/lint_prose.py`）**：明确区分“日常推进中无意滑出限制视角”与“关键被追问时主动抽离为客观/偏对方视角以隐藏主角心理”，避免审稿误伤刻意留白；`lint_prose.py` 视角项降级为人工复核提示（`pov-camera-hint`）。
- **`scripts/lint_prose.py` 质检维度升级**：新增高频修饰词密度预警（每千字「轻」> 4.5 次或「微」> 3.5 次自动报警）、呼吸套话换皮正则、翻译腔“……程度”正则，以及第三人称限制视角提示扫描。
- **`skills/chapter-draft` & `skills/chapter-polish` 沉淀写后硬核查**：新增「第三人称限制视角自检」「物理常识与单场道具一致性检查」与「高频修饰词减频」三项必查规则。
- **`scripts/pack_context.py` 防剧透过滤与长章续写增强**：新增按 `beat.md` 的 `cast` 过滤 `tracking/character-state.md` 角色动态快照、按角色卡 `first_appearance` 过滤 `bible/glossary.md` 未登场角色；默认衔接截取放宽至 2000 字，并支持自动带入本章已写段落末尾以配合长章分段续写。
- **`skills/chapter-draft` & `skills/chapter-polish` 增加反设定报幕、反行程播报硬衔接与长章分段协作规则**：明确禁止借配角台词向当事人复述双方已知设定（As You Know, Bob），禁止场景结尾借角色内心做待办清单式行程预告；当单章目标字数 ≥ 5000 字（如日轻 8000–10000 字长章）时，改为按场景分 3–4 批协作追加写作。
- **`skills/chapter-beat` & 细纲模板升级**：新增“单章优先围绕 1 条贯穿事件/连续动线展开（硬切 ≤ 1 次）”与“为日常闲笔预留呼吸感”原则，细纲模板增加场景建议篇幅与衔接方式占位。

### Fixed
- 

## [0.1.0] - 2026-11-30

### Added
- **双 Git 隔离架构**：配置 `.gitignore` 屏蔽 `workspace/*`（保留 `workspace/.gitkeep`），实现引擎迭代与真实书稿的物理及 Git 历史隔离。
- **总控与跨工具兼容**：新增 `AGENTS.md` 与 `CLAUDE.md -> AGENTS.md` 软链接，明确防剧透红线、人工审批门禁与 Skill 路由表。
- **6 个核心流程 Skill（`skills/`）**：`book-init`（开书共创定纲）、`idea-triage`（灵感整理晋升）、`chapter-beat`（章纲场景节拍）、`chapter-draft`（防剧透正文写作）、`chapter-polish`（审稿去 AI 味）、`state-sync`（章后状态提案与审批回写）。
- **人机双友好模板（`templates/`）**：包含 `.novel-kit.yaml`（`schema_version: 1`）、`constitution.md`（含 AI 腔黑名单）、灵感收集箱、双时间线（`author-truth.md` / `reader-known.md`）、伏笔台账及带「声线与说话风格」「行动与情绪外化」「隐藏设定隔离」的角色卡模板。
- **零依赖 Python 确定性工具（`scripts/`）**：`init_book.py`、`pack_context.py`（自动剥离作者真相与隐藏设定）、`check_continuity.py`（连续性门禁）与 `lint_prose.py`（高频 AI 腔扫描）。
- **文档与回归样例**：新增完整工作流说明 `README.md` 及 2 章演示样例书 `examples/demo-book/`（《雾港旧书店》）。
