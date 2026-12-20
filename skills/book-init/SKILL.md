---
name: book-init
description: 开书共创与全书大纲制定。当作者想根据题材和初步想法探讨故事核、制定创作宪法、搭建分卷大纲并初始化初始设定与角色卡时使用。
---

# book-init：开书共创与全书大纲制定

## 读写权限
- **允许读取**：`ideas/inbox.md`（若已有碎片）、`templates/`、目标书稿目录内所有文件。
- **允许写入**：在各步骤获得作者确认后，写入 `.novel-kit.yaml`、`constitution.md`、`manuscript/outline.md`、`tracking/author-truth.md`、`tracking/foreshadowing.md`、`tracking/rolling-summary.md`、`bible/world.md`、`bible/characters/`。
- **禁止行为**：不要在第一轮对话就直接生成一整套长篇大纲或强行替作者拍板核心设定。

## 交互流程（4 步收敛）

### 第 1 步：题材与故事核探讨
1. 若目标书稿尚无目录，提示先运行 `python3 scripts/init_book.py <slug> --title "<书名>" --git`。
2. 围绕作者给出的题材、脑洞（以及 `ideas/inbox.md` 中已有灵感），通过 **3–5 个聚焦问题** 一起敲定：
   - **核心卖点与期待感**：读者为什么会追下去？
   - **主角的核心欲望与致命缺陷**：主角最想要什么，什么弱点会反复给他惹麻烦？
   - **世界观的核心规则与代价**：力量/社会/悬疑机制的边界在哪里？
   - **叙事视角与基调**：第一人称、单线第三人称限制视角，还是多角色分场交叉视角？写实、轻喜剧还是冷峻悬疑？

### 第 2 步：锁定创作宪法（`constitution.md`）与配置文件（`.novel-kit.yaml`）
- 将确认好的叙事视角、文风基调、禁忌写法、目标单章字数与 AI 腔黑名单整理成草案，经作者确认后写入 `constitution.md`，并按题材特点在 `.novel-kit.yaml` 中核对 `word_target_per_chapter` 与可选 `lint.density_limits`（例如日轻/校园可设单字频率预警，武侠/古风可保持默认或关闭特定字频）。
- **防反向剧透铁律**：`constitution.md` 的写作红线**严禁写具体幕后真相原文或后续章节号**（只写抽象规则，如“严禁在正文提前点破 `tracking/author-truth.md` 中的未揭示真相”），防止 `pack_context.py` 注入宪法时反向泄漏剧透！

### 第 3 步：共创主线与分卷大纲
1. 结合题材提供 2–3 种结构方案（如三幕式、悬疑剥洋葱式、多卷冒险式）供作者选择。
2. 共同细化关键里程碑（开篇钩子、第一卷高潮、中期大反转、终局收束），确认后：
   - 将主线与分卷结构写入 `manuscript/outline.md`；
   - 将幕后黑手、未公开的终极真相剥离写入 `tracking/author-truth.md`；
   - 将已规划好的大伏笔登记进 `tracking/foreshadowing.md`（初始状态为 `unplanted`）；
   - `tracking/rolling-summary.md` 的「全书总梗概」初始只写**开篇起点现状**（不要把第 3 章以后才转学/登场的角色或中期转折写成全书预告片，以免早期章节被剧透）。

### 第 4 步：生成初始世界观与核心角色卡
- 按 `templates/bible/characters/_template.md` 为主角与 2–4 个核心配角建立初始角色卡，补齐 **常用别名/绰号/职衔（`aliases`）**、**声线与说话风格（含称呼与内心指代、日常态典型台词）** 和 **行动与情绪外化**，并同步更新 `bible/characters/_index.md`。
- **防剧透检查**：
  - `bible/world.md` 公开背景中**不要写入尚未登场的未来角色或未来事件**（例如“即将转入的 XXX”应放在隐藏规则或待其登场后通过 `state-sync` 锚定）；
  - 角色卡公开区的「典型台词示例」**严禁提前放入中后期剧情爆点/告白/揭秘名台词**（此类台词属于剧情节点，只放 `outline.md` 或 `## 4. 隐藏设定与秘密`）。
- 未确定的细节留白标注 `待定`，不要过度编造用不上的设定。
