---
name: idea-triage
description: 灵感整理与孵化晋升。当作者想梳理 ideas/inbox.md 中的碎片脑洞、对话或反转，检查与现有设定的冲突并决定归档或晋升时使用。
---

# idea-triage：灵感整理与孵化晋升

## 读写权限
- **允许读取**：`ideas/inbox.md`、`ideas/incubating/`、`bible/`、`tracking/foreshadowing.md`、`tracking/author-truth.md`、`manuscript/outline.md`。
- **允许写入**：`ideas/`；**仅在获得作者明确确认后**，才可写入 `bible/`、`tracking/foreshadowing.md` 或 `tracking/author-truth.md`。

## 交互流程

1. **扫描与分类**：读取 `ideas/inbox.md` 中所有标记为 `[raw]` 的条目，按类型归纳为四类：
   - 世界观/规则补充
   - 人物亮点/金句/微动作
   - 潜在伏笔或反转
   - 局部场景桥段
2. **冲突核对与去向建议**：对每条灵感检查是否与现有 `bible/` 或 `tracking/author-truth.md` 冲突，并给出明确建议：
   - **晋升**：直接落入指定文件（如新增伏笔 `F00X` 或写入某角色卡）；
   - **孵化**：移入 `ideas/incubating/<topic>.md` 继续打磨；
   - **保留/放弃**：标为 `[archived]` 或 `[dropped]`。
3. **人工拍板（必须暂停等待确认）**：以编号清单呈现建议，等待作者回复具体采纳哪几条。
4. **落盘与追溯**：
   - 将确认晋升的内容写入对应目标文件；
   - 在 `ideas/inbox.md` 原条目后更新状态标签（例如 `[raw]` 改为 `[promoted -> F004]` 或 `[incubating -> ideas/incubating/xxx.md]`），**不要删除原始记录**。
