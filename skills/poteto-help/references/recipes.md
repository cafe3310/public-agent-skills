# 常用提示词模板（按需替换尖括号内容）

## 代码理解与定位

- `poteto in-your-own-words 阅读 <路径或讨论>，用平实的话复述核心问题和目标，先不要改代码。`
- `poteto sharpen <准备发送的原始提示词>`
- `poteto playbook investigation 排查为什么会出现 <症状>，列出已确认事实、数据来源与最可能的假设，暂不修改代码。`
- `poteto how <子系统或目录>，梳理模块边界与运行时主流程；再用 poteto why 查清最近几次改动的原因。`
- `poteto teach 结合机制和历史记录，用图示向我讲清楚为什么这里采用当前实现而不是 <替代方案>。`

## 缺陷修复、新功能与重构

- `poteto bug-fix <缺陷现象>。先在真实入口复现，拿到根因证据后再修复并重跑验证。`
- `poteto bug-fix 先复现 <缺陷>；如果有低成本本地测试路径，配合 poteto tdd 先写失败测试，再修复并验证通过。`
- `poteto feature 新增 <目标行为>，保持现有的 <基线输出> 完全不变，两项都实跑验证。`
- `poteto refactoring 将 <代码范围> 收拢到单一模块，保持外部行为完全不变。先锚定现有输出基线，重构后证明输出一致。`
- `poteto perf-issue <操作> 在 <样本> 上耗时 <数值>，采集剖析轨迹定位真实瓶颈，修复后给出前后实测对比。`
- `poteto hillclimb 针对 <指标> 做迭代优化，目标是相比基线提升 <幅度> 且回归测试全绿，每轮记录决策日志。`

## 设计、评审与验证

- `poteto prototype 为 <需求> 做两个隔离小原型并截图对比，帮我定方案，暂不改正式代码。`
- `poteto architect 我们需要实现 <跨模块特性>，先草拟类型签名与模块边界方案，开放问题用原型实测回答，写完方案等我确认。`
- `poteto multi-phase-plan 将 <大型迁移或改动> 拆成可逐个验证的小阶段计划与依赖图，写完计划即停，等我确认后再实施。`
- `poteto interrogate 对当前分支 diff 做对抗式挑刺审查，只保留实跑证实的缺陷，暂不直接改代码。`
- `poteto blast-radius 检查当前小改动在符号搜索之外可能破坏哪些上下游契约，找出安全前提并写脚本实跑求证。`
- `poteto statechart 为 <模块或状态流转> 建立 TLA+ 模型并生成 Mermaid 状态图，标出所有违反不变量的最短路径。`
- `poteto create-formal-verification-skill 证明 <模块> 在并发重试或乱序下始终满足 <不变量>，沉淀为项目本地复查技能。`
- `poteto swarm 并行检查 <目录> 下每个子包的校验脚本，每个子包一个工作代理，最后汇总为一份报告。`

## 整理、留痕与维护

- `poteto no-comments 审查当前分支改动中的冗余注释与 lint 抑制符，能用类型或结构表达的约束不要留注释。`
- `poteto unslop 清理这篇英文文档中的 AI 套话与冗长句式。`
- `poteto show-me-your-work 为接下来的长任务维护一份 decisions.tsv 决策轨迹供我事后审阅。`
- `poteto ketchup 汇总从我上一条消息到现在的所有进展，列出需要我拍板的事项。`
- `poteto correct 分析最近提交记录里代理反复犯的同类错误，优先从架构、类型或 lint 层面在机制上堵住。`
- `poteto worktree-cleanup 先只读扫描当前仓库所有的 git worktree 占用与合并状态，给我预览清单确认后再清理。`
