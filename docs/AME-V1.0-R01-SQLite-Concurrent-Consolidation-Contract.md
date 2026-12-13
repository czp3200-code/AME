# R01 × R10 × R12 — SQLite 并发重复巩固契约补充

状态：设计补充草案，待 R10/R12 交叉审查；不是生产 schema 或实现证明  
基线：main @ bfe521567f564dd3b9c7189e88a67668bf725340  
工作分支：docs/r01-sqlite-concurrency-contract  
范围：仅澄清现有 R01 身份状态编码、R10 正式巩固事务、R12 SQLite 唯一性/幂等边界；不新增产品功能，不授权整体编码。

## 1. 发现与裁定

当前规范存在一个必须在实现前消除的跨文档歧义：

- `docs/AME-V1.0-Data-Contract.md §1.4.1` 明确规定 missing、explicit null、unknown、not-applicable 是四种不同状态；subject_ref 必须使用 `known(ref)` 或 `unknown`，裸 null/缺失无效或未决。
- `docs/AME-V1.0-P0-Execution-Contracts.md §2.2` 将未知 subject 描述为“显式 null”。

**裁定：Data Contract §1.4.1 的带标签字段状态是规范权威。** Execution Contracts §2.2 中“未知时为显式 null”不得解释为 SQL NULL、JSON null 或与显式无值相同；该措辞必须在后续同步修订中改为“未知必须编码为显式 `unknown` 状态标签”。

实现不得将以下状态压缩为同一个 SQL NULL：

| 语义 | 规范编码要求 | 可否作为已解析身份参与自动巩固 |
|---|---|---|
| missing | 字段不存在/状态标签 MISSING | 否，UNRESOLVED |
| explicit null | 状态标签 EXPLICIT_NULL；仅限 schema 允许显式无值的字段 | 仅按该字段规则 |
| unknown | 状态标签 UNKNOWN | 否，UNRESOLVED |
| not-applicable | 状态标签 NOT_APPLICABLE；必须有 predicate schema 依据 | 仅按该字段规则 |
| known(value) | 状态标签 KNOWN + 规范化值 | 是，仍须所有身份字段 MATCH |

subject_ref 的 unknown/unknown 仍为 UNRESOLVED。不得通过把两边都存成 NULL，利用 SQL 的 NULL 比较/唯一性行为制造“相等”。

## 2. SQLite 身份唯一性边界

### 2.1 唯一键的定义

对所有身份字段均已确定、整体 tuple 判定为 MATCH 的巩固请求，确定性身份层生成：

- `identity_schema_version`：规范化规则版本；
- `identity_canonical`：保留状态标签、类型、字段边界和规范化值的规范字节序列；
- `identity_key`：对上述规范字节序列计算的稳定摘要，或直接使用规范字节作为唯一键。

`identity_key` 不是事实真伪证明，也不单独授权合并。应用层必须在身份键命中后继续比较 canonical claim 内容，并按 R01/R06 分类为完全重复、修订或冲突。**相同 identity tuple 但 claim 内容不同，不得被当成完全重复。**

V1.0 的活动数据库在任一时刻必须使用一个明确的身份规范版本。升级身份规范时必须执行显式迁移、冲突预检和唯一性验证；不得让新旧规范版本并存而形成两条逻辑 Memory。迁移无法证明等价或出现键碰撞时，必须中止并隔离/待审，不得自动合并。

### 2.2 必须由数据库执行的唯一性

生产 schema 至少必须保证：

1. 每个 owner scope + 已解析 identity key 最多一个逻辑 Memory；
2. 每个 Memory 的 version sequence 唯一；
3. 同一 Trace 对同一 Memory/claim 的来源关联不能重复；
4. 每个巩固幂等键在 owner scope + operation type 范围内唯一，且绑定 request_hash；
5. Memory、初始 Version、Trace 关联、巩固幂等结果和审计事件要么全部提交，要么全部回滚。

下列为**约束意图示例**，不是已存在的 AME DDL；正式字段名须由未来 schema 统一：

