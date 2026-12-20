# keyako-novel

一个对 **人类阅读** 与 **AI 协作** 双友好的个人长篇写作引擎仓库。采用 **纯 Markdown + 轻量 YAML Frontmatter + 零依赖 Python 校验脚本**，支持管理世界观、带声线与行动风格的角色卡、伏笔生命周期、碎片灵感池，并通过双时间线防剧透机制逐章推进创作。

---

## 一、整体工作流是如何运作的

传统用 AI 写长篇有三个痛点：**聊久了忘设定、看完大纲提前剧透、写完一章台账没人维护**。`keyako-novel` 用一套工程化的 6 步主闭环 + 可选逆向回滚分支解决这些问题：

```mermaid
flowchart TD
    I["日常碎片灵感 (ideas/inbox.md)"] -->|"idea-triage 整理晋升"| B["静态设定与动态台账 (bible/ + tracking/)"]
    S["0. 开书共创 (book-init)"] -->|"定宪法 / 大纲 / 初始角色卡"| B
    B -->|"1. 细纲策划 (chapter-beat)"| Beat["beat.md 场景节拍 (人工拍板 beat_approved)"]
    Beat -->|"pack_context.py 自动剥离剧透"| Draft["2. 正文写作 (chapter-draft / @chapter-drafter)"]
    Draft -->|"lint_prose.py 扫描 AI 腔与复读"| Polish["3. 审稿去味 (chapter-polish / @chapter-polisher)"]
    Polish -->|"4. 章后回写 (state-sync)"| Gate["人工审批《状态变更提案》"]
    Gate -->|"check_continuity.py 连续性门禁"| B
    B -.->|"改旧章 / 调大纲 (revision-rollback)"| Beat
```

整套流程的核心运行逻辑可以概括为 4 句话：
1. **不靠长对话记忆**：每次写稿都是无状态的，由脚本按确定性规则把本章需要的设定、出场角色卡和前文末尾精准拼装给 AI。
2. **信息视角严格隔离**：`tracking/author-truth.md`（作者真相）和 `tracking/reader-known.md`（读者已知）分开存放，写正文和润色时强制禁止 AI 读取前者，彻底杜绝角色“未卜先知”和提前剧透。
3. **所有关键节点由人拍板（作者事实 > 派生投影）**：细纲不批准不写正文、审稿落盘 `review.md` 快照由人勾选、章后状态变更必须先出提案经你确认再写入台账；AI 归纳的摘要/快照等派生投影绝不静默覆盖作者手改过的事实。
4. **硬逻辑交给脚本，创造力交给 AI**：死人复活、伏笔倒置或逾期、AI 腔套话由本地 Python 脚本确定性拦截，不靠提示词祈祷模型自律。

---

## 二、仓库结构与“双 Git 隔离”机制

为了让你能够**边写小说、边迭代完善本仓库的 Skill 和脚本**，同时保证私人书稿绝对不会混入引擎仓库的历史，`keyako-novel` 采用**嵌套双 Git + `.gitignore` 隔离**：

```text
keyako-novel/                      # 【外层仓】引擎本身（可自由迭代、公开或同步）
├── .git/                          # 外层 Git 历史：只记录 Skill、模板、脚本的更新
├── .gitignore                     # 已忽略 workspace/*，外层 Git 完全看不见你的真实书稿
├── AGENTS.md                      # AI 总控规范（CLAUDE.md / GEMINI.md 为其软链接）
├── .gemini/agents/                # Gemini CLI 独立防剧透子代理（chapter-drafter / chapter-polisher）
├── skills/                        # 7 个核心流程 SKILL.md（含 revision-rollback）
├── scripts/                       # 零依赖 Python 确定性工具脚本（含共享解析库 _lib.py）
├── templates/                     # 开新书的空白模板
├── examples/demo-book/            # 2 章完整演示样例书（专门用来测试引擎迭代，不碰真稿）
├── tests/                         # 零依赖引擎自动化单元测试（unittest）
└── workspace/                     # 真实写作区（外层 Git 忽略）
    └── my-book/                   # 【内层仓】你的真实小说（可单独 git init 推到私有远端）
        ├── .git/                  # 内层独立 Git 历史：记章节改稿、剧情分支与设定回溯
        ├── .novel-kit.yaml        # 本书配置与 schema_version
        ├── constitution.md        # 本书专属文风、视角铁律与 AI 腔黑名单（覆盖引擎默认）
        ├── local-skills/          # 仅本书用到的专属 Skill
        ├── ideas/                 # 灵感收集箱（inbox.md + incubating/）
        ├── bible/                 # 静态设定（world.md / glossary.md / characters/）
        ├── tracking/              # 动态追踪（author-truth / reader-known / foreshadowing）
        └── manuscript/            # 全书大纲（outline.md）与逐章目录（chapters/chXXX/）
```

