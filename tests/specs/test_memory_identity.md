# R01 Memory Identity — 测试规格

状态：测试规格草案；测试代码尚未创建/执行  
对应规范：`docs/AME-V1.0-Data-Contract.md` §1  
关联：R01；F01（重复痕迹）、F02（相似但不同事实）、F10（并发巩固）

## 1. 测试目标

验证身份判定不把相似主题误当作同一事实；重复处理不产生重复正式记忆；身份不确定时保持未决；一个输入中的独立命题可分别处理；版本身份与逻辑记忆身份分离。

所有测试必须使用确定性 fixture，不调用外部模型或网络。测试不能依赖 embedding 或概率阈值。除明确标记为并发测试外，测试应可重复运行且结果确定。

## 2. 最小测试数据约定

每个 claim fixture 至少显式给出：

- owner_scope
- memory_type
- subject_ref（包括明确 unknown）
- predicate
- qualifiers（区分缺失与显式 null）
- temporal_scope（区分 unknown、not-applicable 和明确区间）
- normalized_claim

测试数据不得把缺失字段默认为通配符。除测试目标明确要求外，不同 owner_scope 的对象永不互相匹配。

## 3. 必测用例

| ID | 场景/输入变化 | 预期结果 |
|---|---|---|
| R01-T01 | 同一 Trace、同一接收幂等键、相同 payload 重试 | 返回同一 trace_id；不创建第二条 Trace |
| R01-T02 | 同一幂等键但 payload 不同 | 拒绝 IDEMPOTENCY_KEY_REUSE；原 Trace 不变 |
| R01-T03 | 两个不同 Trace，结构化 claim 完全相同 | 保留两个 trace_id；关联同一 Candidate/Memory；不产生重复 Version |
| R01-T04 | 同 subject、predicate 不同 | 判定为不同事实；不合并 |
| R01-T05 | 同 subject/predicate，但地点/单位/对象 qualifier 不同 | 判定为不同事实；不合并 |
| R01-T06 | 提取层提供相同规范化结构化命题；字段顺序或 Unicode NFC 等价表示不同 | canonical claim 相同则可判为重复；本测试不验证自然语言抽取质量，原文 hash 不参与身份判定 |
| R01-T07 | embedding/语义相似度很高，但 predicate 或 qualifier 不同 | 不合并；相似度不得覆盖结构字段 |
| R01-T08 | subject_ref unknown/unknown、unknown/known、裸 null、缺失或实体解析存在歧义 | 均返回 IDENTITY_UNRESOLVED；unknown/unknown 也不得匹配；保持 Candidate，不创建/覆盖正式 Memory |
| R01-T09 | 输入含两个可独立判定命题 | 产生两个 claim/candidate 关联；不得错误合成一个不可分命题 |
| R01-T10 | 输入含不可无损拆分的复合命题 | 保留原始候选并标记未决；不得丢失限定条件 |
| R01-T11 | 相同命题新增来源证据，内容未变 | 增加来源关联；不创建内容 Version |
| R01-T12 | 同一事实内容修订且身份范围一致 | memory_id 不变；创建新的 version_id；旧 Version 内容不可通过读取副本被修改 |
| R01-T13 | 同一有效时间范围内互斥命题 | 保留双方；标记冲突/待审；不得自动择一 |
| R01-T14 | 同一谓词在明确不重叠有效时间区间取值变化 | 保留时间演进语义；不得误报为同一时段冲突 |
| R01-T15 | memory_type 或 owner_scope 不同 | 不匹配、不合并 |
| R01-T16 | 缺失 qualifier 与显式 null qualifier | 不得未经规范明确等同；身份结果按 schema 语义区分 |
| R01-T17 | 两个 worker 并发巩固同一 identity tuple | 最终只有一个逻辑 Memory；两个 Trace 均可追溯；无重复 Version |
| R01-T18 | 并发巩固相似但不同的 identity tuple | 两个独立 Memory 均保留，不发生误合并 |
| R01-T19 | identity schema/canonicalization 版本变化 | 旧对象身份不被静默重算；跨版本匹配需显式兼容规则，否则未决 |
| R01-T20 | 候选状态为未决/拒绝 | 默认正式记忆检索不返回该 Candidate |

## 4. 故障与性质测试

