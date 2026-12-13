# AME V1.0 Data Contract

状态：增量规范（当前仅定义 R01；其余数据契约待对应整改项完成后补充）  
适用范围：AME V1.0 单机、本地 owner scope 的记忆生命周期  
规范性质：本文件中的 MUST / MUST NOT 为强制规则；SHOULD 为默认规则，例外必须记录理由。

## 1. R01 — Memory Identity 与事实粒度

### 1.1 目标与不变量

本节定义输入痕迹、候选、逻辑记忆和不可变版本的身份边界。目标是避免两类相反错误：把不同事实错误合并，以及把同一事实的重放重复巩固。

强制不变量：

1. 对象身份与对象内容分离。内容相似不能代替身份判定。
2. `memory_id` 标识逻辑记忆，不随版本更新改变；`version_id` 标识单个不可变版本。
3. 一个输入可以产生零个、一个或多个候选；不得假设一条输入等于一条记忆。
4. 身份判定不充分时，系统必须保留候选并返回未决，不得猜测合并或覆盖。
5. 重复输入不得仅因重试、重新提取或模型改写而创建重复正式记忆。
6. 同主题不等于同一事实；语义相似、关键词重叠、同一实体或相同 embedding 均不能单独授权合并。

### 1.2 对象身份

| 对象 | 必需身份 | 语义 | 生命周期/约束 |
|---|---|---|---|
| Trace | `trace_id` | 一次被系统成功接收的输入痕迹 | 接收后身份稳定；重试通过接收幂等键识别；不得因再次处理而生成新身份 |
| Candidate | `candidate_id` | 等待确定性判定/巩固的一个或一组命题 | 非正式记忆，不进入正式记忆检索；可关联多个 Trace |
| Memory | `memory_id` | 一个范围明确的逻辑事实/偏好/事件等记忆实例 | 创建后稳定；内容变化不得重用为新身份或原位覆盖 |
| Version | `version_id` | 某个 Memory 的不可变内容版本 | 创建后不可变；内容变化创建新版本；版本属于且仅属于一个 Memory |

`trace_id`、`candidate_id`、`memory_id`、`version_id` 必须在各自命名空间唯一。ID 生成算法由实现层决定，但必须使用足够随机/唯一的标识或受数据库唯一约束保护；不得把自然语言内容摘要直接当作主键。

`candidate_id` 不等于 `memory_id`。候选被拒绝、合并为既有事实或保持未决时，不要求创建 Memory。一个 Memory 可关联多个 Trace 和多个 Version。

### 1.3 原子事实粒度

候选中的每个 claim 应表达一个可独立判真、判假、更新或冲突处理的最小命题。

- 若输入包含多个可独立判断的命题，必须拆分为多个 claims；只有各命题能独立改变而不改变其他命题含义时才拆分。
- 共享同一上下文但不能独立解释的字段应保留在同一 claim 的 qualifiers 中，不能机械拆成多个事实。
- 不得丢失否定、数量、单位、对象、时间、条件、比较范围或来源归属。
- 无法可靠拆分、指代不清或缺少必要限定时，保留原始候选并标记 `IDENTITY_UNRESOLVED`；不得通过模型猜测补齐。
- 一条 Trace 可关联多个 Candidate；一个 Candidate 可关联多个 Trace。关联本身不意味着这些 Trace 的内容完全相同。

### 1.4 身份匹配字段

用于确定性匹配的逻辑 identity tuple：

```text
(owner_scope,
 memory_type,
 subject_ref,
 predicate,
 qualifiers,
 temporal_scope)
```

字段规则：

