---
name: chapter-beat
description: 章纲与场景节拍策划。在动笔写新一章正文之前使用，结合大纲、伏笔与角色状态产出 3-5 个场景节拍并等待作者拍板。
---

# chapter-beat：章纲与场景节拍策划

## 读写权限
- **允许读取**：`constitution.md`、`manuscript/outline.md`、`tracking/rolling-summary.md`、`tracking/foreshadowing.md`、`tracking/character-state.md`、`tracking/author-truth.md`、`tracking/reader-known.md`、上一章 `draft.md` 末尾。
- **允许写入**：仅创建或更新 `manuscript/chapters/<chXXX>/beat.md`。
- **禁止行为**：严禁在 `beat.md` 获得作者批准（`status: beat_approved`）前直接偷跑写正文。

## 交互流程

1. **前置检查**：
   - 核对上一章是否已完成 `state-sync`（上一章 `beat.md` 应为 `status: synced`）；若未同步，先提醒作者确认是否补做回写。
   - 运行或参照 `tracking/foreshadowing.md`，按「**逾期 → 本章到期 → 近期临近**」顺序列出值得在本章推进或回收的伏笔 ID。
2. **输出本章约束简报**：
   - 简明列出：本章对应的大纲节点、承接上一章的悬念、当前主角位置与状态、本章拟触碰的伏笔。
3. **给出 3–5 个场景节拍草案**：
   - 每个场景必须包含：**地点/时间、出场人物、核心冲突/动作、情绪走向、信息披露边界**（明确指出哪些 `author-truth` 本章只能侧面暗示，绝不能直接说破）。
   - 明确设计**章末钩子**（悬念、反差或悬而未决的选择）。
4. **人工拍板与落盘**：
   - 根据作者的修改意见调整节拍；
   - 获得作者明确同意后，按 `templates/manuscript/chapters/_beat-template.md` 格式写入 `manuscript/chapters/<chXXX>/beat.md`，确保 YAML 头部的 `cast`、`foreshadowing_touch`、`pov` 填写准确，并将 `status` 设为 `beat_approved`。
