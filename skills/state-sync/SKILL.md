---
name: state-sync
description: 章后状态提取与台账回写。当某章正文 draft.md 定稿后使用，提取读者已知、伏笔变动、角色状态与滚动摘要，经作者确认后更新仓库记忆。
---

# state-sync：章后状态提取与台账回写

## 读写权限
- **允许读取**：本章定稿 `draft.md` 与 `beat.md`、全部 `tracking/` 文件、`bible/`。
- **允许写入**：**确认前零写入**；收到作者明确确认后，更新 `tracking/` 下各文件、按需补充 `bible/`（含角色卡、`world.md`、`glossary.md`），并将本章 `beat.md` 标记为 `status: synced`。

## 交互流程

1. **生成《第 X 章状态变更提案》（只读不写）**：
   对比本章 `draft.md` 与当前台账，分 6 块输出清晰提案：
   - **A. 读者已知新增（`tracking/reader-known.md`）**：本章正文明确披露的新事实、新线索；若对应 `tracking/author-truth.md` 中的某条真相，标明“已揭示”或“部分揭示”。
   - **B. 伏笔台账变动（`tracking/foreshadowing.md`）**：
     - 新埋伏笔（分配新 ID，如 `F00X`，注明 `planted_ch`、预期 `target_ch`、`priority`）；
     - 推进中的旧伏笔（补充新进展）；
     - 已回收的旧伏笔（改为 `status: resolved`，注明 `resolved_ch`）。
   - **C. 角色状态与新角色（`tracking/character-state.md` & `bible/characters/`）**：
     - 更新出场角色的位置、伤势、物品、关系变化与已知情报；
     - 若有重要新角色登场，给出新建角色卡草案（含观察到的说话风格与微动作）。
   - **D. 双层滚动摘要（`tracking/rolling-summary.md`）**：
     - 新增本章 2–3 句摘要；
     - 必要时微调全书总梗概（严格控制在 300 字以内）。
   - **E. 静态设定与词条锚定（`bible/world.md`、`bible/glossary.md`、已有角色卡）**：
     - 抓取本章正文里自然敲定的既有设定细则（如具体社团名、班级人数、季节/活动时间、新出现的常驻路人配角姓名与归属），避免后续章节吃书或名字写串。
   - **F. 连贯性风险预警**：指出本章与既有设定的任何潜在冲突，或已逾期的高优伏笔。
2. **人工审批门禁（必须暂停）**：
   - 等待作者审核提案；作者可以直接删改某几条（人工修正优先级最高，不得覆盖）。
3. **落盘与门禁校验**：
   - 按确认结果更新对应 Markdown 文件，并将本章 `beat.md` 的 YAML 状态改为 `status: synced`；
   - 运行 `python3 scripts/check_continuity.py <book-dir>` 确认全书连续性检查通过，输出最终结果。
