# keyako-novel

一个对 **人类阅读** 与 **AI 协作** 双友好的个人长篇写作引擎仓库。采用 **纯 Markdown + 轻量 YAML Frontmatter + 零依赖 Python 校验脚本**，支持管理世界观、带声线与行动风格的角色卡、伏笔生命周期、碎片灵感池，并通过双时间线防剧透机制逐章推进创作。

---

## 一、整体工作流是如何运作的

传统用 AI 写长篇有三个痛点：**聊久了忘设定、看完大纲提前剧透、写完一章台账没人维护**。`keyako-novel` 用一套工程化的 6 步闭环解决这些问题：

```mermaid
flowchart TD
    I["日常碎片灵感 (ideas/inbox.md)"] -->|"idea-triage 整理晋升"| B["静态设定与动态台账 (bible/ + tracking/)"]
    S["0. 开书共创 (book-init)"] -->|"定宪法 / 大纲 / 初始角色卡"| B
    B -->|"1. 细纲策划 (chapter-beat)"| Beat["beat.md 场景节拍 (人工拍板 beat_approved)"]
    Beat -->|"pack_context.py 自动剥离剧透"| Draft["2. 正文写作 (chapter-draft)"]
    Draft -->|"lint_prose.py 扫描 AI 腔"| Polish["3. 审稿去味 (chapter-polish)"]
    Polish -->|"4. 章后回写 (state-sync)"| Gate["人工审批《状态变更提案》"]
    Gate -->|"check_continuity.py 连续性门禁"| B
```

整套流程的核心运行逻辑可以概括为 4 句话：
1. **不靠长对话记忆**：每次写稿都是无状态的，由脚本按确定性规则把本章需要的设定、出场角色卡和前文末尾精准拼装给 AI。
2. **信息视角严格隔离**：`tracking/author-truth.md`（作者真相）和 `tracking/reader-known.md`（读者已知）分开存放，写正文和润色时强制禁止 AI 读取前者，彻底杜绝角色“未卜先知”和提前剧透。
3. **所有关键节点由人拍板**：细纲不批准不写正文、去味只给对照表由人勾选、章后状态变更必须先出提案经你确认再写入台账。
4. **硬逻辑交给脚本，创造力交给 AI**：死人复活、伏笔倒置或逾期、AI 腔套话由本地 Python 脚本确定性拦截，不靠提示词祈祷模型自律。

---

## 二、仓库结构与“双 Git 隔离”机制

为了让你能够**边写小说、边迭代完善本仓库的 Skill 和脚本**，同时保证私人书稿绝对不会混入引擎仓库的历史，`keyako-novel` 采用**嵌套双 Git + `.gitignore` 隔离**：

