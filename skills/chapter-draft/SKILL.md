---
name: chapter-draft
description: 正文写作。当某章的 beat.md 已批准（status: beat_approved），需要严格按场景节拍和防剧透上下文逐章或逐场景撰写正文时使用。
---

# chapter-draft：正文写作（防剧透隔离）

## 读写权限（严格执行）
- **优先输入**：先运行 `python3 scripts/pack_context.py <book-dir> <chXXX>` 获取已自动过滤的干净上下文。
- **允许读取**：`constitution.md`、本章 `beat.md`、`tracking/reader-known.md`、`tracking/rolling-summary.md`、`bible/glossary.md`、**仅限 `beat.md` 中 `cast` 列出的角色卡公开小节**、前 1–2 章 `draft.md` 末尾。
- **严格禁止读取**：
  - `tracking/author-truth.md`
  - `manuscript/outline.md` 中本章之后的任何内容
  - 角色卡中的 `## 4. 隐藏设定与秘密` 小节
  - 未在 `cast` 中列出的角色卡
- **允许写入**：仅写入 `manuscript/chapters/<chXXX>/draft.md`（并将本章 `beat.md` 状态更新为 `status: drafted`）。

## 交互流程

1. **门禁校验**：
   - 检查 `beat.md` 的 YAML 头部：若 `status` 不是 `beat_approved`（或 `drafted` 重写），立即停止并提示作者先用 `chapter-beat` 拍板细纲。
2. **上下文装填**：
   - 调用 `pack_context.py`（或严格按允许清单手动读取），重点确认每个出场角色的「声线与说话风格」和「行动与情绪外化」。
3. **逐场景写作**：
   - 严格按照 `beat.md` 中的场景顺序、视角（`pov`）与信息披露边界展开，不跨章抢跑。
   - 遵守 `constitution.md` 的文风红线与 AI 腔黑名单；用具体动作、对话和感官细节呈现情绪（Show, Don't Tell），不要替读者写总结陈词。
   - **禁止“设定报幕”（反 As You Know, Bob）**：严禁借配角台词向当事人复述双方早已知道的背景、过往事件或人物评语（例如“你平时这么可靠，还忘了上个月……全年级都传遍了”）。人设应通过随手小事自然呈现，旧事与传闻需由眼前具体的生活契机引出、点到为止，将背景信息自然分摊到后续场景消化。
   - **禁止“行程播报式硬衔接”**：场景结尾严禁借角色内心把后续所有场景的待办清单一次性默念预告（如“先去 A 送表，再去 B 赶那段安静时间”），也不要提前贴出下一场的氛围标签；只写当下具象的动作或紧接着的单一步骤，自然把镜头带入下一场。
   - **长章分段协作机制**：当本章 `word_target` ≥ 5000 字（如日轻 8000–10000 字长章）时，**禁止一次性强行写完一整章**；必须按 `beat.md` 拆分为 3–4 个写作批次（每批写 1 个大场景、约 2000–3000 字），依次追加写入 `draft.md`。每写完一个场景暂停一次，让作者确认日常氛围、口吻与场景衔接后再继续下一段，确保长章不赶场、不注水、不被单次输出长度截断。
   - 续写后续场景前，再次运行 `pack_context.py` 以自动带入本章已写段落的末尾衔接。
4. **写后自检与落盘**：
   - 写入 `manuscript/chapters/<chXXX>/draft.md`，在回复末尾附上极简核对：实际字数、节拍覆盖情况、预定伏笔是否自然落地。
   - 若写作时临时冒出不错的新设定或新点子，**不要私自写入 `bible/`**，只在回复末尾列为“待定建议”，留待 `state-sync` 或 `idea-triage` 处理。
