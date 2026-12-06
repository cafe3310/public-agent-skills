---
name: poteto
description: >
  衍生自 pstack 的软件工程复合技能套件（已剥离 Cursor 专有绑定）。支持通过 `poteto <分类> <名称>`、`poteto <名称>`
  或 `poteto mode <任务>` 显式调用，按需加载 `playbooks/<name>.md`（18 套执行剧本）与 `subskills/<name>/SKILL.md`
  （50 个专项工具与原子工程原则），覆盖代码拆解溯源、架构设计与并发对抗评审、破坏面脚本验证、TLA+ 状态图检验、
  注释与 AI 腔清理及过程决策留痕。选型引导见 `poteto-help`，完整清单见 `poteto-list`。
license: MIT
author: https://github.com/cursor/plugins/tree/main/pstack
depends_on_skill:
  - github/cafe3310/public-agent-skills -> agent-browser
depends_on_binary:
  - node
  - bun
  - gh
  - bash
---

# Skill: poteto

本技能是将上游 `cursor/plugins/pstack` 去宿主绑定后收敛而成的单一复合技能路由器。平时不将数十个子技能塞入全局上下文，仅在收到 `poteto` 指令时按路由规则读取目标文件执行。

若用户询问如何挑选工具或索要提示词模板，引导或转交 `poteto-help`；若用户希望浏览全部工具、规则与原则清单，引导或转交 `poteto-list`。

## 1. 调用语法与路由规则

解析用户输入的指令形态，按首个命中的规则读取对应文件并执行（以下相对路径均以本 `SKILL.md` 所在目录为基准）：

- `poteto <分类> <名称> [任务描述]`
  按第 3 节分类目录定位 `<名称>`：
  - 当 `<分类>` 为 `playbook` 时，读取 `playbooks/<名称>.md`。
  - 当 `<分类>` 为 `principle` 时，兼容是否带 `principle-` 前缀，统一读取 `subskills/principle-<去前缀名称>/SKILL.md`。
  - 当 `<分类>` 为 `understand`、`design`、`verify`、`craft`、`ops` 时，读取 `subskills/<名称>/SKILL.md`。
- `poteto <名称> [任务描述]`
  省略 `<分类>` 时直接按名称匹配：
  - 若 `<名称>` 为 `mode`，进入下方的总控剧本匹配模式。
  - 若 `playbooks/<名称>.md` 存在，读取该剧本执行。
  - 若 `subskills/<名称>/SKILL.md` 存在，读取该子技能执行。
  - 若 `subskills/principle-<名称>/SKILL.md` 存在，读取该原则指南并结合当前任务执行。
- `poteto mode <任务描述>` 或直接输入 `poteto <自然语言任务描述>`（未命中具体子项名称）
  进入总控剧本模式：从第 3.1 节的 18 个剧本中匹配最贴合当前任务的一个，读取对应的 `playbooks/<name>.md`，将其步骤作为当前任务的待办清单逐步推进，并在步骤触发时按需读取 `subskills/<name>/SKILL.md`。

未命名的兄弟子技能在未触发前不要提前批量读取，以节省主会话上下文。

## 2. 跨宿主执行契约与安全边界

上游文档面向特定编辑器编写，执行本套件内的任何剧本或子技能时，统一遵守以下运行时映射与全局安全边界：

- 模型继承规则
  不读取特定编辑器的模型规则文件，也不硬编码特定厂商模型名。所有主会话与派生的子代理默认继承当前会话的模型，仅在用户显式指定其他模型时按用户要求切换。
- 子代理与隔离工作区
  当剧本或子技能要求派生子代理时，使用当前宿主原生的子代理或并发编排工具（如 `invoke_subagent`、`swarm` 或 `Agent`）。派生编写代码的委派子代理时，将本目录绝对路径连同 [worker.md](references/worker.md) 与 [poteto-agent.md](references/poteto-agent.md) 的路径传入其初始提示词；派生并发写文件的多个候选代理（如 `arena`、`swarm`、`interrogate`）时，为每个代理分配独立的 `git worktree` 或宿主分支隔离工作区，避免共享状态相互覆盖。