```text
keyako-novel/                      # 【外层仓】引擎本身（可自由迭代、公开或同步）
├── .git/                          # 外层 Git 历史：只记录 Skill、模板、脚本的更新
├── .gitignore                     # 已忽略 workspace/*，外层 Git 完全看不见你的真实书稿
├── AGENTS.md                      # AI 总控规范（CLAUDE.md 为其软链接）
├── skills/                        # 6 个核心流程 SKILL.md
├── scripts/                       # 零依赖 Python 确定性工具脚本
├── templates/                     # 开新书的空白模板
├── examples/demo-book/            # 2 章演示样例书（专门用来测试引擎迭代，不碰真稿）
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

这会把 `templates/` 完整复制到 `workspace/my-first-book/` 并填好基础配置。

### 阶段 1：开书共创与定纲（`book-init`）

打开你常用的 AI 编程/写作工具（Claude Code、Cursor、Gemini CLI 等），因为根目录有 `AGENTS.md`（及软链 `CLAUDE.md`），AI 会自动按路由调用 `skills/book-init/SKILL.md`。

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
* **运作过程**：AI 读取大纲、上章末尾、角色当前状态、逾期/临近伏笔以及 `author-truth.md`，优先围绕 **1 条贯穿事件或连续动线**（控制无因果硬切 ≤ 1 次）设计 3–5 个场景节拍，标明各场建议篇幅、场景衔接方式、信息披露边界与章末钩子，为日常闲笔留出呼吸感。你调整并拍板后，AI 写入 `manuscript/chapters/ch002/beat.md`，并在 YAML 头部标记 `status: beat_approved`。

#### 第 2 步：防剧透上下文打包与正文写作（`chapter-draft`）
* **怎么触发**：
  > “`ch002` 细纲已批准，请先运行 `pack_context.py` 打包上下文，再按 `chapter-draft` 写 `ch002` 正文。”
* **运作过程**：
  1. `scripts/pack_context.py` 会按 `beat.md` 中的 `cast` 与 `foreshadowing_touch` 精确拼装上下文，**自动剥离** `author-truth.md`、后续大纲、世界观隐藏规则、伏笔的 `author_truth` 行、角色卡的隐藏设定，并按 `cast` 与 `first_appearance` 过滤未登场角色的动态快照与专有名词词条；同时自动带入前章及本章已写段落的末尾 2000 字用于续写衔接。
  2. AI 基于干净上下文，遵守反设定报幕（As You Know, Bob）、反行程播报硬衔接与第三人称限制视角规则（关键被追问时允许镜头抽离半步留白）落笔，输出到 `manuscript/chapters/ch002/draft.md`。当单章目标字数 ≥ 5000 字（如日轻 8000–10000 字长章）时，自动按场景分 3–4 批协作追加，每批写完暂停由你把关节奏与口吻。

#### 第 3 步：程序化初筛与声线去味（`chapter-polish`）
* **怎么触发**：
  > “请用 `chapter-polish` 审一下 `ch002` 的初稿，先跑 `lint_prose.py`，再给我改前改后对照。”
* **运作过程**：AI 先运行 `scripts/lint_prose.py` 扫描高频 AI 腔、呼吸套话换皮、自定义黑名单、高频修饰词密度预警（`轻`/`微`）以及限制视角提示（`pov-camera-hint`）；再对照角色卡复核 7 类问题（含配角设定报幕、物理常识与单场道具一致性、无意视角滑出与刻意留白的区分），输出**改前 / 改后对照表**。你挑选要采纳的条目后，AI 只做局部精准替换，绝不篡改剧情事实。

#### 第 4 步：章后状态提取与人工审批回写（`state-sync`）
* **怎么触发**：
  > “`ch002` 定稿了，请用 `state-sync` 提取本章状态变更提案。”
* **运作过程**：
  1. AI 对比定稿与旧台账，输出一份**只读的 6 块《第 2 章状态变更提案》**：A. 读者已知新增、B. 伏笔变动、C. 角色动态快照与新角色建卡、D. 双层滚动摘要、E. **静态设定与词条锚定**（回捞正文中敲定的社团名、人数、时间细节及常驻配角词条写入 `bible/`）、F. 连贯性风险预警。
  2. 你核对或删改其中几条并回复确认后，AI 才把变更写入 `tracking/` 和 `bible/`，并将 `beat.md` 标为 `status: synced`。
  3. 最后运行 `scripts/check_continuity.py` 过一遍确定性连续性门禁，确认无误后进入下一章。

---

## 四、6 个核心 Skill 权限与防剧透边界速查

| Skill 名称 | 能否读 `author-truth.md` | 能否改 `bible/` 与 `tracking/` | 核心人工拍板点 |
| :--- | :--- | :--- | :--- |
| `book-init` | 允许（初始拆分） | 分步确认后写入 | 故事核、创作宪法、卷纲与初始人设 |
| `idea-triage` | 允许（核对冲突） | 确认后才写入 | 决定碎片晋升去向或归档 |
| `chapter-beat` | **允许**（转为可披露线索） | 禁止（只写 `beat.md`） | 拍板连续动线、场景节拍与 `status: beat_approved` |
| `chapter-draft` | **严格禁止** | 禁止（只写 `draft.md`） | 长章分段把关节奏、口吻与衔接 |
| `chapter-polish` | **严格禁止** | 禁止（只改 `draft.md`） | 勾选要采纳的润色对照项 |
| `state-sync` | 允许（核对揭示状态） | **审批后才写入** | 审核 6 块《状态变更提案》，防静默篡改与吃书 |

---

## 五、配套脚本速查（Python 3 标准库，零依赖）

```bash
# 1. 初始化一本新书（加 --git 自动开启内层独立 Git 仓库）
python3 scripts/init_book.py <book-slug> --title "<书名>" --genre "<题材>" --git

# 2. 按章组装防剧透写稿上下文（自动按 cast/first_appearance 过滤，并支持长章已写末尾续写衔接）
python3 scripts/pack_context.py <book-dir> <chXXX>

# 3. 运行全书确定性连续性门禁（检查死人复活、角色卡缺失、伏笔逾期/倒置、未批先写）
python3 scripts/check_continuity.py <book-dir> [--strict]

# 4. 扫描指定章节的高频 AI 腔、黑名单、视角提示（pov-camera-hint）与高频修饰词密度预警
python3 scripts/lint_prose.py <book-dir> <chXXX>
```

---

## 六、边写边迭代引擎的 3 条实践约定

1. **个案留在本书，通用回流引擎**：写某本书时临时想到的专属规则，写在 `workspace/<书名>/constitution.md` 或 `local-skills/`；只有确认对以后所有书都通用的改进，才抽象进外层 `keyako-novel/skills/` 或 `scripts/`。
2. **改引擎先拿 `examples/demo-book/` 做回归**：修改 Skill 提示词或脚本后，先对内置的 2 章示例书跑一遍 `check_continuity.py`、`pack_context.py` 和 `lint_prose.py`，确认没改坏再用到真实书稿。
3. **依赖 `schema_version` 平滑演进**：每本书的 `.novel-kit.yaml` 均带有 `schema_version: 1`。日后如果要给伏笔或角色卡增加新字段，脚本可按版本号兼容旧书，避免升级引擎影响正在连载的作品。