- `owner_scope`：数据所有者隔离范围。V1.0 单用户本地实例也必须显式存储，不得依赖隐含全局默认值。
- `memory_type`：记忆类型；类型语义不兼容时不得自动匹配。类型具体枚举及转换规则由 R04 定义。
- `subject_ref`：稳定实体引用。必须使用带状态的表示：`known(ref)` 或 `unknown`；字段缺失、裸 JSON `null` 和 `unknown` 不等价。裸 null/缺失属于无效或未决输入，不得作为可匹配实体值；不得按名字相似推断为同一实体。
- `predicate`：命题关系/属性，使用受控、稳定的规范化标识；自由文本谓词无法规范化时进入未决。
- `qualifiers`：影响事实含义或适用范围的限定项，例如地点、对象、单位、条件、角色、来源范围。缺失与显式 null 不得混为一谈。
- `temporal_scope`：事实有效时间或区间。时间未知、无时间维度和明确无限期是不同状态；不得将其默认视为相同。 明确区间使用半开区间 `[start, end)`；端点必须是可确定性比较的规范 UTC 时间表示，`end=null` 仅表示正无穷，不表示 unknown。起点缺失、端点格式/时区无法规范化、或 `end <= start` 时返回 `UNRESOLVED`。

Identity tuple 是候选匹配范围，不是数据库主键，也不是合并授权。其规范化表示必须包含 `identity_schema_version`。字段排序、字符串 Unicode NFC 规范化、数值/单位表示和 null/缺失区分必须确定性定义；实现可采用 canonical JSON 或等价规范化编码。摘要算法和规范化版本必须持久化，算法升级不得静默重算并改变既有 Memory 身份。

**禁止规则：** 不得仅凭自然语言全文 hash、embedding 距离、模型判断、重复次数或同一 subject，将两条候选直接归并。


### 1.4.1 字段状态与三态匹配判定（强制）

字段比较结果只能是：

- `MATCH`：该字段有充分、同义的确定值，可作为身份相同的必要条件之一；不单独授权合并。
- `NO_MATCH`：存在确定的范围/值差异，该 tuple 不得视为同一身份。
- `UNRESOLVED`：至少一侧信息不足或不可比；必须弃权，不得自动合并。

整体 tuple 合成规则：任一硬隔离字段为 `NO_MATCH`，整体立即 `NO_MATCH`；否则任一字段为 `UNRESOLVED`，整体 `UNRESOLVED`；仅当所有必需字段均为 `MATCH` 时，整体才是 `MATCH`。整体 `MATCH` 仍须比较规范化命题内容，不能只凭 tuple 相等创建重复或新版本结论。

#### 字段状态表

| 字段 | 左侧状态 | 右侧状态 | 字段结果 | 强制行为 |
|---|---|---|---|---|
| owner_scope | 已知 A | 已知 A | MATCH | 允许继续比较其他字段 |
| owner_scope | 已知 A | 已知 B（A≠B） | NO_MATCH（硬否决） | 立即停止；禁止跨 owner 比较、合并或共享来源 |
| owner_scope | 缺失/unknown | 任意 | UNRESOLVED | 拒绝巩固为正式身份 |
| subject_ref | 已知实体 A | 同一稳定引用 A | MATCH | 允许继续比较 |
| subject_ref | 已知实体 A | 已知实体 B（A≠B） | NO_MATCH | 不合并 |
| subject_ref | unknown/null | unknown/null | UNRESOLVED | 两个 unknown 不相等；不得把 null 当成可匹配实体值 |
| subject_ref | unknown/null | 已知实体 | UNRESOLVED | 不猜测实体、不合并 |
| subject_ref | 歧义引用 | 任意 | UNRESOLVED | 保留 Candidate |
| qualifier（身份字段） | 同一字段均显式给值 V | 同一字段显式给值 V | MATCH | 仅该限定项匹配 |
| qualifier（身份字段） | 显式 null | 显式 null | MATCH | 表示双方明确断言“无该限定值”；仍须其他字段全部匹配 |
| qualifier（身份字段） | 显式 null | 显式非 null V | NO_MATCH | 明确值不同，不合并 |
| qualifier（身份字段） | 字段缺失 | 字段缺失 | UNRESOLVED | 双方均未提供限定信息，不构成同一性证据 |
| qualifier（身份字段） | 字段缺失 | 显式 null 或显式 V | UNRESOLVED | 缺失不是通配符；不得自动合并 |
| qualifier（身份字段） | 显式 V1 | 显式 V2（V1≠V2） | NO_MATCH | 限定范围不同，不合并 |
| temporal_scope | 同一明确区间 | 同一明确区间 | MATCH | 时间范围相同 |
| temporal_scope | 明确区间 A | 明确区间 B，且不相交 | NO_MATCH | 不同时间范围；按时间演进/独立范围处理，不合并为同一版本身份 |
| temporal_scope | 明确区间 A | 明确区间 B，部分重叠但不相同 | UNRESOLVED | 边界关系不足以证明同一范围；交由时间/冲突规则处理 |
| temporal_scope | unknown | unknown | UNRESOLVED | 两个 unknown 不相等 |
| temporal_scope | unknown | not-applicable | UNRESOLVED | 不可比；不得默认放行 |
| temporal_scope | unknown | 明确区间 | UNRESOLVED | 不猜测时间范围 |
| temporal_scope | not-applicable | not-applicable | MATCH（仅当 predicate schema 声明时间维度不适用） | 必须有 schema 依据；不得由空值推断 |
| temporal_scope | not-applicable | 明确区间 | NO_MATCH | 一个声明不适用、一个声明适用 |
| temporal_scope | not-applicable | not-applicable，但 schema 未声明 | UNRESOLVED | 缺少谓词语义定义 |

