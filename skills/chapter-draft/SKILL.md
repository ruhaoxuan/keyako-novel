---
name: chapter-draft
description: 正文写作。当某章的 beat.md 已批准（status: beat_approved 或续写态 drafting），需要严格按场景节拍和防剧透上下文逐章或逐场景撰写正文时使用。
---

# chapter-draft：正文写作（防剧透物理隔离）

## 执行隔离前提（必查）
- **独立上下文优先**：若当前会话此前执行过 `chapter-beat`、`book-init`、`idea-triage` 或读取过 `tracking/author-truth.md` / `manuscript/outline.md`，**严禁在当前会话直接动笔**！
  - 在支持自定义 Subagent 的客户端（如 Gemini CLI），应将写稿任务委托给 `@chapter-drafter` 在独立干净上下文窗口中运行；
  - 在不支持 Subagent 的客户端（如网页版 Gemini），请提示作者先运行 `pack_context.py` 并新开一个干净对话再粘贴写稿。

## 读写权限（严格执行）
- **优先输入**：先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> [--scene N] [--resume]`（默认 `--mode draft`）获取已自动过滤的干净上下文（脚本会自动加载 `.novel-kit.yaml` 中适用于 `draft` 阶段的 `enabled_craft_skills`，并按章节水位线隔离未来信息）。
- **允许读取**：`pack_context.py`（`--mode draft`）的输出（含 `constitution.md`、可选技法、本章 `beat.md` 公开部分、`reader-known.md`、滚动摘要、本章 `cast` 公开角色卡、前文与本章已写骨架/末尾）。
- **严格禁止读取 / 调用**：
  - `tracking/author-truth.md`
  - `manuscript/outline.md` 中本章之后的任何内容
  - 角色卡中的隐藏设定/秘密小节
  - 未在 `cast` 中列出的角色卡
  - **严禁调用 `pack_context.py --mode beat`**（该模式含幕后真相，仅限 `chapter-beat` 使用）
- **允许写入**：仅写入 `manuscript/chapters/<chXXX>/draft.md`，并在写稿过程中将本章 `beat.md` 状态更新为 `status: drafting`（配 `drafted_scenes: N`），整章完成后更新为 `status: drafted`。

## 交互流程

1. **门禁校验**：
   - 检查 `beat.md` 的 YAML 头部：若 `status` 不是 `beat_approved`、`drafting` 或 `drafted`（重写），立即停止并提示作者先用 `chapter-beat` 拍板细纲。
2. **上下文装填**：
   - 调用 `pack_context.py`：
     - 常规短/中章：`python3 scripts/pack_context.py <book-dir> <chXXX>`
     - 长章分批写作第 N 场：`python3 scripts/pack_context.py <book-dir> <chXXX> --scene N --resume`（脚本会自动带入前半段场景骨架 + 末尾 2000 字，防止前半段道具与细节失忆）。
   - 重点确认每个出场角色的「声线与说话风格（含称呼与内心指代）」与「行动与情绪外化」，并留意上下文中对**非当前 POV 角色**的防读心隔离标注。
3. **逐场景写作**：
   - 严格按照 `beat.md` 中的场景顺序、本场指定 `pov` 与行为披露边界展开，不跨章抢跑，不对非 POV 角色“读心”或使用其不在场才发生的情报。
   - 遵守 `constitution.md` 的文风红线、AI 腔黑名单以及已注入的 `enabled_craft_skills`；用具体动作、对话和感官细节呈现情绪（Show, Don't Tell），不要替读者写总结陈词。
   - **远离隐性散文腔与旁白考评**：现代日常题材尽量用“就”少用半文言“便”，避免“放慢了一分 / 冷了几分”“不紧不慢 / 若有似无”这类 AI 默认散文套话；对话结束后不要补“他接得很顺口”“她说得干脆利落”等替读者打分的考评句；不写“连接相邻高二A班的走廊拐角”式说明书定语。
   - **禁止“细纲心理直译”（用行动留白代替强行辩白）**：当细纲要求角色“没察觉 / 不以为意”时，禁止写一段心理辩白去列举理由论证“他没往别处想、他只当是……”；也不要在同一视角下先写满对方的异常特写再强行让主角装傻，而应收束视角特写，直接写主角自然转入下一个动作，用行动留白体现“没察觉”。
   - **角色微动作克制原则（防脸谱化）**：角色卡中的「微动作习惯」是可选的情绪表达弹药库，**绝非每场必打卡的固定任务**。同一招牌动作在单章内建议最多出现 1–2 次，仅在情绪真正贴合时自然触发。
   - **禁止“设定报幕”（反 As You Know, Bob）**：严禁借配角台词向当事人复述双方早已知道的背景、过往事件或人物评语。人设应通过随手小事自然呈现，旧事与传闻需由眼前具体的生活契机引出、点到为止。
   - **禁止“行程播报式硬衔接”**：场景结尾严禁借角色内心把后续所有场景的待办清单一次性默念预告；只写当下具象的动作或紧接着的单一步骤，自然把镜头带入下一场。
   - **长章分段协作 vs. 常规过渡章轻量模式**：
     - **长章分段（默认，`word_target >= 5000`）**：禁止一次性强行写完一整章；按 `beat.md` 拆分为 3–4 个写作批次（每批 1 个大场景、约 2000–3000 字），依次追加写入 `draft.md`，每批完成后更新 `beat.md` 的 `status: drafting` 与 `drafted_scenes: N`，暂停等待作者确认氛围、口吻与衔接后再继续下一场。
     - **轻量连写模式（可选）**：当 `word_target < 5000` 或作者明确声明“常规过渡章，直接连写初稿”时，可一次性完成全章初稿并统一汇报自检结果，减少机械停顿。
4. **写后自检与落盘（绝不只核对节拍，必须过五项硬查）**：
   - 写入 `manuscript/chapters/<chXXX>/draft.md` 后，先运行 `python3 scripts/lint_prose.py <book-dir> <chXXX>`，再做五项核查：
     1. 实际字数、节拍覆盖与预定伏笔是否自然落地；
     2. **限制视角与防读心自检**：日常主观推进时，检查是否无意滑出了主角自己看不见的外部表情评价（如“他神色看不出波动”），以及是否不小心写出了非 POV 角色的隐秘心理；**例外**：在关键被追问或需要刻意隐藏主角真实心理制造留白时，允许镜头主动抽离半步，切为客观摄像机或偏对方视角；
     3. **物理常识与单场道具一致性**：核对角色手里拿的物件来源是否交代清楚、是否合物理常识，以及与本章前序场景道具是否衔接一致；
     4. **修饰词与微动作减频**：核对 `lint_prose.py` 报告的修饰词密度、段首同构、标点密度及角色微动作/高频短语复读预警；
     5. 整章全部场景写完后，将 `beat.md` 状态更新为 `status: drafted`。
   - 若写作时临时冒出不错的新设定或新点子，**不要私自写入 `bible/`**，只在回复末尾列为“待定建议”，留待 `state-sync` 或 `idea-triage` 处理。
