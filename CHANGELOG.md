# Changelog

本文件记录 `keyako-novel` 写作引擎仓库的所有重要迭代历史，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范与语义化版本号（`0.x.y` 开发期：向下兼容的新增能力与修复递增修订号 `z`，涉及书稿格式/目录破坏性不兼容变更递增次版本 `y`）。

> 说明：本文件仅记录**外层引擎仓**（规则、Skill、脚本、模板与示例书）的演进；`workspace/` 下的具体书稿不在此记录。

## [Unreleased]

### Added
- **`scripts/lint_prose.py` 新增可配置的现代语域与隐性 AI 腔检测（`modern_register_check`）**：默认开启（古风/武侠可在 `.novel-kit.yaml` 设为 `false`），确定性拦截现代日常文中的半文言连词「便」（`literary-bian`，不误杀便当/便签/方便/即便）、伪精确量化后缀「了一分/几分」（`pseudo-quantifier`）、高频散文四字填充词（`prose-filler-idiom`，如“不紧不慢/若有似无”）及对话后考评式旁白标签（`commentary-tag`，如“接得很顺口”）。
- **`scripts/pack_context.py` 新增 `--mode beat` 策划打包与写前预检（Preflight）以及 `--mode polish` 双轨审稿模式**：
  - `--mode beat`（策划专用，支持在目标章 `beat.md` 尚未创建时运行）自动执行上章 `synced` 门禁检查、非存活角色警戒、草案元数据预检，并按「漏埋 → 逾期 → 本章到期 → 3 章内临近 → 其他活跃」排序调度伏笔；
  - `--mode polish` 保持防剧透物理隔离，自动默认包含本章水位线 `reader-known`、从脱敏 `beat.md` 抽取 `[10.5] 本章冻结目标验收清单`，并在存在 `chXXX/review.md` 时自动载入审稿确认快照供跨会话续审。
- **双轨审稿与审稿快照落盘（`templates/manuscript/chapters/_review-template.md`）**：升级 `skills/chapter-polish/SKILL.md` 与 `.gemini/agents/chapter-polisher.md`，审稿拆分为「轨道 A：Quote-grounded 章节目标与披露边界审计（`Pass / Partial / Unmet / Risk` + 行号原文引文）」与「轨道 B：程序化初筛与声线去味」，支持落盘 `chXXX/review.md`（`pending_confirmation -> applied | dismissed`）供作者勾选 `[x]` 或跨会话确认后再局部替换 `draft.md`。
- **分阶段技法绑定（Stage-bound Craft Skills）**：`.novel-kit.yaml` 的 `enabled_craft_skills` 新增 `all / beat / draft / polish` 分阶段字典写法（100% 向下兼容旧版扁平列表，`schema_version` 仍为 `1`），由 `pack_context.py --mode <stage>` 按阶段精准注入，避免无关技法稀释写稿注意力。
- **伏笔长期沉寂预警与 `candidate` 候选态**：`tracking/foreshadowing.md` 支持 `candidate`（候选线索）状态与可选字段 `last_touched_ch`，`.novel-kit.yaml` 新增 `foreshadowing.dormant_chapters`（默认 15 章）；`check_continuity.py` 与 `pack_context.py --mode beat` 自动识别长期沉寂伏笔并在写前 Preflight 中优先调度。
- **全书进度总览与成品导出工具链**：新增零依赖脚本 `scripts/book_stats.py`（输出逐章状态/字数偏差矩阵、伏笔健康度与角色统计，支持 `--json`）与 `scripts/export_book.py`（支持按章节范围与 `--only-synced` 合并导出干净的 Markdown 或纯文本 TXT）。
- **人物状态分章轨迹回溯与动态关系张力预检**：`tracking/character-state.md` 新增可选区块 `## 角色状态分章轨迹` 与 `## 动态关系演进`（完全向下兼容）；返工重写旧章时 `pack_context.py` 自动屏蔽未来实时快照并按历史水位回溯轨迹，写前 `--mode beat` 自动对敌对/决裂/冷战等紧张关系发出防跳变提醒。
- **`scripts/pack_context.py --mode sync` 章后同步打包模式**：一键执行同步前预检（定稿净字数、未确认 `review.md`、前章同步状态、8 章滚动摘要窗口溢出提示）并装配定稿正文、细纲与全部台账基线。
- **角色稳定身份与多别名映射（`aliases`）**：`templates/bible/characters/_template.md` 与 `scripts/_lib.py` 新增可选 `aliases: []` 字段（兼容 `schema_version: 1`）；联动升级 `pack_context.py`（未登场角色词条过滤、长篇 `reader-known` 折叠相关性召回、`character-state` 别名映射）、`lint_prose.py`（豁免 `cast` 与 `mentions` 的本名及全部别名防复读误报）与 `check_continuity.py`（拦截不同角色卡间的别名冲突）。
- **上下文工作集预算与体量透明化**：`scripts/pack_context.py` 新增 `--stats`（在 `stderr` 输出各区块字符占比与估算 Token 分布，不污染 `stdout`）与 `--budget-chars`（配合 `.novel-kit.yaml` 的 `context.max_total_chars`，超预算时自动在 `stderr` 指出体积前三的膨胀区块）。
- **全书跨章文风漂移与连续复读体检（`lint_prose.py --all`）**：`scripts/lint_prose.py` 新增 `--all`、`--window` 与 `--json` 参数，输出全书逐章命中与密度趋势表，自动检测破折号/省略号/修饰词密度近期显著漂移（`[DRIFT]`）以及跨近 N 章连续出现的微动作/高频短语复读（`[CROSS-WARN]`）。