- 界面与命令行真实表面验证
  涉及 Web 页面或 Electron 界面的复现与验证时，使用 `agent-browser` 技能或宿主内置的浏览器子代理；涉及 CLI、TUI 或服务端接口时，使用终端脚本、PTY 或真实 HTTP 请求验证。
- 高风险操作确认边界
  可逆的本地代码读取、局部编辑、原型试验与本地测试可直接推进，遇到可通过实验观察判定的技术分歧优先通过 `playbooks/prototype.md` 实跑验证而非空问。但任何删除、覆盖已有非临时文件、批量重命名、清理 worktree 或模拟器、回滚分支、创建或合并远端 PR、推送远端分支、对外发送消息等高风险或外部动作，必须先给出预览方案并取得用户明确确认后再执行。
- 沟通与文风优先级
  面向用户的回复语言、排版习惯与文档元数据规范，始终服从用户全局规则（默认使用平实克制的中文说明事实、证据、边界与下一步，每项结论标明是实测、推断还是猜测）。仅在审校英文文稿、英文提交记录或用户点名执行 `unslop` / `technical-writing` 时应用对应的英文句式规范。

## 3. 分类路由索引

### 3.1 `playbook`（执行剧本，位于 `playbooks/`）

- `investigation`（[investigation.md](playbooks/investigation.md)），只读调查任务，追踪源码与变更历史，输出带出处的机制说明或方案权衡。
- `bug-fix`（[bug-fix.md](playbooks/bug-fix.md)），先在真实运行入口复现缺陷，二分排查获取运行时根因证据，按先失败测试后最小修复的顺序提交。
- `perf-issue`（[perf-issue.md](playbooks/perf-issue.md)），采集基线剖析轨迹定位单点性能瓶颈，修改后对比实测数据。
- `hillclimb`（[hillclimb.md](playbooks/hillclimb.md)），锁定单一可量化指标与回归测试门禁，围绕假设循环开展单变量实验、记录决策日志，保留有效改进并回退无效尝试。
- `runtime-forensics`（[runtime-forensics.md](playbooks/runtime-forensics.md)），对运行中进程做现场插桩、堆快照或 CPU 采样，诊断泄漏、空转或卡顿根因。
- `trace-forensics`（[trace-forensics.md](playbooks/trace-forensics.md)），将已捕获的离线剖析产物导入可查询结构（如 SQLite）定位热点调用链与源码行。
- `feature`（[feature.md](playbooks/feature.md)），先定义领域数据结构与并发检查点，再委派实现并在真实运行表面验证。
- `refactoring`（[refactoring.md](playbooks/refactoring.md)），先用特征测试或快照锚定现有外部行为，先删冗余再做小步等价结构调整，以降低阅读负担为准绳。
- `prototype`（[prototype.md](playbooks/prototype.md)），在隔离临时目录内快速搭建一次性对比原型，用运行结果或截图辅助决策。
- `visual-parity`（[visual-parity.md](playbooks/visual-parity.md)），先建立组件全状态截图基线，逐组件迁移并通过像素级图像比对验证零差异。
- `multi-phase-plan`（[multi-phase-plan.md](playbooks/multi-phase-plan.md)），将跨阶段或堆叠 PR 的大改动拆解为带依赖图与逐项验证勾选项的计划文件，写完即停，等待人工确认后再进入实施。
- `autonomous-run`（[autonomous-run.md](playbooks/autonomous-run.md)），设定可自动检验的退出条件，按小步验证与日志留痕持续迭代直至达标。
- `pause-safely`（[pause-safely.md](playbooks/pause-safely.md)），在安全边界停下在途工作，保存清晰的本地 `wip:` 提交与恢复说明文件供后续接续。
- `eval`（[eval.md](playbooks/eval.md)），在脱敏隔离目录中采用盲测与独立裁判机制，评估技能或提示词改动的真实效果。
- `opening-a-pr`（[opening-a-pr.md](playbooks/opening-a-pr.md)），整理有序的小粒度提交与精简规范的 PR 正文（推远端与建 PR 前须经用户确认）。
- `babysit`（[babysit.md](playbooks/babysit.md)），配合 [watch-pr](scripts/watch-pr/watch-pr) 与 [bugbot-triage.md](references/bugbot-triage.md) 跟进 PR 的冲突汇报、评审线程甄别与 CI 状态直至可合入状态。
- `shipping`（[shipping.md](playbooks/shipping.md)），独立核验 PR 栈中每个补丁的实际运行表现，核对 `git patch-id` 后按自底向上顺序规划合入。
- `worktree-cleanup`（[worktree-cleanup.md](playbooks/worktree-cleanup.md)），调用只读脚本 [worktree-audit.sh](scripts/worktree-audit.sh) 盘点废弃的 Git worktree 与旧模拟器占用，输出预览清单供人工确认后清理。

