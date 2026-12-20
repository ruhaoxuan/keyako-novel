---
name: chapter-beat
description: 章纲与场景节拍策划。在动笔写新一章正文之前使用，结合大纲、伏笔与角色状态产出 3-5 个场景节拍并等待作者拍板。
---

# chapter-beat：章纲与场景节拍策划

## 读写权限
- **优先输入**：先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode beat` 一次性获取**写前一致性预检（Preflight）**、按优先级排好序的伏笔调度清单、策划阶段技法（`enabled_craft_skills.beat` / `all`）、大纲、真相、角色快照与上一章末尾衔接（无需手动逐个翻读 7–9 个文件）。
- **允许读取**：`.novel-kit.yaml`、`constitution.md`、`manuscript/outline.md`、`tracking/rolling-summary.md`、`tracking/foreshadowing.md`、`tracking/character-state.md`、`tracking/author-truth.md`、`tracking/reader-known.md`、上一章 `draft.md` 末尾。
- **允许写入**：仅创建或更新 `manuscript/chapters/<chXXX>/beat.md`。
- **禁止行为**：严禁在 `beat.md` 获得作者批准（`status: beat_approved`）前直接偷跑写正文；批准细纲后，**严禁在当前读过 `author-truth.md` 的会话里直接顺手写正文**（应交由独立 `@chapter-drafter` 子代理或新会话执行）。

## 交互流程

1. **确定性写前预检（Preflight）**：
   - 先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode beat` 获取自动装配的策划包；
   - 优先核对 `[0] 写前一致性预检（Preflight）` 中的预警：若上一章尚未 `synced` 或存在 `pending_confirmation` 的 `review.md`，先提醒作者确认是否补做收尾；留意非存活角色警戒（`dead`/`missing`）与**关键动态关系张力提醒**（如敌对/决裂关系切忌无铺垫直接亲密互动）；
   - 按脚本排好序的「**漏埋提醒（unplanted 但已到埋设章）→ 逾期 → 本章到期 → 长期沉寂 → 近期临近 → 候选线索（candidate）**」顺序列出值得在本章埋设、推进、转正或回收的伏笔 ID。
2. **输出本章约束简报**：
   - 简明列出：本章对应的大纲节点、承接上一章的悬念、当前主角位置与状态、本章拟触碰的伏笔。
3. **给出 3–5 个场景节拍草案（遵循连续动线、多视角清晰度与防反向剧透原则）**：
   - **连续动线优先**：单章优先围绕 **1 条贯穿事件或连续动线** 展开，控制无因果的时空硬切（建议整章 ≤ 1 次），并明确写出相邻场景之间的**衔接方式**（行动/物件/情绪承接），避免拼贴孤立切片。
   - **多视角显式声明**：若本章包含跨场景交叉视角，必须在 YAML 头部 `pov` 中以列表列出全部视角角色（如 `pov: [char-a, char-b]`），并在**每个场景标题中显式标明本场视角**（同一场景内严禁无过渡跳视角）。
   - **留足日常呼吸感**：禁止把细纲塞成高密度的“设定打卡清单”，主动为日常闲聊、环境氛围与人物小情绪留出篇幅；当目标字数为长章（如 8000–10000 字）时，为每个场景标明**建议篇幅区间**（如每场 2000–3000 字），便于后续按场景分段写作。
   - **防反向剧透写法（极其重要）**：
     - `# 信息披露边界` 面向写稿 AI 的部分，只写 **允许暴露** 与 **角色行为边界**（例如：“被追问过往原因时，主角只用玩笑或沉默岔开，不做具体解释”），**绝对禁止在正文可见区抄录 `author-truth.md` 的真相原文或未登场角色的未来剧情**！
     - 若策划阶段需要给自己和作者留一份“防误触真相自查备忘”，必须将其包裹在 `<!-- author-only -->` 与 `<!-- /author-only -->` 注释块中，`pack_context.py` 会在写稿前将其物理剥离。
   - 每个场景必须包含：**地点/时间、本场视角、建议篇幅、与上一场的衔接方式、出场人物、核心冲突/动作、情绪走向**。
   - 明确设计**章末钩子**（悬念、反差或悬而未决的选择）。
4. **人工拍板与落盘**：
   - 根据作者的修改意见调整节拍；
   - 获得作者明确同意后，按 `templates/manuscript/chapters/_beat-template.md` 格式写入 `manuscript/chapters/<chXXX>/beat.md`，确保 YAML 头部的 `chapter`、`cast`、`mentions`、`foreshadowing_touch`、`pov`、`word_target` 填写准确，并将 `status` 设为 `beat_approved`（长章初始化 `drafted_scenes: 0`）。
   - 落盘后明确提醒作者下一步：通过 `@chapter-drafter`（独立防剧透子代理）或新开干净对话启动 `chapter-draft`。
