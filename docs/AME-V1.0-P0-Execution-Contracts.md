# AME V1.0 P0 可执行设计契约补充

状态：设计规范草案，待交叉审查（IN_REVIEW 前置材料）  
适用范围：AME V1.0 现有记忆生命周期；不新增产品功能  
关联文件：
- `AME-V1.0-P0-Remediation-Plan.md`
- `AME-V1.0-Design-Review-Addendum-2026-12-14.md`
- `AME-V1.0-Scope-and-Acceptance.md`

**本文件是可执行设计契约的候选基线，不是实现证明，不代表 R01–R12 已关闭。** 其中标注为“基线选择”的数值须在 Acceptance 文档中通过目标环境基准确认；若基准不通过，应调整参数并记录理由，不得降低安全不变量。

## 1. 统一整改状态与证据格式

### 1.1 状态定义

- `OPEN`：尚无完整规范，或规范存在未解决缺口。
- `IN_REVIEW`：规范章节、测试规格和反例矩阵已提交，等待独立审查。
- `CLOSED`：规范审查通过、跨文档一致性通过，且本任务要求的设计证据齐全。实现类测试仍未通过时，只能标记“设计关闭”，不能标记“实现验收通过”。

R 项状态不得仅凭口头确认或文档已创建而改变。

### 1.2 每项任务必填记录

每项 R01–R12 必须维护以下机器可读字段（YAML）：

```yaml
id: R01
status: OPEN
owner_role: design-owner
reviewer_role: independent-reviewer
preconditions: []
normative_refs:
  - docs/AME-V1.0-Data-Contract.md#memory-identity
test_spec_refs:
  - tests/specs/test_memory_identity.md
evidence_refs: []
counterexamples:
  - duplicate-same-fact
  - similar-different-fact
review:
  verdict: PENDING
  reviewer: null
  rationale: null
closure:
  design_closed: false
  implementation_verified: false
  acceptance_refs: []
```

当前尚未指定个人责任人，故统一使用角色占位符；不得把占位符解释为已分配人员。没有真实测试文件时，`test_spec_refs` 指向待创建规格路径，并明确标记为待创建，不得伪造证据链接。

### 1.3 关闭证据包

每个 R 项的关闭记录必须包含：
1. 规范文件路径、章节锚点及规范版本/提交 SHA；
2. 测试规格 ID、测试文件路径、用例 ID 和预期结果；
3. 实际运行命令、运行环境、依赖版本、运行时间；
4. 运行结果摘要（通过/失败/跳过数量）及完整日志/CI 链接；
5. 覆盖的正常、边界、拒绝、并发、崩溃恢复反例；
6. 独立审查者、结论、未解决问题；
7. 设计关闭与实现验收两个独立布尔状态。

只有规范审查可以关闭设计项；只有可复核的实现测试可以证明实现验收。任何 UNKNOWN、缺失日志、跳过的必测用例或不可复现环境均不得记为通过。

## 2. R01 — 对象关系与身份判定