> **日常使用体验**：用 VS Code / Cursor 打开 `keyako-novel/` 时，左侧源代码管理面板会自动识别出两个独立仓库。改了 Skill 就在外层仓提交，写了新章就在内层书稿仓提交，互不干扰。

---

## 三、完整使用工作流（手把手步骤）

### 阶段 0：初始化一本新书

在仓库根目录运行初始化脚本（加上 `--git` 会自动为新书开启内层独立 Git）：

```bash
python3 scripts/init_book.py my-first-book --title "你的书名" --genre "都市悬疑" --git
```

这会把 `templates/` 的书稿骨架复制到 `workspace/my-first-book/` 并安全填好基础配置（默认跳过 `_template.md` / `_beat-template.md` 以避免与外层引擎模板版本漂移；如希望书稿脱离外层仓独立携带模板，可附加 `--include-templates`）。

### 阶段 1：开书共创与定纲（`book-init`）

打开你常用的 AI 编程/写作工具（Claude Code、Cursor、Gemini CLI 等），因为根目录有 `AGENTS.md`（及软链 `CLAUDE.md`、`GEMINI.md`），AI 会自动按路由调用 `skills/book-init/SKILL.md`。

* **怎么触发（直接对 AI 说）**：
  > “我要给 `workspace/my-first-book` 开书，请按 `book-init` 流程和我一起探讨。我大概想写一个【你的题材与初步想法】，先别直接出完整大纲，我们一步步定。”
* **运作过程**：
  1. AI 通过 3–5 个问题帮你收敛**核心卖点、主角欲望与缺陷、世界观规则代价、叙事视角**；
  2. 锁定文风与红线，写入 `constitution.md`；
  3. 共创分卷大纲写入 `manuscript/outline.md`，并把幕后真相剥离进 `tracking/author-truth.md`，把预埋伏笔登记进 `tracking/foreshadowing.md`；
  4. 为主角与核心配角生成带**声线与说话风格（含典型台词示例）**及**行动与情绪外化**的角色卡。

### 阶段 2：随时记灵感，定期整理晋升（`idea-triage`）

平时冒出任何金句、桥段或反转，直接打开 `workspace/<书名>/ideas/inbox.md` 记一行 `- [raw] 你的想法`，零门槛且不会污染正式设定。

积累了一批碎片后，让 AI 集中整理：
* **怎么触发**：
  > “请用 `idea-triage` 整理 `workspace/my-first-book/ideas/inbox.md` 里的 `[raw]` 碎片。”
* **运作过程**：AI 分类归纳、检查是否与现有设定或真相冲突，给出“晋升为伏笔/设定、移入 `incubating/` 孵化、或归档”的建议；你拍板后 AI 再写入目标文件，并在原条目留下 `[promoted -> F00X]` 追溯标记。

### 阶段 3：逐章推进的标准四步闭环

每一章（例如 `ch002`）都按下面 4 步循环推进：

#### 第 1 步：章纲与场景节拍策划（`chapter-beat`）
* **怎么触发**：
  > “请用 `chapter-beat` 帮我策划 `workspace/my-first-book` 的 `ch002` 细纲。”