### Changed
- **显式确立「作者事实 vs. 派生投影」铁律**：在 `AGENTS.md`、`README.md`、`skills/state-sync/SKILL.md` 与 `skills/revision-rollback/SKILL.md` 中明文约定：AI 归纳的摘要/状态快照属于派生投影，绝不可静默覆盖作者手写或确认过的事实，冲突项必须进入提案由作者裁决。
- **`scripts/lint_prose.py` 复用公共字数统计函数**：将 `strip_markdown_for_count` 下沉至 `scripts/_lib.py`，供 `lint_prose.py`、`book_stats.py`、`export_book.py` 与 `pack_context.py --mode sync` 统一复用。
- **`scripts/check_continuity.py` 与 `scripts/init_book.py` 联动升级**：`check_continuity.py` 支持校验分阶段 `enabled_craft_skills` 键名与文件存在性，并校验可选 `chXXX/review.md` 的状态枚举（若已 `synced` 但仍存在 `pending_confirmation` 的 `review.md` 会发出警告）；`init_book.py` 默认跳过 `_review-template.md` 防模板漂移。
- **`AGENTS.md`、`README.md`、`skills/chapter-beat`、`skills/chapter-draft` 与 `.gemini/agents/` 同步隔离契约**：在写稿与审稿规范及子代理定义中明确禁止调用 `pack_context.py --mode beat`，并同步三模式打包命令与双轨审稿流程说明。
- **`skills/chapter-polish/SKILL.md` 与 `skills/chapter-draft/SKILL.md` 补充隐性散文腔与旁白考评反面样例**：显式纳入半文言「便」、伪量化「了一分」、对话考评旁白与说明书式长定语专项核查，破除大模型同源审美盲区。
- **`skills/chapter-draft/SKILL.md` 与 `skills/chapter-polish/SKILL.md` 新增反“细纲心理直译”约束**：禁止把细纲中的“没察觉/不以为意”写成强行替角色辩白的心理总结，改用收束视角特写与转向下一动作的留白表达。

### Fixed
-

## [0.1.2] - 2026-12-09