```sql
CREATE TABLE memories (
  memory_id TEXT PRIMARY KEY,
  owner_scope TEXT NOT NULL,
  identity_schema_version INTEGER NOT NULL,
  identity_key BLOB NOT NULL,
  canonical_claim BLOB NOT NULL,
  lifecycle_state TEXT NOT NULL,
  UNIQUE (owner_scope, identity_key)
);

CREATE TABLE memory_versions (
  version_id TEXT PRIMARY KEY,
  memory_id TEXT NOT NULL REFERENCES memories(memory_id),
  version_sequence INTEGER NOT NULL,
  canonical_content BLOB NOT NULL,
  UNIQUE (memory_id, version_sequence)
);

CREATE TABLE memory_trace_links (
  link_id TEXT PRIMARY KEY,
  owner_scope TEXT NOT NULL,
  memory_id TEXT NOT NULL REFERENCES memories(memory_id),
  trace_id TEXT NOT NULL,
  source_claim_key BLOB NOT NULL,
  UNIQUE (owner_scope, memory_id, trace_id, source_claim_key)
);
```

重要限制：

- `identity_key` 必须 NOT NULL；UNRESOLVED 候选不得插入正式 Memory 表。
- 不得仅建立普通非唯一索引后依赖“先 SELECT 再 INSERT”。
- 不得将 unknown、missing 或非法状态编码成可用的 identity key。
- 上述唯一约束不得被应用层捕获冲突后无条件吞掉；必须读取胜出记录并重新执行确定性分类。
- 是否允许删除后的同一身份重新创建 Memory，须服从 R07/R08 墓碑与恢复契约；本补充不授权绕过删除门禁。

## 3. 正式巩固事务协议

一次正式巩固操作必须使用单个 SQLite 写事务。规范基线为 `BEGIN IMMEDIATE`；它使写入者在读取“是否已存在”之前取得写事务仲裁，避免 deferred read-to-write upgrade 竞态。SQLite 仍是单写者模型；WAL 不代表多写者并行。

### 3.1 事务内步骤

1. 校验 owner scope、来源 Trace 所有权、候选状态、字段状态和规范版本；任何未决身份均不得进入正式 Memory。
2. 以 `(owner_scope, operation_type, idempotency_key)` 读取幂等记录：
   - 相同 request_hash：返回原操作结果/当前状态；
   - 不同 request_hash：拒绝 `IDEMPOTENCY_KEY_REUSE`；
   - 不存在：继续。
3. 根据确定性规范化结果计算 identity key 和 canonical claim。
4. 尝试创建逻辑 Memory。数据库唯一约束是最终仲裁者；若 identity key 已存在，读取胜出 Memory。
5. 对胜出 Memory 执行 canonical claim 比较：
   - 内容完全相同：判为重复巩固，不创建新 Memory/Version；
   - 内容不同：转入 R01/R06 的修订/冲突分类；不得伪装为重复。未获得确定分类时保留候选并拒绝自动巩固。
6. 确保新建 Memory 时恰好创建其初始 Version；重复请求不得再创建 Version。
7. 将本次 Trace 及 claim 来源关联到最终胜出 Memory；关系唯一约束防止同一关联重复。
8. 写入幂等结果和审计事件。
9. 提交事务。仅提交成功后，Memory 才可进入正式检索可见状态。

步骤 4–8 中任何错误均回滚整个事务。禁止在提交前向检索层发布 Memory、缓存条目或成功事件。

### 3.2 并发竞争的失败方处理

当两个独立请求以不同 Trace、不同幂等键并发巩固同一完全相同的事实：

- 事务胜出方创建唯一 Memory 和初始 Version，并关联自己的 Trace。
- 竞争方在唯一性冲突后，必须在自己的事务中重新读取胜出 Memory，重新校验 owner、identity schema、identity key 和 canonical claim。
- 确认为完全重复后，竞争方将自己的 Trace 关联到同一 Memory；不得仅返回“重复键”错误并丢失 Trace 关系。
- 竞争方不得创建第二个 Memory 或第二个初始 Version。
- 两个请求各自的幂等记录和审计事件均应保留；最终两个 Trace 都可从持久化关系追溯到同一 Memory。
- 若重新读取失败、提交状态不确定或无法证明内容完全相同，返回明确失败/UNKNOWN，保留原幂等键供查询；不得猜测成功。

## 4. 锁忙、重试和崩溃边界

遵守 R12 §9.1 的既有基线：busy_timeout 5000 ms；仅对 SQLITE_BUSY/SQLITE_LOCKED 做最多 3 次总尝试（含首次），退避 50 ms、100 ms。不得重试约束错误、schema 错误、校验错误或磁盘 I/O 错误。