* **运作过程**：AI 先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode beat`，一次性完成**写前一致性预检（Preflight）**（上章是否已 `synced`、非存活角色警戒、按「漏埋 → 逾期 → 本章到期 → 临近」排序的伏笔调度）并加载策划阶段技法（`enabled_craft_skills.beat`）、大纲、真相、角色快照与上章末尾；随后围绕 **1 条贯穿事件或连续动线**（控制无因果硬切 ≤ 1 次）设计 3–5 个场景节拍，标明各场建议篇幅、场景衔接方式、信息披露边界与章末钩子，为日常闲笔留出呼吸感。你调整并拍板后，AI 写入 `manuscript/chapters/ch002/beat.md`，并在 YAML 头部标记 `status: beat_approved`。

#### 第 2 步：防剧透上下文打包与正文写作（`chapter-draft` / `@chapter-drafter`）
* **会话级防剧透隔离（强烈建议）**：如果当前会话刚做完 `chapter-beat`（读过 `author-truth.md`），**请勿在同一上下文里直接写正文**：
  * **Gemini CLI 用户**：在 `~/.gemini/settings.json` 中开启 `{"experimental": {"enableAgents": true}}` 后，直接用 `@chapter-drafter` 触发仓库内置的独立子代理（位于 `.gemini/agents/chapter-drafter.md`），它在全新干净上下文窗口中运行，彻底切断主会话剧透记忆。
  * **Gemini 网页/桌面端或无 Subagent 环境**：先在终端运行 `pack_context.py`，再**新开一个空白对话**粘贴上下文写稿。
* **怎么触发**：
  > “`@chapter-drafter` 请基于 `workspace/my-first-book` 的 `ch002` 细纲，先运行 `pack_context.py` 打包上下文，再按 `chapter-draft` 写 `ch002` 正文（长章按场景分段，这次先写场景 1）。”
* **运作过程**：
  1. `scripts/pack_context.py` 会读取 `.novel-kit.yaml`（自动注入 `enabled_craft_skills`），按 `beat.md` 的 `cast`、`pov` 与 `foreshadowing_touch` 精确拼装上下文，**物理剥离** `author-truth.md`、后续大纲、`<!-- author-only ... -->` 策划备忘、旧版 `严禁说破` 剧透原文、多行 `author_truth`、任意层级隐藏小节，并按章节水位线过滤 `reader-known.md` 与 `rolling-summary.md`（防止返工旧章时间穿越）、对非 POV 角色隐藏 `内心隐秘状态`（防止限制视角读心）。
  2. 长章分段续写（`--scene N --resume`）时，除末尾 2000 字外还会自动提取前半段已写内容的场景骨架，消除 2000 字窗口外的章内记忆黑洞，并在 `beat.md` 中用 `status: drafting` 与 `drafted_scenes` 追踪进度。
  3. AI 基于干净上下文，遵守反设定报幕、反行程播报硬衔接、微动作克制（防脸谱化刷屏）与限制视角边界落笔，输出到 `manuscript/chapters/ch002/draft.md`。

#### 第 3 步：双轨审稿、快照确认与声线去味（`chapter-polish` / `@chapter-polisher`）
* **怎么触发**：
  > “`@chapter-polisher` 请用 `chapter-polish` 审一下 `workspace/my-first-book` 的 `ch002` 初稿，先跑 `lint_prose.py` 和 `pack_context.py --mode polish`，落盘 `review.md` 给我挑选。”
* **运作过程**：独立子代理先运行 `scripts/lint_prose.py`（自动读取 `.novel-kit.yaml` 的题材专属 `lint` 阈值）和 `scripts/pack_context.py <book-dir> <chXXX> --mode polish`（自动加载 `polish` 阶段技法与从 `beat.md` 抽取的**冻结目标验收清单**），完成双轨审稿并落盘 `manuscript/chapters/ch002/review.md`（`status: pending_confirmation`）：
  * **轨道 A（Quote-grounded 目标审计）**：逐项核查细纲目标、场景节拍、伏笔触碰与信息披露边界，给出 `Pass / Partial / Unmet / Risk` 判定与 `draft.md` 原文行号引文（Quote）；
  * **轨道 B（程序化初筛与声线去味）**：结合 `lint_prose.py` 报告复核 9 类问题与反“细纲心理直译”，输出带编号复选框的**改前 / 改后对照表**。
  * 你既可以直接回复要采纳的编号，也可以在 `review.md` 里勾选 `[x]` 供跨会话续审；确认后 AI 只做局部精准替换、重跑 `lint_prose.py` 复验，并将 `review.md` 标为 `status: applied`，绝不篡改剧情事实。

#### 第 4 步：章后状态提取与人工审批回写（`state-sync`）
* **怎么触发**：
  > “`ch002` 定稿了，请用 `state-sync` 跑 `pack_context.py --mode sync` 提取本章状态变更提案。”
* **运作过程**：
  1. AI 先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode sync` 完成同步前预检（核查定稿字数、未确认 `review.md`、8 章滚动摘要窗口溢出），再对比定稿与旧台账输出一份**只读的 6 块《第 2 章状态变更提案》**：A. 带章节前缀的读者已知新增、B. 伏笔变动（含 `unplanted -> active` 落地、`last_touched_ch` 更新防沉寂误报、以及 `candidate` 候选线索）、C. 带防读心分层的角色动态快照、可选分章状态轨迹（供旧章返工自动历史回溯）与动态关系演进、D. **三层滚动摘要**（总梗概 + 分卷摘要 + 近 8 章滑动窗口自动淘汰归档）、E. 静态设定与词条锚定、F. 连贯性风险与作者事实冲突预警。
  2. 你核对或删改其中几条并回复确认后，AI 才把变更写入 `tracking/` 和 `bible/`（绝不静默覆盖作者已手改事实），并将 `beat.md` 标为 `status: synced`。
  3. 最后运行 `scripts/check_continuity.py` 过一遍确定性连续性门禁，确认无误后进入下一章。

