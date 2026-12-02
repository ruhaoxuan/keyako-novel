# Changelog

本文件记录 `keyako-novel` 写作引擎仓库的所有重要迭代历史，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范与语义化版本号。

> 说明：本文件仅记录**外层引擎仓**（规则、Skill、脚本、模板与示例书）的演进；`workspace/` 下的具体书稿不在此记录。

## [Unreleased]

### Added
- 

### Changed
- **`scripts/pack_context.py` 防剧透过滤增强**：新增按 `beat.md` 的 `cast` 过滤 `tracking/character-state.md` 角色动态快照，以及按角色卡 `first_appearance` 自动过滤 `bible/glossary.md` 中尚未登场角色的词条行。
- **`skills/chapter-draft` & `skills/chapter-polish` 增加反设定报幕规则**：明确禁止借配角台词向当事人复述双方已知设定或当面念人物评语（As You Know, Bob），并在审稿复核清单中纳入该项检查。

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