补充约束：

1. **缺失、显式 null、unknown、not-applicable 是四种不同状态。** 序列化必须保留状态标签；禁止全部压成 JSON `null`。
2. 对 qualifier，只有 Data Contract 中显式声明为身份限定字段的 schema key 参与比较；未声明 key、未知 key 或字段类型不符合 schema 时返回 `UNRESOLVED` / schema validation error，不得静默忽略。
3. qualifier 字段缺失表示“本候选未提供该限定信息”，不是“任意值均可”；因此缺失参与身份比较时不能产生 MATCH。
4. `NO_MATCH` 只表示不是同一个 identity tuple，不自动证明两者在现实世界互相矛盾；冲突由 R06 根据谓词、有效时间和命题内容判定。
5. 若 tuple 是 `UNRESOLVED`，即使其他字段全部相同也不得自动合并、创建覆盖版本或作为确定事实检索。

### 1.4.2 强制比较顺序

1. 验证 owner_scope 存在；不同 owner_scope 立即硬否决。
2. 验证 schema version 和字段状态编码；不支持的 schema/状态返回 UNRESOLVED。
3. 比较 memory_type 和 predicate 的规范标识；类型兼容规则必须等待 R04 明确，不得由相似度推断。
4. 比较 subject_ref；unknown/歧义永远不能产生 MATCH。
5. 比较 schema 声明的 identity qualifiers；缺失与显式 null 不等价。
6. 比较 temporal_scope；unknown 与 not-applicable 不可比。
7. 只有所有字段均 MATCH，才比较 canonical claim 内容并进入重复/修订/冲突分类。

任何阶段得到 UNRESOLVED 都停止自动身份合并；任何阶段得到硬 NO_MATCH 都停止同一身份路径。此顺序是为了先执行隔离和弃权规则，不表示后续字段可由前序字段“加权抵消”。

### 1.5 重复/新事实/更新/冲突判定

判定必须先比较结构化 identity tuple，再比较命题内容和有效时间；语义模型只能提出候选匹配，不得作最终身份裁决。