#### 可选分支：推翻重写旧章或中期调整大纲（`revision-rollback`）
* **怎么触发**：
  > “我要推翻修改 `workspace/my-first-book` 的 `ch004`，请用 `revision-rollback` 评估受影响的台账并给我《回滚与校准提案》。”
* **运作过程**：AI 审计所有 `>= ch004` 的 `reader-known`、伏笔状态、角色快照与下游冲突章节，经你确认后安全回滚台账并运行 `check_continuity.py` 校验。

---

## 四、7 个核心 Skill 权限与防剧透边界速查

| Skill 名称 | 能否读 `author-truth.md` | 能否改 `bible/` 与 `tracking/` | 核心人工拍板点 |
| :--- | :--- | :--- | :--- |
| `book-init` | 允许（初始拆分） | 分步确认后写入 | 故事核、创作宪法、卷纲与初始人设 |
| `idea-triage` | 允许（核对冲突） | 确认后才写入 | 决定碎片晋升去向或归档 |
| `chapter-beat` | **允许**（转为行为边界） | 禁止（只写 `beat.md`） | 拍板连续动线、多视角节拍与 `status: beat_approved` |
| `chapter-draft` | **严格禁止（独立子代理）** | 禁止（只写 `draft.md`） | 长章分段把关节奏、口吻与衔接 |
| `chapter-polish` | **严格禁止（独立子代理）** | 禁止（只写 `review.md` 并局部改 `draft.md`） | 审核 `review.md` 双轨报告，勾选采纳项 |
| `state-sync` | 允许（核对揭示状态） | **审批后才写入** | 审核 6 块《状态变更提案》，防静默篡改与吃书 |
| `revision-rollback` | 允许（审计影响面） | **审批后才回滚** | 审核《回滚与校准提案》，安全返工旧章或调纲 |

---

## 五、配套脚本速查（Python 3 标准库，零依赖）

