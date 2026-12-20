---
name: revision-rollback
description: 改稿回滚与中期大纲校准。当作者决定推翻重写已 synced 的旧章、删改已入账剧情，或中期调整分卷大纲与伏笔计划时使用。
---

# revision-rollback：改稿回滚与中期大纲校准

## 适用场景
- **场景 A（旧章返工 / 推翻重写）**：某章（如 `ch004`）此前已完成 `state-sync`（`status: synced`），现需修改其中的关键事件、人物去向或伏笔，需要安全清理受影响的 `tracking/` 台账并退回写作状态。
- **场景 B（中期大纲与伏笔大修）**：写完若干章后灵感演进，决定调整后续分卷走向、合并/废弃某条伏笔或调整未揭示的幕后真相。

## 读写权限
- **允许读取**：全书 `manuscript/outline.md`、受影响章节的 `beat.md` / `draft.md`、全部 `tracking/`、`bible/`，以及内层 Git 历史（若启用了 `--git`，可通过 `git log` / `git diff` 精准定位旧章引入的台账变更）。
- **允许写入**：**确认前零写入**；收到作者明确批准后，按提案回滚或校准 `tracking/`、`manuscript/outline.md` 及受影响章节的 `beat.md` 状态。

## 交互流程

1. **影响面审计（只读不写）**：
   - 明确改动起点章 `chXXX` 与改动范围：
     - **时间线影响**：找出 `tracking/reader-known.md` 与 `tracking/rolling-summary.md` 中所有 `>= chXXX` 的条目；
     - **伏笔影响**：找出 `tracking/foreshadowing.md` 中 `planted_ch >= chXXX` 或 `resolved_ch >= chXXX` 或在受影响章节中被推进的伏笔 ID；
     - **角色状态与设定影响**：核对 `tracking/character-state.md`（包括最新实时快照，以及可选的 `## 角色状态分章轨迹` 与 `## 动态关系演进` 中所有 `>= chXXX` 的条目）以及 `bible/` 中由该章锚定的词条/角色状态（例如原本被写死的角色改活）；
     - **作者事实优先原则**：回滚提案仅做审计建议，不得静默覆盖作者手动修改过的设定或台账事实，冲突项需明确列出由作者拍板；
     - **下游连锁检查**：若 `chXXX` 之后已有写完的章节（如 `ch005`、`ch006`），逐一标明哪些后续章节会因本次改动产生事实冲突，需要同步返工。
2. **输出《回滚与校准提案》（暂停等待确认）**：
   - 分项列出具体拟执行的清理/调整动作：
     1. 拟回退状态的章节（例如将 `chXXX/beat.md` 从 `synced` 退回 `beat_approved` 或 `beat_draft`）；
     2. `reader-known.md` / `rolling-summary.md` 拟删除或标注 `[pending-revision]` 的条目；
     3. `foreshadowing.md` 拟回调的状态（如 `active -> unplanted`、`resolved -> active` 或 `dropped`）；
     4. `character-state.md` / `bible/` 拟恢复或修正的字段（若书稿启用了内层 Git，可提示对应历史 commit 供精确还原参考）；
     5. 下游受影响章节的返工清单。
3. **人工拍板与落盘**：
   - 经作者确认后执行文件更新；
   - 运行 `python3 scripts/check_continuity.py <book-dir>` 验证回滚后的仓库状态无死链、无非法状态、无伏笔时间倒置；
   - 提醒作者：重跑返工旧章写稿时，使用独立 `@chapter-drafter`（或新会话）运行 `pack_context.py <book-dir> <chXXX>`，脚本会自动按章节水位线屏蔽未来条目。