### 3.2 `understand`（代码理解与意图对齐，位于 `subskills/`）

- `how`（[SKILL.md](subskills/how/SKILL.md)），派生只读子代理探索子系统架构、运行时流程与职责归属，生成适合快速上手的架构拆解。
- `why`（[SKILL.md](subskills/why/SKILL.md)），检索提交记录、PR 讨论与关联单据，查明某处代码形态或阈值的历史动机，区分原话引用与自身推断。
- `teach`（[SKILL.md](subskills/teach/SKILL.md)），串联 `how` 与 `why`，配合递进图表将子系统或改动平实讲透。
- `in-your-own-words`（[SKILL.md](subskills/in-your-own-words/SKILL.md)），动手前用自己的话复述对用户目标与待解决问题的理解。
- `sharpen`（[SKILL.md](subskills/sharpen/SKILL.md)），补充专业视角下的前置材料、方法与外部检验标准，输出深化后的提示词而不直接执行任务。
- `ketchup`（[SKILL.md](subskills/ketchup/SKILL.md)），用直白语言与轻量图示汇总自用户上一条消息以来的进展，列出所有待用户决策项及拍板所需事实。

### 3.3 `design`（架构设计与并发对抗评审，位于 `subskills/`）

- `architect`（[SKILL.md](subskills/architect/SKILL.md)），写跨模块边界的代码前先草拟两套类型签名与模块边界方案，择取状态归属唯一且调用方认知负担最低的一套。
- `arena`（[SKILL.md](subskills/arena/SKILL.md)），在隔离目录并发启动多个候选子代理解决同一问题，经评分选出底座并将其他候选的局部亮点手工融入。
- `swarm`（[SKILL.md](subskills/swarm/SKILL.md)），将覆盖检查、分片扫描或竞速探索分发给多个并行工作代理，回收核验后输出单份汇总报告。
- `interrogate`（[SKILL.md](subskills/interrogate/SKILL.md)），召集多个独立工作区的对抗评审代理尝试击穿当前 diff 或设计，仅保留经实跑命令证实的缺陷。
- `figure-it-out`（[SKILL.md](subskills/figure-it-out/SKILL.md)），当内置剧本均不适用时，在写代码前先设计一套分阶段、带假设循环与决策留痕的专属执行剧本。

### 3.4 `verify`（测试、风险证明与形式化验证，位于 `subskills/`）