- 重试必须使用同一业务幂等键和同一 request_hash。
- SQLITE_BUSY/LOCKED 耗尽返回 DATABASE_BUSY；不得报告巩固成功。
- 若客户端在 COMMIT 后、收到响应前断开，调用方用原幂等键查询结果；不得生成新键盲目重试。
- 进程在 COMMIT 前崩溃：SQLite 回滚未提交事务；重试后按同一幂等键执行。
- 进程在 COMMIT 后崩溃：Memory、Version、Trace 关联、幂等结果和审计事件必须一起存在；重试返回既有结果。
- 不得把仅在应用内存中的“已成功”状态作为提交证据。

## 5. 真实 SQLite 集成验收规格

本节是未来实现验收要求，不是当前已执行测试。必须使用临时目录中的真实 SQLite 数据库文件、至少两个独立连接和独立 worker；不得使用 `:memory:`、单一连接串行调用或内存 reference ledger 代替。

| ID | 场景 | 必须断言 |
|---|---|---|
| SQLITE-R01-01 | 两个 worker 同时巩固两个不同 Trace、同一完全相同 identity + claim | 1 个 Memory、1 个初始 Version、2 个 Trace link、2 个幂等结果、2 个审计事件 |
| SQLITE-R01-02 | 强制同步屏障，让两个 worker 在巩固入口同时起跑 | 重复运行结果稳定；不依赖某个 worker 固定胜出 |
| SQLITE-R01-03 | 相同 identity key、不同 canonical claim | 不得按重复处理；进入明确修订/冲突/未决路径 |
| SQLITE-R01-04 | predicate/qualifier/subject/temporal scope 任一身份字段不同 | 不误合并；按规范生成独立身份或 UNRESOLVED |
| SQLITE-R01-05 | 两个 unknown subject | 两者均不得生成正式 Memory；不得由 SQL NULL 唯一性行为决定 |
| SQLITE-R01-06 | 同一请求幂等重放 | 返回同一操作结果；对象和关系计数不增长 |
| SQLITE-R01-07 | 同一幂等键、不同 request_hash | 拒绝 IDEMPOTENCY_KEY_REUSE；原记录不变 |
| SQLITE-R01-08 | 在 Memory/Version/link/audit 任一写入点注入异常 | 整笔事务回滚；无半成品或检索可见对象 |
| SQLITE-R01-09 | COMMIT 后模拟响应丢失，再以原幂等键查询 | 读到已提交完整结果，不重复创建 |
| SQLITE-R01-10 | 持有竞争写锁触发 BUSY/LOCKED | 只按有限重试策略处理；耗尽后 DATABASE_BUSY，不伪报成功 |
| SQLITE-R01-11 | 相同 Trace/claim link 并发重复插入 | 唯一关系只保留一条 |
| SQLITE-R01-12 | 数据库关闭重开后检查结果 | Memory、Version、两个 Trace link、幂等记录和审计事件仍一致 |

并发规模、重复次数和资源阈值由 Acceptance 在固定测试环境后确定；在基准未建立前，不得臆造性能通过门槛。至少需要保存 SQLite 版本、编译选项/驱动版本、journal_mode、synchronous、busy_timeout、worker 数、同步屏障实现、运行命令、完整日志、最终数据库核验查询和提交 SHA。

## 6. 关闭门槛与当前状态

本补充完成不代表 R01/R10/R12 关闭。后续至少还需要：

1. Data Contract 与 Execution Contracts 对字段状态编码的措辞同步一致；
2. R12 正式 schema 采用等效唯一约束，并完成 schema/migration 评审；
3. R10 正式巩固事务和提交可见性契约通过交叉审查；
4. 真实 SQLite 集成测试实现并通过 SQLITE-R01-01 至 12；
5. 运行证据可复核，独立审查者确认无 Trace 丢失、重复 Memory、重复 Version 或半提交；
6. R01、R10、R12 的设计关闭与实现验证状态分别记录，不互相代替。

当前状态保持：

- R01: OPEN
- R10: OPEN
- R12: OPEN
- SQLite production integration: NOT CREATED / NOT RUN
- Production schema: NOT DEFINED
- Implementation acceptance: NOT VERIFIED
- Overall coding authorization: NOT GRANTED

本补充只把已有规范中的并发唯一性与 Trace 关联要求具体化；不新增 AME 功能，不启动整体编码，不改变任何删除、隐私、权限或治理边界。