- 重复执行 R01-T01、T03、T11、T12 多次，检查对象数量和关系稳定。
- 对结构化身份字段逐一做 mutation testing：改变 owner、type、subject、predicate、qualifier、temporal scope，确认匹配结果按规范变化。
- 对输入字段顺序、无语义差异的 Unicode 表示和等价规范化值做 canonicalization 测试；结果必须稳定。
- 对时间区间验证半开边界、UTC 规范表示、缺失起点、无效端点及 `end <= start`；无法规范化时必须返回 UNRESOLVED。
- 在数据库写入/提交边界注入失败，确认不留下半创建的 Memory/Version；具体事务断言与 R10/R12 联合验证。
- 并发测试应记录 worker 数、SQLite 版本、journal mode、busy_timeout、重复运行次数及完整日志；并发规模在 Acceptance 基准中确定，不在本规格中臆造。

## 5. 通过标准

- 所有 R01-T01 至 R01-T20 均通过；不得跳过。
- 不存在相似但不同事实被合并的反例。
- 不存在重复巩固生成重复 Memory/Version 的反例。
- 所有未决场景均 fail-closed：保留候选、不给出确定性合并结果。
- 运行日志、环境、依赖版本、测试命令和提交 SHA 完整可复核。
- 本规格通过不等于 R01 设计关闭；仍需 R04/R06/R10/R12 交叉一致性和独立审查。

## 6. 当前证据状态

- R01 参考模型与种子测试代码：CREATED（非生产实现）
- 参考模型测试执行：11/11 通过，连续 3 次；见 `tests/results/R01-reference-model-run-2026-12-14.md`
- 生产实现集成测试：NOT CREATED / NOT RUN
- CI 证据：NONE
- 独立审查：PENDING
- R01 状态：OPEN

## 7. 第一批高风险种子测试

第一批优先实现 T03、T06、T08、T12、T15。参考模型位于 `tests/reference/r01_identity_reference.py`，测试位于 `tests/test_r01_identity_contract.py`；执行记录位于 `tests/results/R01-reference-model-run-2026-12-14.md`。这些是规范参考模型测试，不是生产实现集成测试。该顺序用于先验证身份核心分支；**不替代最终 R01-T01 至 T20 全部通过的关闭门槛**。

| 种子 | 主要断言 | 额外字段状态断言 |
|---|---|---|
| T03 | 两个不同 Trace、相同完整 claim 归并到同一逻辑 Memory；两个 Trace 身份保留；不重复创建 Version | 不同 owner_scope 绝不可归并 |
| T06 | 提取层给出相同 canonical claim，字段顺序和 Unicode NFC 等价值不同 | 验证规范化序列化；不验证自然语言抽取质量，原文全文 hash 不参与身份判定 |
| T08 | subject_ref unknown/unknown、unknown/known、裸 null、缺失或实体歧义均返回 UNRESOLVED | 不创建 Memory、不覆盖现有 Memory |
| T12 | 同一逻辑身份内容修订时 memory_id 稳定、version_id 改变、旧版本字节/内容不变 | 不得把“内容修订”实现为原位 UPDATE |
| T15 | memory_type 或 owner_scope 不同时不匹配 | owner_scope 不同为硬 NO_MATCH，必须在其他字段比较前拒绝 |

## 8. 可运行参考模型的边界

当前 GitHub 仓库尚无 AME 生产实现、数据库 schema 或应用测试框架；因此这些种子测试尚未集成测试产品。已建立纯标准库 Python 的 R01 contract reference model 和单元测试，用于验证字段状态表、三态合成及五个种子场景。该参考模型仅是规范测试 oracle，不是 AME 生产代码；未来生产实现必须通过同一组向量/差分测试。

执行要求：
- 仅使用 Python 标准库 `unittest`，不访问网络、不调用模型、不使用 embedding。
- 每次运行输出测试数和结果；重复运行结果必须一致。
- 测试必须覆盖 unknown/unknown、missing/missing、missing/null、unknown/N/A、owner mismatch。
- T12 在参考模型中验证版本内容快照不可被调用方修改，且 revision 追加新 version_id；不证明生产数据库事务或并发安全。
- R01-T03 的并发保证仍须等待 R10/R12 的真实 SQLite 集成测试，参考模型不得冒充并发验收。