### Added
- **Gemini CLI 独立防剧透子代理与总控兼容**：新增 `.gemini/agents/chapter-drafter.md` 与 `.gemini/agents/chapter-polisher.md`，以及 `GEMINI.md -> AGENTS.md` 软链接，支持在独立干净上下文窗口中执行写稿与润色，切断同会话历史剧透污染。
- **共享核心库与自动化测试套件**：新增零依赖公共库 `scripts/_lib.py` 与单元测试套件 `tests/test_engine.py`（11 项测试覆盖多行 YAML、多视角、防剧透剥离、水位线过滤、连续性错误分支与复读检测）；补全 `examples/demo-book/manuscript/chapters/ch002/draft.md`。
- **逆向改稿与大纲校准 Skill**：新增 `skills/revision-rollback/SKILL.md`，支持推翻重写已 `synced` 旧章及中期修订大纲时的台账影响审计与安全回滚。

### Changed
- **`templates/bible/characters/_template.md` 增加「称呼与内心指代」字段与防脸谱化提示**：在角色卡「声线与说话风格」下新增固定子项，明确角色口头称呼与本人 POV 视角内心指代规则；新增微动作克制提示与禁止提前放入后期爆点台词的约束。
- **防剧透反向注入与会话级隔离升级**：改造 `templates/manuscript/chapters/_beat-template.md`、`templates/constitution.md` 及 `book-init`/`chapter-beat`/`chapter-draft`/`chapter-polish` 规范，禁止在写稿可见区抄录 `author-truth.md` 原文，改用「角色行为边界」+ `<!-- author-only ... -->` 物理剥离块；`AGENTS.md` 新增会话级隔离与可选技法叠加铁律。
- **长章分批与百章级记忆架构升级**：`beat.md` 新增 `status: drafting`、`drafted_scenes` 及多视角列表 `pov: [a, b]` 支持；`pack_context.py` 新增 `--scene` / `--resume` / `--include-current-known`、长章前半段场景骨架提取、章节水位线过滤（防重写旧章时间穿越）、`reader-known.md` 长篇自动折叠裁剪、非 POV 角色防读心过滤以及 `.novel-kit.yaml` 的 `enabled_craft_skills` 自动注入；`rolling-summary.md` 与 `state-sync` 升级为三层滚动摘要（总梗概 + 分卷摘要 + 近 8 章自动淘汰）。
- **`scripts/lint_prose.py` 改为题材可配置并新增结构/复读质检**：读取 `.novel-kit.yaml` 的 `lint:` 配置区块，默认改为跨题材双字叠词阈值（`轻轻`/`微微`）避免误伤武侠/古风；新增全文破折号/省略号密度、连续段首句式同构、角色微动作高频复读、高频短语复读（豁免 `glossary.md` 词条与角色名）及目标字数偏差提示。
- **`scripts/check_continuity.py` 全面补齐门禁校验**：新增 `.novel-kit.yaml` 与 `schema_version` / `enabled_craft_skills` 校验、多视角 `pov` 列表兼容、`status` 与伏笔枚举校验、`mentions` 缺卡与 `_index.md` 遗漏检查、跨章未 `synced` 断层警告及 `unplanted` 漏埋伏笔检查。
- **`scripts/init_book.py` 防模板漂移与安全序列化**：默认不再将 `_template.md` / `_beat-template.md` 拷贝进书稿目录（提供 `--include-templates` 选项），并使用引号感知 YAML 序列化防止特殊字符书名损坏配置。

### Fixed
- 修复 `parse_frontmatter` 不支持标准多行 YAML 列表（导致静默降级为空列表）及行内 `#` 注释误截断带 `#` 引号字符串的 Bug。
- 修复 `pack_context.py` 中 `strip_hidden_sections` 漏掉 `###` 三级隐藏标题、误杀含“秘密”的公开标题、`filter_glossary` 子串误删词条、`filter_character_state` 因括号提及他人名或带缩进子行导致误匹配/漏保留、以及多行缩进 `author_truth` 泄漏的 Bug。
- 修复 `check_continuity.py` 将空规划目录误判为 `latest_ch_num` 导致伏笔提前误报逾期，以及 `pov` 列表被强转为字符串误报的 Bug。
- 修正 `AGENTS.md` 中对 `templates/.novel-kit.yaml` 的路径描述错位。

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