```bash
# 1. 初始化一本新书（加 --git 自动开启内层独立 Git 仓库，默认不复制冗余模板文件）
python3 scripts/init_book.py <book-slug> --title "<书名>" --genre "<题材>" --git

# 2. 按模式组装上下文（支持 --stats 观测工作集各区块字符/Token 占比与 --budget-chars 预算预警）
python3 scripts/pack_context.py <book-dir> <chXXX> [--mode draft|polish|beat|sync] [--scene N] [--resume] [--stats]

# 3. 运行全书确定性连续性门禁（检查配置版本、死人复活、别名冲突、缺卡/索引、多视角、跨章断层、漏埋/逾期/长期沉寂伏笔与 review.md 状态）
python3 scripts/check_continuity.py <book-dir> [--strict]

# 4. 扫描单章或全书（--all）的高频 AI 腔、修饰词/标点密度、跨章文风漂移及连续多章复读（支持 --json）
python3 scripts/lint_prose.py <book-dir> <chXXX | --all [--window 5]> [--json]

# 5. 查看全书进度、字数偏差、审稿与伏笔健康度总览仪表盘（支持 --json 机读输出）
python3 scripts/book_stats.py <book-dir> [--json]

# 6. 按范围或全书合并导出为可阅读/可发书的 Markdown 或纯文本 TXT
python3 scripts/export_book.py <book-dir> [--format md|txt] [--from ch001] [--to ch010] [--only-synced] [--out book.txt]

# 7. 运行引擎零依赖自动化单元测试套件
python3 -m unittest discover -s tests -v
```

---

## 六、书稿级进阶配置速查（`.novel-kit.yaml`）

每本书根目录的 `.novel-kit.yaml` 会被 `pack_context.py`、`check_continuity.py` 和 `lint_prose.py` 自动读取，你可以按题材特点随时覆盖默认行为，无需修改外层引擎脚本：

```yaml
schema_version: 1
word_target_per_chapter: 8500

# 可选叠加技法（优先加载本书 local-skills/<name>/SKILL.md 或 <name>.md，其次引擎 skills/）
# 兼容旧版扁平列表 enabled_craft_skills: [skill-a]，也支持按阶段精确绑定：
enabled_craft_skills:
  all: []       # 全阶段通用
  beat: []      # 仅 chapter-beat（--mode beat）注入
  draft: []     # 仅 chapter-draft（--mode draft）注入
  polish: []    # 仅 chapter-polish（--mode polish）注入

lint:
  # 留空默认使用跨题材双字阈值（轻轻: 3.0, 微微: 3.0），避免误伤武侠“轻功/微臣”
  # 日轻/校园如需更严格单字预警，可取消注释覆盖：
  density_limits: {轻: 4.5, 微: 3.5}
  max_em_dash_per_k: 4.5          # 全文破折号密度上限（次/千字）
  max_ellipsis_per_k: 6.0         # 全文省略号密度上限（次/千字）
  max_same_para_lead: 3           # 连续同首字起手自然段预警阈值
  repeat_phrase_threshold: 4      # 单章高频短语复读预警阈值
  word_target_tolerance: 0.35     # 相对目标字数偏差提示比例
  modern_register_check: true     # 现代日常语域检查（拦半文言“便”/“了一分”/“不紧不慢”/考评标签；古风可关）

context:
  max_reader_known_entries: 40    # 超过此条目数时自动折叠早期低相关条目
  recent_reader_known_chapters: 8 # 始终完整保留最近 N 章的 reader-known 条目
  max_total_chars: 18000          # 上下文工作集字符预警上限（超限时在 stderr 列出体积前三区块；0 为关闭）

foreshadowing:
  dormant_chapters: 15            # 活跃伏笔超过该章数未触碰（按 last_touched_ch/planted_ch）触发沉寂提醒；0 为关闭
```

---

## 七、边写边迭代引擎的 3 条实践约定

1. **个案留在本书，通用回流引擎**：写某本书时临时想到的专属规则，写在 `workspace/<书名>/.novel-kit.yaml`、`constitution.md` 或 `local-skills/`；只有确认对以后所有书都通用的改进，才抽象进外层 `keyako-novel/skills/` 或 `scripts/`。
2. **改引擎先跑回归与单测**：修改 Skill 提示词或脚本后，先运行 `python3 -m unittest discover -s tests -v`，再对内置的 2 章示例书 `examples/demo-book/` 跑一遍 `check_continuity.py --strict`、`pack_context.py` 和 `lint_prose.py`，确认没改坏再用到真实书稿。
3. **依赖 `schema_version` 平滑演进**：每本书的 `.novel-kit.yaml` 均带有 `schema_version: 1`。日后如果要给伏笔或角色卡增加新字段，脚本可按版本号兼容旧书，避免升级引擎影响正在连载的作品。