**规范主文档：** [AME-V1.0-Data-Contract.md §1](AME-V1.0-Data-Contract.md#1-r01-memory-identity)。本节保留跨整改项的概要判定表；字段语义、规范化、幂等、检索边界和关闭条件以 Data Contract 为准。若概要与主文档冲突，以经审查更新后的 Data Contract 为准，并同步修订本节及追踪清单。

### 2.1 对象职责

`Trace → Candidate → Memory → Version` 是对象关系，不是每次输入都必须创建四种实体：

- Trace：一次被接收的输入痕迹，具有稳定 `trace_id` 和接收幂等键。
- Candidate：一个或多个 Trace 形成的待判断对象；不得被检索为正式记忆。
- Memory：稳定逻辑身份，标识一个范围明确的事实/偏好/事件等记忆主题实例。
- Version：Memory 的不可变内容版本。内容改变创建新 Version，不原位修改旧 Version。

一条输入包含多个可独立判断的命题时，按原子命题拆分候选；无法无损拆分时保留原始候选，不强行合并。

### 2.2 Identity key

Identity key 不使用自然语言文本或 embedding 相似度作为唯一键。候选的确定性身份范围由以下规范化维度组成：
- tenant/user scope（V1.0 单用户本地实例仍显式保留 owner scope）；
- memory type；
- subject/entity reference：必须使用带标签的状态联合类型，例如 `{"state":"known","ref":"entity-id"}` 或 `{"state":"unknown"}`；unknown 不是 SQL NULL，也不是裸 JSON null；
- predicate/attribute；
- qualifier/scope（例如地点、对象、适用条件）；每个字段必须保留 missing、explicit-null、unknown、not-applicable（若 schema 允许）和 known(value) 的区别；
- temporal scope：必须使用带标签的状态表示，区分 unknown、not-applicable、明确区间和明确开放端点；`end=null` 仅在明确区间结构中表示正无穷，不代表 unknown。

对规范化字段序列做版本化 canonical serialization，再计算稳定摘要作为候选匹配索引。算法版本必须写入记录；升级不得静默改变既有身份。该摘要是候选匹配键，不是事实真伪证明，也不是唯一合并授权。

### 2.3 判定表

| 条件 | 判定 | 行为 |
|---|---|---|
| 同一 owner/type/subject/predicate/qualifier/temporal scope，且规范化命题相同 | 重复 | 关联已有 Trace/Memory；幂等返回，不创建新 Version |
| 主题相同但 predicate 或 qualifier 不同 | 不同事实 | 创建独立 Candidate/Memory，不合并 |
| 同一命题，来源或确认状态新增但内容未变 | 补充证据 | 追加来源关联/证据事件，不创建内容版本，除非可见内容改变 |
| 同一事实范围，内容有明确时间演进且不矛盾 | 新版本 | 保持 memory_id，创建新 version_id，按有效时间建立版本关系 |
| 同一事实范围、同一有效时间内命题互斥 | 冲突 | 保留双方候选/版本，建立 conflicts_with；不自动选胜者 |
| identity 维度缺失或匹配不确定 | 未决 | 保持 Candidate/PENDING_REVIEW；禁止自动合并或正式覆盖 |

Identity key 只能缩小候选集合；最终分类必须由确定性字段比较和明确规则完成。语义相似、同一实体、同一主题或重复出现次数均不足以证明同一事实。

## 3. R06 — 版本与冲突规则

- Version 内容、来源快照、创建时间和版本身份不可变；纠错通过新增版本完成。
- `supersedes(A, B)` 是有方向关系：A 是新版本，B 是其取代对象；必须同一 memory_id 或经显式迁移规则证明范围一致，并记录原因、actor、时间和有效区间。该关系不删除 B。
- `conflicts_with(A, B)` 是对称关系：在重叠适用范围内，A 与 B 不能同时作为无条件确定结论；它不表示任一方为真。
- 未解决冲突的默认检索行为：可以返回候选摘要和冲突标记，但不得将任一方作为唯一无条件事实；高风险/强约束调用必须返回 conflict/unknown，不得自行择一。
- 冲突解决只允许明确授权的本地用户/治理 API 执行；模型、导入文档和普通写入 API 无权解决。解决操作必须引用证据或用户决策理由并写审计事件。
- 解决后旧版本仍保留为历史版本；是否从默认检索结果隐藏由状态过滤决定，不物理删除，不改变其原始来源。
- 版本关系不可形成 supersedes 环；写入时拒绝自环和环路。conflicts_with 不得连接已删除对象的正文，只允许必要的最小关系墓碑按删除策略处理。

## 4. R07 — 删除状态机与事务提交边界

### 4.1 核心不变量

删除请求被确认成功时，该对象必须已经不可被任何正式检索路径返回。不存在“DELETE_REQUESTED 已提交但仍可召回”的中间窗口。

### 4.2 状态和转换

| 当前状态 | 事件/前置条件 | 单事务动作与提交点 | 成功后状态 | 失败/重试 |
|---|---|---|---|---|
| ACTIVE | 授权删除请求 | 单个 `BEGIN IMMEDIATE` 事务：验证 owner/权限；写最小墓碑和单调 delete_seq；将 memory 标为 RECALL_BLOCKED；写审计事件；提交 | RECALL_BLOCKED | 任一写入失败则整个事务回滚，外部返回失败/UNKNOWN；相同幂等请求可重试 |
| RECALL_BLOCKED | 清理任务领取 | 事务中领取任务并写 lease；不得解除阻断 | PURGE_PENDING | lease 到期后可重新领取；重试不超过策略上限 |
| PURGE_PENDING | 清理分块 | 每个批次一个事务，幂等删除正文、来源关系、FTS/结构化索引和可重建派生数据；墓碑保留 | PURGE_PENDING | 回滚当前批次；保留阻断；重试 |
| PURGE_PENDING | 所有清理目标已核验为空 | 事务内核对正文/来源/索引记录计数和对象引用；写验证事件 | PURGE_VERIFIED | 任一残留则保持 PURGE_PENDING，记录原因并重试/人工处置 |
| PURGE_VERIFIED | 最终确认 | 写终态审计；保留最小墓碑；状态置 DELETED | DELETED | 可幂等重试；不得恢复到 ACTIVE |

`DELETE_REQUESTED` 仅作为请求事件/事务内部短暂状态，不单独提交为可检索状态。状态机持久化从 ACTIVE 原子跳转至 RECALL_BLOCKED。若客户端在提交后断线，重复请求以幂等键查询原结果，不得创建第二个删除任务。

### 4.3 检索门禁

所有检索路径必须在返回正文前检查权威 Memory 状态，且只允许 ACTIVE/符合冲突策略的对象返回。RECALL_BLOCKED、PURGE_PENDING、PURGE_VERIFIED、DELETED 一律不可召回。FTS 命中不是授权结果；必须回查权威记录。缓存返回前也必须执行同一状态门禁；删除事务成功后缓存失效事件/版本水位必须同步提交，无法保证时关闭缓存读取而非放行。

### 4.4 重复请求、失败与人工处置

- 同一幂等键、同一请求摘要：返回原删除操作身份和当前状态。
- 同一幂等键、不同请求摘要：拒绝 `IDEMPOTENCY_KEY_REUSE`，不得覆盖原操作。
- 删除事务提交前失败：整体回滚，仍为 ACTIVE；不得返回“删除已受理”。
- 提交结果不确定：返回 UNKNOWN；客户端使用同一幂等键查询，不得生成新键盲目重试。
- 清理重试达到上限：维持召回阻断，标记 NEEDS_OPERATOR；绝不回滚到 ACTIVE。
- 人工处置只能继续清理、修复索引或确认数据隔离；不得通过人工按钮解除墓碑/召回阻断来规避失败。

## 5. R08 — 墓碑、水位与恢复

- 墓碑最小字段：tombstone_id、owner_scope、memory_id、delete_seq、request_id、created_at_utc、reason_code（受限枚举）、integrity metadata。不得包含正文、摘要或原始敏感内容。
- delete_seq 在同一数据库事务中单调递增；不得从墙钟时间推导。恢复水位必须覆盖备份生成时已提交的删除事件。
- 墓碑至少保留至所有可能包含该对象的备份均超过其保留期限并已过期/销毁。若无法证明备份清单完整或离线备份最大年龄未知，则墓碑保留期限为无限期（V1.0 默认）。
- 恢复顺序：隔离目标库 → 验证备份 schema 与完整性 → 验证墓碑账本完整性及水位 → 应用所有高于备份水位的墓碑 → 重建/验证正文索引和派生数据 → 全量执行召回门禁检查 → 写恢复审计事件 → 才允许开放检索。
- 墓碑缺失、损坏、序列有洞、签名/完整性校验失败或水位来源不可确认：恢复状态为 QUARANTINED/UNKNOWN，拒绝开放检索；不得以“尽力恢复”绕过。
- 恢复后水位不得低于已确认的持久化删除高水位；无法取得独立于待恢复快照的高水位证明时，不得声称具备防回滚保证。
- 单机本地哈希/校验和仅能检测部分损坏或篡改；不能抵御同时控制数据库、备份和密钥的管理员。产品声明必须写清此威胁边界。

## 6. R09 — 模型输出与确定性校验

模型仅可返回 Candidate Proposal，不得返回可直接写入的 Memory 状态。建议 schema：

```json
{
  "schema_version": "1",
  "candidate_type": "Fact",
  "claims": [{
    "subject": {"state": "unknown"},
    "predicate": "string",
    "value": "string",
    "qualifiers": {},
    "temporal_scope": {"state": "unknown"},
    "source_trace_ids": ["trace-id"]
  }],
  "summary": "string",
  "model_confidence": null
}
```

确定性校验器至少使用以下拒绝类别：
- `SCHEMA_INVALID`：字段、类型或版本不符合 schema；
- `SOURCE_MISSING` / `SOURCE_NOT_OWNED`：来源不存在或不属于当前 owner；
- `SENSITIVE_CONTENT_BLOCKED`：敏感策略拒绝；
- `GOVERNANCE_FIELD_FORBIDDEN`：模型试图设置可信等级、删除状态、权限或正式版本；
- `IDENTITY_UNRESOLVED`：对象身份不确定；
- `CONFLICT_UNRESOLVED`：存在未解决冲突；
- `DELETION_BLOCKED`：目标处于删除阻断状态；
- `POLICY_DENIED`：其他明确策略拒绝；
- `VALIDATION_INTERNAL_ERROR`：校验器无法完成，按拒绝/UNKNOWN 处理。

模型置信度只是模型自报元数据，不得升级来源可信度或覆盖上述拒绝。

## 7. R10 — 写入事务与检索可见时机

以下操作必须各自在一个数据库事务内完成：
1. 接收 Trace：幂等键登记、Trace 持久化和接收审计事件。
2. 创建/更新 Candidate：Candidate 及其 Trace 关联、判定状态和审计事件。
3. 正式巩固：Memory/Version、来源关联、冲突/版本关系、权威状态、索引更新任务和审计事件。
4. 删除受理：墓碑、delete_seq、召回阻断状态、缓存失效水位/事件和审计事件。
5. 冲突解决：授权检查、关系/状态变更和审计事件。

正式记忆只有在事务提交成功，且来源关联与权威状态均存在后才可检索。索引可采用事务内更新的 SQLite FTS5；若使用事务外重建/派生索引，则必须先将对象标记为 NOT_INDEX_READY，检索过滤该状态，重建验证完成后再通过事务切换为 ACTIVE/INDEX_READY。任何事务失败均不得使对象进入可检索状态。

## 8. R11 — 逻辑时间与最小任务租约

- `created_at_utc` 等墙钟字段用于审计展示，不作为唯一排序或防回拨依据。
- 生命周期顺序使用数据库事务内分配的单调整数序列/水位；同一实例内的 TTL 到期判断使用持久化时间基准并记录最近观测值。
- 观察到墙钟回拨时，不得减少逻辑水位或延长已过期对象的生命；若无法可靠判定当前时间，过期动作进入待确认，不得复活对象。
- 连续重启不得重置任务状态、尝试次数、逻辑水位或幂等记录。启动恢复先扫描过期租约，再重新领取任务。
- 仅在确实采用持久化异步清理任务时启用以下最小机制：状态 PENDING/RUNNING/RETRY_WAIT/DONE/NEEDS_OPERATOR；lease 采用数据库逻辑序列与 owner token；租约默认 60 秒，到期可重新领取；每次失败最多 5 次，采用有限退避；达到上限转 NEEDS_OPERATOR 并保持安全阻断。不得无限自动重试。
- 任务执行必须幂等；旧 worker 在 lease 失效后提交结果时，必须因 owner token/lease generation 不匹配而被拒绝。
- 若当前 V1.0 实现无需异步队列，则不引入队列、租约或死信子系统；直接同步执行短事务/清理即可。上述机制不是新增产品功能，而是仅对已存在的异步副作用规定最小可靠性。

## 9. R12 — SQLite、幂等和迁移边界

### 9.1 SQLite 事务策略

- 使用 SQLite 本地事务；写事务统一采用 `BEGIN IMMEDIATE`，避免先读后写的升级竞态。
- SQLite 的单写者模型是并发写入的权威仲裁；WAL 可用于读写并行，但不宣称支持多写者并行。
- 所有关键唯一性由数据库 UNIQUE/PRIMARY KEY 约束保证，应用层预检查只用于友好错误，不是正确性边界。
- 建议基线：busy_timeout 5000 ms；仅对 SQLITE_BUSY/SQLITE_LOCKED 做最多 3 次有限重试（总尝试次数含首次执行），退避 50 ms、100 ms；耗尽返回可识别的 `DATABASE_BUSY`，由调用方使用原幂等键重试。不可重试约束错误、校验错误和磁盘 I/O 错误。
- 不得在事务外执行会改变同一对象权威状态的副作用；外部副作用通过事务内 outbox 记录后幂等执行。

### 9.2 幂等键

- 幂等唯一范围为 `(owner_scope, operation_type, idempotency_key)`，并存储规范化 request_hash 和原始结果引用。
- 同键同 request_hash：返回第一次操作的结果/当前状态。
- 同键不同 request_hash：拒绝 `IDEMPOTENCY_KEY_REUSE`，保留原记录。
- 缺少必需幂等键的写操作拒绝，不自动生成无法由调用方重试的临时键。
- 幂等记录保留期不得短于相关业务对象及可恢复备份的最大生命周期；无法确定时随墓碑/业务对象保留。

### 9.3 唯一约束与索引

至少需要唯一约束覆盖幂等范围、trace 接收身份、version_id、(memory_id, version_sequence) 和删除 request_id/delete_seq。关系表对重复关系设置唯一约束并规范化对称关系端点顺序。索引只用于查找，不作为权威事实；检索结果必须回查权威状态和删除门禁。

索引重建在隔离/不可检索状态下执行：记录源数据高水位 → 从权威表全量重建 → 校验对象数、来源关联数及关键摘要 → 在单事务内提交索引版本与 READY 标记。校验失败保持 NOT_INDEX_READY，检索不得使用该索引。

### 9.4 Schema 迁移

- 每个数据库保存单调 schema_version；迁移按明确版本顺序执行，单次迁移具备事务性或明确的可恢复分步协议。
- V1.0 只承诺当前 schema 和紧邻的前一 schema 版本可升级；不承诺任意历史版本直接升级。
- 升级前必须完成一致性检查和可恢复备份；迁移失败保持维护/隔离状态，不开放写入。
- 不支持自动降级迁移。恢复备份时必须先执行 R08 墓碑/水位校验，再开放数据库。
- 任何破坏性迁移必须有字段级数据映射、失败恢复步骤和迁移测试。

## 10. R07/R08/R10/R12 联合审查顺序

删除、事务和恢复必须作为一个整体审查：
1. 删除受理事务定义墓碑、delete_seq、RECALL_BLOCKED 和 outbox/cache invalidation 的原子提交。
2. 清理任务仅消费已提交的删除事件；每个清理批次幂等且不解除召回阻断。
3. PURGE_VERIFIED 只能在权威表、来源关系、索引和派生数据均核验后产生。
4. 备份包含数据快照及对应删除水位；恢复时先验证并应用更高水位墓碑，再重建索引。
5. 索引 READY 和检索开放必须晚于墓碑应用及召回门禁验证。
6. 任一阶段 UNKNOWN/损坏/水位不一致均进入隔离，不允许降级为成功。

## 11. R01–R12 追踪状态（当前）

| ID | 状态 | 责任角色 | 前置条件 | 规范定位（目标） | 测试证据（目标） | 当前审查结论 |
|---|---|---|---|---|---|---|
| R01 | OPEN | design-owner / independent-reviewer | 无 | Data-Contract §2 | tests/specs/test_memory_identity.md（待创建） | 未审查 |
| R02 | OPEN | design-owner / independent-reviewer | R01 | Architecture / Data-Contract | tests/specs/test_trigger_ttl.md（待创建） | 未审查 |
| R03 | OPEN | design-owner / independent-reviewer | R09 | Security / Data-Contract | tests/specs/test_hard_constraints.md（待创建） | 未审查 |
| R04 | OPEN | design-owner / independent-reviewer | R01 | Data-Contract | tests/specs/test_memory_types.md（待创建） | 未审查 |
| R05 | OPEN | design-owner / independent-reviewer | R01、R04 | Data-Contract / Security | tests/specs/test_provenance.md（待创建） | 未审查 |
| R06 | OPEN | design-owner / independent-reviewer | R01 | Data-Contract | tests/specs/test_version_conflicts.md（待创建） | 未审查 |
| R07 | OPEN | design-owner / independent-reviewer | R10、R12 | Security / Data-Contract | tests/specs/test_delete_state_machine.md（待创建） | 未审查 |
| R08 | OPEN | design-owner / independent-reviewer | R07、R10、R12 | Security / Architecture | tests/specs/test_restore_tombstones.md（待创建） | 未审查 |
| R09 | OPEN | design-owner / independent-reviewer | R01、R04 | Security / Data-Contract | tests/specs/test_model_validation.md（待创建） | 未审查 |
| R10 | OPEN | design-owner / independent-reviewer | R01、R06、R07、R12 | Architecture / Data-Contract | tests/specs/test_transaction_visibility.md（待创建） | 未审查 |
| R11 | OPEN | design-owner / independent-reviewer | R07、R10 | Architecture / Data-Contract | tests/specs/test_clock_jobs_ttl.md（待创建） | 未审查 |
| R12 | OPEN | design-owner / independent-reviewer | R01、R07、R08、R10 | Data-Contract / Acceptance | tests/specs/test_sqlite_idempotency_migrations.md（待创建） | 未审查 |

注：角色为责任类型，不代表具体人员已接受任务。规范定位为目标章节；四份正式规范尚未建立时，相关 R 项保持 OPEN。

## 12. 当前结论

- 本文件补齐了可执行设计规则的候选文本，但尚未经过独立审查。
- R01–R12 全部保持 OPEN。
- 本文件及相关文档不构成编码许可或设计冻结。
- 测试规格路径目前为待创建，不得称为测试已存在或已运行。
- 代码、故障测试、资源基准和 A1–A8 均为 NOT VERIFIED。