- `blast-radius`（[SKILL.md](subskills/blast-radius/SKILL.md)），排查符号搜索之外的序列化、时序与上下游破坏风险，找出改动之所以安全的关键前提并编写脚本实跑求证。
- `tdd`（[SKILL.md](subskills/tdd/SKILL.md)），在用户要求或存在低成本本地测试路径时，严格执行先写失败测试再写最小修复的节奏。
- `benchmark-checklist`（[SKILL.md](subskills/benchmark-checklist/SKILL.md)），采信性能测量结果前逐项核查瓶颈限制器、参数配置、静默错误、重复运行稳定性与有效工作量。
- `statechart`（[SKILL.md](subskills/statechart/SKILL.md)），调用内置 [statechart](subskills/statechart/scripts/statechart) 脚本通过 TLC 检验 TLA+ 模型，生成面向评审者可读的 Mermaid 状态图并标出触发缺陷的最短路径。
- `create-verification-skill`（[SKILL.md](subskills/create-verification-skill/SKILL.md)），调研目标仓库的启动、驱动与取证方式，为项目生成本地端到端验证技能与功能地图并实跑验证。
- `maintain-verification-skill`（[SKILL.md](subskills/maintain-verification-skill/SKILL.md)），并发核对源码与项目本地验证技能的功能地图并重跑一次完整实操，修正文档或驱动脚本漂移。
- `create-formal-verification-skill`（[SKILL.md](subskills/create-formal-verification-skill/SKILL.md)），针对竞态、重试、状态机或解析器选用合适的模型检验或形式化工具证明核心不变量，沉淀为项目本地复查技能。
- `maintain-formal-verification-skill`（[SKILL.md](subskills/maintain-formal-verification-skill/SKILL.md)），在被验证代码变更后同步形式化模型并重跑检验，区分是验证模型过期还是代码引入了缺陷。

### 3.5 `craft`（代码规范、注释清理与技术写作，位于 `subskills/`）

- `typescript-best-practices`（[SKILL.md](subskills/typescript-best-practices/SKILL.md)），TypeScript 类型设计与编码规范（配套模式详见 [patterns.md](subskills/typescript-best-practices/references/patterns.md)）。
- `no-comments`（[SKILL.md](subskills/no-comments/SKILL.md)），使用 [comment-sicko.md](references/comment-sicko.md) 规则派生只读子代理审查冗余注释与检查抑制符，将隐含约束转化为类型或代码结构。
- `unslop`（[SKILL.md](subskills/unslop/SKILL.md)），对照细化的高频 AI 套话、破折号滥用、空洞抽象词与被动句式清单清洗文稿。
- `technical-writing`（[SKILL.md](subskills/technical-writing/SKILL.md)），结合 Diátaxis 结构、Google 开发者风格指南与简化技术英语（STE）撰写和审校技术文档、RFC、README 与提交记录。
- `bro`（[SKILL.md](subskills/bro/SKILL.md)），剥离专业行话，用直白口语重述上一条消息。

### 3.6 `ops`（过程留痕与仓库防呆，位于 `subskills/`）

- `show-me-your-work`（[SKILL.md](subskills/show-me-your-work/SKILL.md)），使用 [log.sh](subskills/show-me-your-work/scripts/log.sh) 将长任务中的关键决策、依据与实测结果追加记录到单行 TSV 文件，并在收尾时与会话记录交叉核对。
- `correct`（[SKILL.md](subskills/correct/SKILL.md)），归类仓库中代理反复出现的错误，按架构消除、类型约束、带修复提示的 Lint 规则、行为测试、文档说明的先后顺序在机制上阻断同类错误复发。

### 3.7 `principle`（24 条原子工程原则，位于 `subskills/principle-<name>/`）

进入 `poteto mode` 执行任务或点名调用某条原则时，若某条原则改变了设计或实现取舍，须先读取对应的 `subskills/principle-<name>/SKILL.md` 全文，并在汇报中点明其具体改变了哪项选择：