| 场景 | 必要条件 | 必须行为 |
|---|---|---|
| 完全重复 | owner、类型、subject、predicate、qualifiers、temporal scope 均一致，规范化命题相同 | 将新 Trace 关联既有 Candidate/Memory；返回既有身份；不创建新 Memory 或 Version |
| 同主题不同事实 | 任一决定含义的 predicate、qualifier、subject 或时间范围不同 | 保持独立 Candidate；不得因主题相同而合并 |
| 补充证据 | 命题及适用范围不变，仅增加来源、确认事件或证据元数据 | 追加来源/证据关联；不创建内容 Version，除非正式记忆可见内容改变 |
| 内容修订 | 同一逻辑事实范围，内容有明确修订依据，且不是同一有效时间内无法解释的互斥断言 | 保持 `memory_id`，创建新 `version_id`；旧版本不可变并保留来源 |
| 时间演进 | 同一主体/谓词在不重叠或有明确先后关系的有效时间范围内取值变化 | 按同一逻辑 Memory 的新版本或独立时间片表达；必须保留有效时间，不得误报为同时冲突 |
| 冲突 | 同一逻辑范围和重叠有效时间内，两个命题不能同时成立 | 保留双方候选/版本及来源；标记冲突；不得自动择一或静默覆盖 |
| 未决 | 必需身份字段缺失、实体解析不确定、规范化失败或证据不足 | 保持 Candidate/PENDING_REVIEW；禁止自动合并、创建覆盖版本或作为确定事实检索 |

如果无法证明是完全重复，默认行为是“不合并”。这一保守默认不得阻止系统保存原始 Trace 或继续进行其他不相关处理。

### 1.6 幂等语义

- Trace 接收使用调用方提供的幂等键；键的作用域、request hash 冲突处理由 R12 统一定义。
- 相同 owner scope、操作类型、幂等键和相同请求内容必须返回同一接收结果及同一 `trace_id`。
- 相同幂等键对应不同请求内容必须拒绝，不得覆盖原 Trace。
- 同一 Trace 被重复提取/处理时，Candidate 关联与巩固操作必须幂等；重复处理不得产生额外 Memory/Version。
- 两个不同 Trace 即使内容相同，也必须保留各自 Trace 身份；它们可以关联到同一 Candidate/Memory，不得伪造为同一个 Trace。
- 并发巩固同一事实时，最终唯一性必须由数据库约束和事务仲裁保证，不能只依赖应用层“先查再写”。具体事务与约束细节由 R12/R10 规定。

### 1.7 检索边界

- Candidate、未决候选和被拒绝候选不是正式记忆，不得混入默认正式记忆检索结果。
- Memory 的默认检索结果必须引用明确的当前/适用 Version；不得把不同版本拼成一个从未存在过的内容。
- 有冲突或身份未决的对象不得作为唯一、无条件确定事实返回。冲突的详细治理与解决规则由 R06 定义。
- 被删除、召回阻断或尚未完成事务提交的对象不因身份匹配而恢复可见；删除与事务门禁分别由 R07/R10 规范。

### 1.8 责任边界

- 模型/提取器：可提出 claims、候选匹配建议和解释；不得分配正式 `memory_id`、创建 Version、决定合并、解决冲突或修改治理状态。
- 确定性身份判定器：验证字段、规范化、执行上述判定表；无法判断时返回明确未决结果。
- 持久化层：通过事务和唯一约束保证身份与幂等不变量。
- 用户/授权治理入口：仅在明确授权流程中处理需要人工确认的身份歧义或冲突；用户确认其表达不自动证明外部事实为真。

## 2. R01 关闭条件与追踪

R01 只有在以下条件全部满足后才可进入独立审查并申请设计关闭：

1. 本节与 Execution Contracts、Scope and Acceptance、后续 Architecture/Security 规范不存在冲突。
2. 测试规格 `tests/specs/test_memory_identity.md` 中列出的必测反例全部有实现用例。
3. 身份规范化版本、唯一约束和并发巩固边界已由 R10/R12 交叉确认。
4. 版本与冲突边界已由 R06 交叉确认；类型字段已由 R04 交叉确认。
5. 独立审查者确认没有以语义相似或模型判断替代确定性身份规则。
6. 测试日志、环境、依赖版本和提交 SHA 可复核。

当前状态：**R01 OPEN**。本文件是规范草案，不证明实现、测试或独立审查已经完成。
