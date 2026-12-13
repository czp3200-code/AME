# R01 交叉接口矩阵（R04 / R06 / R10 / R12）

状态：接口审查工作稿；相关 R 项尚未完成，矩阵不代表其规范已冻结。  
目的：把 R01 的身份不变量映射到依赖规范的明确决策点，避免只做文档概括性对读。

| R01 依赖项 | 必须明确的判定规则 / 接口契约 | 责任文档 | 当前已知基线 | 未决项 / 关闭前置 |
|---|---|---|---|---|
| memory_type 兼容与转换 | 类型相同才可直接匹配；类型转换不得隐式执行。若治理流程批准类型转换，必须明确是同一 memory_id 的受控版本迁移，还是新 memory_id；不得由模型自行转换 | R04 Data Contract | R01 仅规定类型语义不兼容时不自动匹配 | R04 尚未定义枚举、兼容矩阵和转换权限；R01 不得自行假设类型兼容 |
| Version 不可变与清理 | Version 内容/身份不可原位修改；不可变不等于永久不可删除。是否清理旧版本必须受保留、删除、来源和审计策略约束；supersedes 不自动授权物理删除 | R06 Data Contract + R07 Security | Execution Contracts 已要求版本不可变、supersedes 有向 | R06 需明确历史可见性、删除/保留边界及版本引用完整性 |
| 查重与写入原子性 | 身份查询、并发仲裁、Memory/Version 创建及 Trace 关联必须处于同一写事务或等效唯一约束仲裁范围；不得先查后写分离提交 | R10 Architecture/Data Contract | Execution Contracts 规定正式巩固事务包含 Memory/Version、来源关系、关系、状态、索引任务和审计 | R10 需定义事务具体 SQL 边界、失败回滚和检索可见门禁 |
| 数据库唯一性 | trace_id、candidate_id、memory_id、version_id 各自 UNIQUE/PK；identity tuple 的并发唯一性须由持久化约束/仲裁保证；不能仅靠应用层预查 | R12 Data Contract | Execution Contracts 要求关键唯一性由数据库约束保证 | R12 尚未给出实际 schema/约束 DDL；identity tuple 中 UNRESOLVED 记录不得参与“同一身份”唯一键合并 |
| 迁移身份稳定性 | schema migration 必须保留既有四类 ID、owner_scope、identity schema version 和 canonical bytes/hash；不得重新生成 ID 或静默重算身份；变更规范化算法需显式迁移映射与回滚保护 | R12 Data Contract | Execution Contracts 仅要求 schema 版本与迁移测试 | R12 需定义迁移前后 ID 不变量、canonicalization compatibility matrix 和失败恢复 |
| 字段状态三态语义 | owner mismatch=硬 NO_MATCH；unknown subject=UNRESOLVED（包括 unknown/unknown）；qualifier missing≠explicit null；temporal unknown 与 N/A=UNRESOLVED | R01 Data Contract；R04/R12 实现字段编码 | 本次 R01 增补字段状态判定表 | R04/R12 必须使用同一状态枚举和持久化表示，禁止把 missing/unknown/N/A 折叠为 SQL NULL |
| 并发重复与不同事实 | 同 identity tuple 并发写最终只建立一个逻辑身份；不同 tuple 不因共享主题/实体而冲突；UNRESOLVED 不自动并入已有身份 | R10 + R12 + R01 tests | 当前测试规格 T03/T17/T18 有目标用例 | 无生产实现/数据库 schema，尚不能执行集成并发验证 |
| 时间字段表示 | interval 必须使用规范 UTC 时间端点和半开区间；无效/非 UTC/逆序区间必须 UNRESOLVED；逻辑时钟与 TTL 的业务含义由 R11 定义 | R01 Data Contract + R11 Architecture/Data Contract | R01 参考模型拒绝缺失起点、非 UTC 和 end≤start | R11 仍需明确数据库时间类型、精度、时钟回拨与迁移兼容 |

## 交叉接口的最低验收问题

### R01 × R04
- 类型枚举是否封闭且有版本？
- 是否允许 Fact/Preference/Event 等类型转换？谁有权批准？
- 转换是否创建新 Version？什么情况下必须创建新 Memory？
- 未识别类型是否 fail-closed？

### R01 × R06
- supersedes 是否只建立历史关系，还是会改变默认检索可见性？不得由关系本身隐式删除旧版本。
- 旧 Version 的不可变性是否与保留/删除策略明确区分？
- 冲突关系是否基于有效时间重叠和命题互斥，而不是 identity tuple 差异本身？

### R01 × R10
- 查重和巩固是否同一事务/仲裁边界？
- 两个 worker 同时查无记录时，唯一约束冲突后的 loser 是否重新读取 winner 并关联自己的 Trace？
- 提交失败是否会留下孤立 Memory、Version 或来源关系？
- 索引未就绪时是否始终不可检索？

### R01 × R12
- 四种 ID 是否有数据库唯一约束？
- identity tuple canonicalization version 是否持久化？
- migration 是否保持所有现有 ID 不变？
- 旧版本 canonicalization 无法无损转换时是否进入 UNRESOLVED，而不是自动归并？

## 当前结论

- R01 字段状态语义已形成明确候选规则。
- R04/R06/R10/R12 的接口问题已具体化，但尚未由各自正式规范解决。
- R01 仍为 OPEN；不得把矩阵存在视为交叉审查通过。