- `laziness-protocol`（[SKILL.md](subskills/principle-laziness-protocol/SKILL.md)），优先删除代码与最小改动，克制新增抽象层与参数透传。
- `foundational-thinking`（[SKILL.md](subskills/principle-foundational-thinking/SKILL.md)），写逻辑前先敲定核心数据结构、脚手架与业务功能的先后次序及并发共享边界。
- `redesign-from-first-principles`（[SKILL.md](subskills/principle-redesign-from-first-principles/SKILL.md)），融入新需求时按该需求自第一天就存在的方式重塑结构，不在旧假设上叠补丁。
- `attack-the-premise`（[SKILL.md](subskills/principle-attack-the-premise/SKILL.md)），当共享同一前提的两次修复连续撞上同一失败门禁时，先写出并直接测试该前提本身。
- `subtract-before-you-add`（[SKILL.md](subskills/principle-subtract-before-you-add/SKILL.md)），添加功能或重构前先移除死代码、重复校验与废弃引用。
- `minimize-reader-load`（[SKILL.md](subskills/principle-minimize-reader-load/SKILL.md)），压缩问题与答案之间的跳转层数与可变状态作用域，折叠单调用方包装函数。
- `outcome-oriented-execution`（[SKILL.md](subskills/principle-outcome-oriented-execution/SKILL.md)），分阶段迁移或重写时直接收敛向目标架构，不保留一次性过渡兼容代码。
- `experience-first`（[SKILL.md](subskills/principle-experience-first/SKILL.md)），权衡产品与范围时优先保障用户侧完整体验，少交粗糙半成品。
- `exhaust-the-design-space`（[SKILL.md](subskills/principle-exhaust-the-design-space/SKILL.md)），面对无先例的交互或架构选型时，先做 2 到 3 个竞争原型横向对比再定夺。
- `build-the-lever`（[SKILL.md](subskills/principle-build-the-lever/SKILL.md)），非琐碎的编辑、迁移、分析或检查优先编写可重跑的脚本、代码转换器或生成器。
- `model-the-domain`（[SKILL.md](subskills/principle-model-the-domain/SKILL.md)），将复杂分支与跨文件重复的状态假设编码进状态机、注册表或类型结构。
- `boundary-discipline`（[SKILL.md](subskills/principle-boundary-discipline/SKILL.md)），在系统边界（CLI、配置、网络、外部接口）集中完成解析校验，内部信任类型并保持核心逻辑纯函数化。
- `type-system-discipline`（[SKILL.md](subskills/principle-type-system-discipline/SKILL.md)），令非法状态在类型层面不可表示，为语义原语打品牌标记，穷尽分支检查。
- `make-operations-idempotent`（[SKILL.md](subskills/principle-make-operations-idempotent/SKILL.md)），令命令与生命周期步骤具备幂等性，在中断重试后收敛到同一终态。
- `migrate-callers-then-delete-legacy-apis`（[SKILL.md](subskills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md)），引入新内部接口时在同一批次完成调用方迁移与旧接口删除。
- `separate-before-serializing-shared-state`（[SKILL.md](subskills/principle-separate-before-serializing-shared-state/SKILL.md)），并发冲突时优先消除状态共享，仅在业务确实要求单一写者时才做串行化。
- `prove-it-works`（[SKILL.md](subskills/principle-prove-it-works/SKILL.md)），宣称完成前必须在真实运行产物上验证行为，不以编译通过或自述代替实证。
- `fix-root-causes`（[SKILL.md](subskills/principle-fix-root-causes/SKILL.md)），顺着症状追踪至系统首次出错处修复根因，不为非法状态加掩盖式判断。
- `sequence-verifiable-units`（[SKILL.md](subskills/principle-sequence-verifiable-units/SKILL.md)），将大改动拆分为每步均可独立验证的小单元并按序组织提交。
- `test-behavior-not-implementation`（[SKILL.md](subskills/principle-test-behavior-not-implementation/SKILL.md)），测试只断言外部用户可观测的行为，不耦合内部实现细节。
- `explain-the-number`（[SKILL.md](subskills/principle-explain-the-number/SKILL.md)），采信任何测量数字前先查明瓶颈限制器，排除测偏或工作未真实发生的假象。
- `guard-the-context-window`（[SKILL.md](subskills/principle-guard-the-context-window/SKILL.md)），将大文件、海量日志与分片扫描下放给子代理，主会话只保留提炼后的结论。
- `never-block-on-the-human`（[SKILL.md](subskills/principle-never-block-on-the-human/SKILL.md)），对可逆的本地实现细节直接拍板推进并说明理由，将提问保留给不可逆操作与真实产品偏好分歧。
- `encode-lessons-in-structure`（[SKILL.md](subskills/principle-encode-lessons-in-structure/SKILL.md)），遇到重复指令或同类纠偏时，将其固化为 Lint、类型、运行时断言或脚本，而非继续叠加文档。
