---
name: book-init
description: 开书共创与全书大纲制定。当作者想根据题材和初步想法探讨故事核、制定创作宪法、搭建分卷大纲并初始化初始设定与角色卡时使用。
---

# book-init：开书共创与全书大纲制定

## 读写权限
- **允许读取**：`ideas/inbox.md`（若已有碎片）、`templates/`、目标书稿目录内所有文件。
- **允许写入**：在各步骤获得作者确认后，写入 `constitution.md`、`manuscript/outline.md`、`tracking/author-truth.md`、`tracking/foreshadowing.md`、`bible/world.md`、`bible/characters/`。
- **禁止行为**：不要在第一轮对话就直接生成一整套长篇大纲或强行替作者拍板核心设定。

## 交互流程（4 步收敛）

### 第 1 步：题材与故事核探讨
1. 若目标书稿尚无目录，提示先运行 `python3 scripts/init_book.py <slug> --title "<书名>" --git`。
2. 围绕作者给出的题材、脑洞（以及 `ideas/inbox.md` 中已有灵感），通过 **3–5 个聚焦问题** 一起敲定：
   - **核心卖点与期待感**：读者为什么会追下去？
   - **主角的核心欲望与致命缺陷**：主角最想要什么，什么弱点会反复给他惹麻烦？
   - **世界观的核心规则与代价**：力量/社会/悬疑机制的边界在哪里？
   - **叙事视角与基调**：第一人称还是第三人称限制视角？写实、轻喜剧还是冷峻悬疑？

### 第 2 步：锁定创作宪法（`constitution.md`）
- 将确认好的叙事视角、文风基调、禁忌写法、目标单章字数与 AI 腔黑名单整理成草案，经作者确认后写入 `constitution.md`。

### 第 3 步：共创主线与分卷大纲
1. 结合题材提供 2–3 种结构方案（如三幕式、悬疑剥洋葱式、多卷冒险式）供作者选择。
2. 共同细化关键里程碑（开篇钩子、第一卷高潮、中期大反转、终局收束），确认后：
   - 将主线与分卷结构写入 `manuscript/outline.md`；
   - 将幕后黑手、未公开的终极真相剥离写入 `tracking/author-truth.md`；
   - 将已规划好的大伏笔登记进 `tracking/foreshadowing.md`（初始状态为 `unplanted`）。

### 第 4 步：生成初始世界观与核心角色卡
- 按 `templates/bible/characters/_template.md` 为主角与 2–4 个核心配角建立初始角色卡，重点补齐 **声线与说话风格（含典型台词示例）** 和 **行动与情绪外化**，并同步更新 `bible/characters/_index.md`。
- 未确定的细节留白标注 `待定`，不要过度编造用不上的设定。
