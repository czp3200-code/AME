# AME — Adaptive Memory Engine

AME 是独立的记忆生命周期管理引擎。V1.0 的目标不是扩大功能，而是以最小、可靠、可审计的机制，正确管理记忆从痕迹、触发、巩固、检索到遗忘和删除的完整生命周期。

## 当前工程状态

- 产品：AME（Adaptive Memory Engine）
- 唯一主仓库：`czp3200-code/AME`
- 主分支：`main`
- 当前阶段：V1.0 编码前设计整改与冻结
- 当前原则：先解决正确性、安全性、隐私、删除和恢复问题；不增加非必要功能
- 本仓库是 AME 的唯一工程事实来源

## 核心文档

- [设计审计报告](docs/AME-Design-Audit-Report.md)：审计范围、结论、P0 风险和验收条件。
- [P0 整改方案](docs/AME-V1.0-P0-Remediation-Plan.md)：整改顺序、规则和关闭标准。
- [工程原则](docs/AME-Engineering-Principles.md)：项目范围、权限边界和协作红线。
- [V1.0 范围与验收基线](docs/AME-V1.0-Scope-and-Acceptance.md)：架构边界、明确不做事项、故障测试和验收门槛。
- [V1.0 设计复审补充与整改追踪](docs/AME-V1.0-Design-Review-Addendum-2026-12-14.md)：本轮复审发现、P0 契约缺口、对象链、删除/恢复不变量及整改追踪模板。
- [V1.0 P0 可执行设计契约](docs/AME-V1.0-P0-Execution-Contracts.md)：对象身份、冲突版本、删除/恢复原子边界、模型校验、SQLite 并发/幂等/迁移及 R01–R12 状态追踪。
- [V1.0 Data Contract（R01）](docs/AME-V1.0-Data-Contract.md)：记忆身份、事实粒度、重复/更新/冲突判定、幂等和检索边界（当前仅完成 R01 规范）。
- [R01 Memory Identity 测试规格](tests/specs/test_memory_identity.md)：F01/F02/F10 对应的确定性测试用例与关闭证据要求。
- [R01 交叉接口矩阵](docs/AME-V1.0-R01-Interface-Matrix.md)：R01 与 R04/R06/R10/R12 的具体契约依赖和未决项。
- [R01 参考模型与种子测试](tests/test_r01_identity_contract.py)：11 项纯标准库确定性测试，连续运行 3 次通过；仅验证契约参考模型，不代表生产实现验收。
- [R01 参考模型运行记录](tests/results/R01-reference-model-run-2026-12-14.md)：测试环境、精确源码 blob SHA、执行结果和生产集成限制。
- [R01 × R10 × R12 SQLite 并发巩固契约补充](docs/AME-V1.0-R01-SQLite-Concurrent-Consolidation-Contract.md)：明确字段状态编码、数据库身份唯一性、并发竞争方 Trace 关联和真实 SQLite 集成验收规格；仅为设计草案，不代表实现或测试完成。
- [V1.0 P0 机器可读关闭清单](docs/AME-V1.0-P0-Closure-Checklist.yaml)：R01–R12 状态、前置条件、责任角色、规范/测试证据目标、反例和关闭门槛。

## 核心理念

> 第一次接触，留下痕迹；再次触发，判断价值；值得保留，形成记忆；失去价值，允许遗忘。

“第二次触发”是默认巩固线索，不是唯一入口。显式记忆请求或高价值单次事件可以进入候选流程，但仍必须经过隐私、可信度和治理规则检查。

## 重要状态声明

这些文档建立的是设计审计基线和整改要求，不代表代码已经实现，也不代表测试或 V1.0 验收已经通过。任何完成声明都必须有对应源码、测试结果和可复核证据。
