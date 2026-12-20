# 伏笔台账（Foreshadowing Ledger）

> 用固定格式记录每条伏笔的生命周期，供 `check_continuity.py` 确定性校验与 `chapter-beat` 写前提醒。
> 允许状态：`candidate`（候选线索，暂不确定是否回收） | `unplanted`（已规划未埋） | `active`（已埋待收） | `resolved`（已回收） | `dropped`（已废弃）
> 优先级：`high` | `medium` | `low`

<!-- 示例格式（新建书时可替换或删除）：
## F001 | 伏笔简短标题
- **status**: active
- **planted_ch**: ch001
- **last_touched_ch**: ch001
- **target_ch**: ch010
- **resolved_ch**:
- **priority**: high
- **reader_knows**: 正文里读者目前看到的表面线索。
- **author_truth**: 幕后真正含义与计划如何回收（pack_context.py 会自动隐藏此行）。
-->
