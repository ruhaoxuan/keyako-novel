---
name: state-sync
description: 章后状态提取与台账回写。当某章正文 draft.md 定稿后使用，提取读者已知、伏笔变动、角色状态与三层滚动摘要，经作者确认后更新仓库记忆。
---

# state-sync：章后状态提取与台账回写

## 读写权限与事实边界
- **优先输入**：先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode sync` 一次性获取同步前预检（含定稿净字数、`review.md` 未确认预警、滚动摘要 8 章窗口预警）以及本章定稿、细纲与全部台账基线。
- **允许读取**：`pack_context.py --mode sync` 输出、本章定稿 `draft.md` 与 `beat.md`、全部 `tracking/` 文件、`bible/`。
- **允许写入**：**确认前零写入**；收到作者明确确认后，更新 `tracking/` 下各文件、按需补充 `bible/`（含角色卡、`world.md`、`glossary.md`），并将本章 `beat.md` 标记为 `status: synced`。
- **作者事实 vs. 派生投影铁律**：`rolling-summary.md`、`character-state.md` 快照、`reader-known.md` 等由 AI 提取的台账属于**派生投影**；作者手写或明确确认的 `draft.md`、`bible/` 与手动修订过的台账条目属于**作者事实**。派生投影**绝不可静默覆盖作者已手改的事实**；若发现冲突，必须在 F 块显式标出并交由作者裁决。

## 交互流程

1. **生成《第 X 章状态变更提案》（只读不写）**：
   先运行 `python3 scripts/pack_context.py <book-dir> <chXXX> --mode sync`，核对 `[0] 同步前预检` 预警后，对比本章 `draft.md` 与当前台账，分 6 块输出清晰提案：
   - **A. 读者已知新增（`tracking/reader-known.md`）**：
     - 本章正文明确披露的新事实、新线索；**每条必须严格以 `- **chXXX**：` 开头**（供 `pack_context.py` 按章节水位线确定性过滤，防止返工重写旧章时时间穿越）；
     - 若对应 `tracking/author-truth.md` 中的某条真相，标明 `[revealed: chXXX]` 或 `[partial: chXXX]`。
   - **B. 伏笔台账变动（`tracking/foreshadowing.md`）**：
     - 新埋伏笔（分配新 ID，如 `F00X`，注明 `status: active`、`planted_ch`、`last_touched_ch`、预期 `target_ch`、`priority`）；
     - 写作中自然长出、暂不确定是否回收的潜在线索，可登记为 `status: candidate`（无需强行填 `target_ch`）；
     - 既有 `unplanted` 伏笔若已在本章正式落地，**务必提案将其改为 `status: active`** 并核对 `planted_ch` 与 `last_touched_ch`（防止漏改状态）；
     - 推进中的旧伏笔（补充 `reader_knows` 新进展，并**务必同步更新 `last_touched_ch: chXXX`**，避免误触长期沉寂提醒）；
     - 已回收的旧伏笔（改为 `status: resolved`，必填 `resolved_ch` 与 `last_touched_ch`）。
   - **C. 角色状态、分章轨迹与关系演进（`tracking/character-state.md` & `bible/characters/`）**：
     - 实时快照严格使用 `- **角色名（char-id）**` 标题行格式（括号内写精确 `char-id`，不要在标题行括号里提及别的出场角色名，防止过滤误判）；
     - 拆清「**位置**」「**外在可见状态**」「**关键持有物**」「**当前已知关键情报**」；若需记录角色未表露的真实心理，务必单独写在「**内心隐秘状态**」子行下（`pack_context.py` 会自动对非 POV 角色隐藏此行，防止限制视角读心）；
     - **分章轨迹增量**：若本章主要角色发生关键位置迁移、伤势/持有物变化，在 `## 角色状态分章轨迹` 追加一条 `- **chXXX | char-id**：...`（仅写外在可见状态，供未来返工旧章自动历史回溯）；
     - **动态关系演进**：若本章出现重要人物关系转折（如戒备、冷战、决裂、同盟、和解），在 `## 动态关系演进` 追加一条 `- **chXXX | char-a <-> char-b**：关系=阶段（原因）`（供后续 `--mode beat` 预检关系冲突）；
     - 若有重要新角色登场，给出新建角色卡草案（按 `templates/bible/characters/_template.md`，含 `aliases`、称呼、声线与微动作）并同步登记到 `bible/characters/_index.md`；若已有角色在本章获得新绰号/职衔/化名，顺手提案补入角色卡 `aliases`；若角色关系发生阶段性大转折（如冷战和好），提示是否更新角色卡的阶段声线备注。
   - **D. 三层滚动摘要（`tracking/rolling-summary.md`）**：
     - 在「近期逐章摘要」新增本章 2–3 句摘要（必须以 `- **chXXX**：` 开头）；
     - **滑动窗口淘汰（必查）**：若「近期逐章摘要」已超过 **8 章**（`--mode sync` 预检会自动提示），必须将最旧的章节压缩并入「分卷/阶段定稿摘要（每卷 300–500 字）」，并从「近期逐章摘要」移除，防止上下文无限膨胀与中层剧情断层；
     - 必要时微调「全书总梗概（严格 ≤ 300 字，仅反映截至目前已定稿进度，严禁写入未发生的后期预告）」。
   - **E. 静态设定与词条锚定（`bible/world.md`、`bible/glossary.md`、已有角色卡）**：
     - 抓取本章正文里自然敲定的既有设定细则（如具体社团名、班级人数、季节/活动时间、新出现的常驻路人配角姓名与归属），避免后续章节吃书或名字写串。
   - **F. 连贯性风险与作者事实冲突预警**：指出本章与既有设定的任何潜在冲突、派生提取与作者手改事实之间的差异、角色卡与索引不一致，或已逾期/漏埋/长期沉寂的高优伏笔。
2. **人工审批门禁（必须暂停）**：
   - 等待作者审核提案；作者可以直接删改某几条（**作者事实与人工修正优先级永远最高，严禁覆盖**）。
3. **落盘与门禁校验**：
   - 按确认结果更新对应 Markdown 文件，并将本章 `beat.md` 的 YAML 状态改为 `status: synced`；
   - 运行 `python3 scripts/check_continuity.py <book-dir>` 确认全书连续性检查通过，输出最终结果。
