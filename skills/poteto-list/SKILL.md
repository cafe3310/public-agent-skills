---
name: poteto-list
description: >
  完整列出或按分类检索 poteto 套件中的所有工具（专项子技能、内置执行剧本、配套运行脚本）、
  跨宿主运行规则与 24 条原子工程原则指南，并附带本地文件链接与上游裁剪对照，方便用户随时查阅。
license: MIT
author: github/cafe3310
depends_on_skill:
  - github/cafe3310/public-agent-skills -> poteto
depends_on_binary: []
---

# Skill: poteto-list

本技能用于在对话中清晰展示 `poteto` 套件（位于兄弟目录 `../poteto/`）的功能全景、调用语法、执行规则与工程原则目录。

执行方式：
- 当用户调用 `poteto-list` 且未附加过滤词时，按下方结构完整输出 `poteto` 的调用方式、全部功能分类清单、执行规则与 24 条工程原则，并将各条目指向当前环境中 `../poteto/` 下的真实绝对路径文件链接（`file://` 协议），方便用户点击阅读源码。
- 当用户附加过滤词（例如 `poteto-list verify`、`poteto-list playbook`、`poteto-list principle`、`poteto-list 规则`）时，仅输出匹配的分类或章节。
- 本技能为纯查阅技能，不修改任何代码或配置。若用户希望针对具体问题获取选型建议与提示词草稿，可在末尾提示配合 `poteto-help` 使用。

## 1. 调用语法与关联技能速查

- `poteto <分类> <名称> [任务]` 或简写 `poteto <名称> [任务]`，精确加载并执行某一个剧本、专项子技能或原则。
- `poteto mode <任务>`（或直接 `poteto <任务描述>`），总控模式，自动从 18 个内置剧本中匹配步骤并按需调度子技能与原则。
- `poteto-help [问题]`，交互式选型顾问，帮用户判断该用哪个工具并生成可直接发送的提示词。
- `poteto-list [分类]`，查阅本全景清单。

## 2. 执行规则与跨宿主运行边界（摘自 `../poteto/SKILL.md`）

- 模型继承：不绑定编辑器私有模型配置，所有主会话与子代理默认继承当前会话模型，仅在用户显式要求时切换。
- 子代理与状态隔离：委派代码任务时加载 `../poteto/references/worker.md` 与 `../poteto/references/poteto-agent.md`；多路并发写文件（`arena`、`swarm`、`interrogate`）时，每个子代理使用独立的 `git worktree` 或宿主分支隔离工作区。
- 真实表面验证：Web 与桌面端界面验证调用 `agent-browser` 或宿主浏览器代理；CLI 与服务端验证调用终端脚本、PTY 或真实请求。
- 高风险确认门禁：可逆的本地探索、原型试验与代码编辑直接推进；涉及删除文件、清理 worktree 或模拟器、覆盖非临时配置、回滚分支、推送远端、创建或合并远端 PR、对外发消息等高风险操作，必须先输出预览方案并获用户确认。
- 沟通风格：默认遵守用户全局中文平实克制规范，每项结论注明实测、推断或猜测；英文句式规则仅在审校英文文稿或点名调用 `unslop` / `technical-writing` 时启用。

## 3. 内置执行剧本（分类名 `playbook`，共 18 个，位于 `../poteto/playbooks/`）

- `investigation`（`playbooks/investigation.md`），只读代码与历史调查，输出带出处的机制解析或取舍建议。
- `bug-fix`（`playbooks/bug-fix.md`），先在真实运行入口复现缺陷，二分排查获取运行时根因证据，按先失败测试后最小修复提交。
- `perf-issue`（`playbooks/perf-issue.md`），针对单次性能问题采集基线剖析轨迹，按成本从低到高定位优化并对比实测指标。
- `hillclimb`（`playbooks/hillclimb.md`），锁定单一量化指标与回归门禁，单变量循环提出假设、实测比对、记录决策日志并择优提交。
- `runtime-forensics`（`playbooks/runtime-forensics.md`），对运行中进程做现场采样、堆快照或插桩，诊断内存泄漏、CPU 空转或界面卡顿。
- `trace-forensics`（`playbooks/trace-forensics.md`），将离线剖析文件（如 `cpuprofile`、trace、spindump、堆快照）转为可查询结构定位热点源码。
- `feature`（`playbooks/feature.md`），先定义领域数据结构与并发检查点，再委派实现并在真实运行表面验证。
- `refactoring`（`playbooks/refactoring.md`），先用特征测试或快照锚定现有外部行为，先删死代码再做等价结构重塑，降低阅读负担。
- `prototype`（`playbooks/prototype.md`），在隔离临时目录快速搭建一次性对比原型，用观察和实测替代空谈决策。
- `visual-parity`（`playbooks/visual-parity.md`），先建全状态截图基线，逐组件迁移并通过图像像素级 diff 验证零偏差。
- `multi-phase-plan`（`playbooks/multi-phase-plan.md`），拆解跨阶段或堆叠 PR 的大改动计划、依赖图与验证勾选项，写完即停等待确认。
- `autonomous-run`（`playbooks/autonomous-run.md`），围绕可自动判定的退出条件小步验证、留痕推进直至达标。
- `pause-safely`（`playbooks/pause-safely.md`），在原子边界安全挂起在途工作，生成本地 `wip:` 提交与恢复说明文件。
- `eval`（`playbooks/eval.md`），在脱敏隔离目录中盲测并由独立裁判评估技能或提示词改动的真实表现。
- `opening-a-pr`（`playbooks/opening-a-pr.md`），整理小粒度有序提交与 40 行以内的精简 PR 说明（远端推送与建单前须获确认）。
- `babysit`（`playbooks/babysit.md`），配合 `scripts/watch-pr/watch-pr` 与 `references/bugbot-triage.md` 跟进 PR 冲突汇报、审查评论甄别与 CI 状态。
- `shipping`（`playbooks/shipping.md`），独立核验 PR 栈中各补丁的真实表现，核对 `git patch-id` 后按自底向上顺序规划合入。
- `worktree-cleanup`（`playbooks/worktree-cleanup.md`），调用只读脚本 `scripts/worktree-audit.sh` 审计 Git worktree 与旧模拟器空间占用，经人工确认后清理。

## 4. 专项子技能工具（共 26 个，位于 `../poteto/subskills/`）

### 4.1 代码理解与意图对齐（分类名 `understand`，6 个）

- `how`（`subskills/how/SKILL.md`），派生只读子代理拆解子系统架构、运行时控制流与模块职责归属。
- `why`（`subskills/why/SKILL.md`），检索提交历史、PR 讨论与关联记录，查明设计成因并区分原话引用与推断。
- `teach`（`subskills/teach/SKILL.md`），串联 `how` 与 `why`，用平实语言配合递进图表讲透子系统或变更。
- `in-your-own-words`（`subskills/in-your-own-words/SKILL.md`），动手前用自己的话复述对用户目标与问题边界的理解。
- `sharpen`（`subskills/sharpen/SKILL.md`），补齐专业视角的前置材料、工具方法与外部验证标准，重写深化提示词而不直接执行。
- `ketchup`（`subskills/ketchup/SKILL.md`），用直白语言与小图示汇总自用户上一条消息以来的变动及所有待用户决策项。

### 4.2 架构设计与并发对抗评审（分类名 `design`，5 个）

- `architect`（`subskills/architect/SKILL.md`），跨函数或模块边界编码前先草拟两套类型签名与边界形态，择取单写者且低认知负担方案。
- `arena`（`subskills/arena/SKILL.md`），并发启动多个独立候选实现同一目标，评分选出底座并手工融入其余候选亮点。
- `swarm`（`subskills/swarm/SKILL.md`），将分片检查、覆盖矩阵或竞速探索分发给多个并行工作代理，回收汇总为一份报告。
- `interrogate`（`subskills/interrogate/SKILL.md`），多路对抗评审代理在隔离工作区尝试击穿当前 diff 或设计，仅保留实跑证实的缺陷。
- `figure-it-out`（`subskills/figure-it-out/SKILL.md`），当内置剧本均不适用时，在写代码前定制分阶段、带假设循环与决策留痕的专属剧本。

### 4.3 测试、风险证明与形式化验证（分类名 `verify`，8 个）

- `blast-radius`（`subskills/blast-radius/SKILL.md`），顺着序列化格式、异步时序与上下游契约排查 grep 盲区，找出安全前提并写脚本实跑证明。
- `tdd`（`subskills/tdd/SKILL.md`），在存在低成本本地测试路径时严格先写失败测试再写最小修复。
- `benchmark-checklist`（`subskills/benchmark-checklist/SKILL.md`），采信或汇报性能数字前逐项核查限制器、参数、静默报错、重复方差与真实工作量。
- `statechart`（`subskills/statechart/SKILL.md`），通过内置 `scripts/statechart` 调用 TLC 检验 TLA+ 模型，绘制 Mermaid 状态图并给出违反规则的最短路径。
- `create-verification-skill`（`subskills/create-verification-skill/SKILL.md`），为项目生成本地端到端应用驱动验证技能与功能地图并实跑验证。
- `maintain-verification-skill`（`subskills/maintain-verification-skill/SKILL.md`），并发比对源码与功能地图并执行一次真实会话，修正验证技能漂移。
- `create-formal-verification-skill`（`subskills/create-formal-verification-skill/SKILL.md`），针对并发竞态、重试、状态机或解析器建立形式化验证与项目本地复查技能。
- `maintain-formal-verification-skill`（`subskills/maintain-formal-verification-skill/SKILL.md`），被验证代码变更后同步形式化模型并重跑，区分验证漂移与真实代码缺陷。

### 4.4 代码规范、注释清理与技术写作（分类名 `craft`，5 个）

- `typescript-best-practices`（`subskills/typescript-best-practices/SKILL.md`），TypeScript 类型约束与推荐编码模式（含 `references/patterns.md`）。
- `no-comments`（`subskills/no-comments/SKILL.md`），加载 `references/comment-sicko.md` 清理冗余注释与可疑抑制符，将隐含约束编码进类型或结构。
- `unslop`（`subskills/unslop/SKILL.md`），对照高频 AI 词汇、破折号滥用、空洞隐喻与被动语态清单清洗文本。
- `technical-writing`（`subskills/technical-writing/SKILL.md`），按 Diátaxis 结构、Google 开发者风格与简化技术英语（STE）撰写和审校技术文档。
- `bro`（`subskills/bro/SKILL.md`），去掉专业术语，用直白口语重述上一条消息。

### 4.5 过程留痕与仓库防呆（分类名 `ops`，2 个）

- `show-me-your-work`（`subskills/show-me-your-work/SKILL.md`），配合 `scripts/log.sh` 将长任务决策、依据与结果追加写入 `decisions.tsv` 并在收尾时审计。
- `correct`（`subskills/correct/SKILL.md`），提炼仓库内代理反复出现的同类错误，按架构、类型、Lint、测试、文档的优先序在机制上根除。

## 5. 原子工程原则指南（分类名 `principle`，共 24 个，位于 `../poteto/subskills/principle-<name>/`）

- `laziness-protocol`，倾向删除代码与最小改动，克制新增抽象层。
- `foundational-thinking`，写逻辑前先敲定核心数据结构、脚手架与业务先后次序及并发共享状态。
- `redesign-from-first-principles`，合入新需求时按该需求自始就存在的方式重塑设计，不打外挂补丁。
- `attack-the-premise`，共享同一前提的两次修复连续失败时，先写出并直接测试该前提本身。
- `subtract-before-you-add`，新增功能或重构前先移除死代码、重复校验与废弃桩代码。
- `minimize-reader-load`，压缩跳转层数与可变状态作用域，折叠单调用方包装函数。
- `outcome-oriented-execution`，分阶段重写或迁移时直奔目标架构，不保留一次性过渡兼容层。
- `experience-first`，权衡取舍时优先保障用户体验完整度，少交粗糙半成品。
- `exhaust-the-design-space`，面对无先例交互或架构选型时，先做 2 到 3 个竞争原型对比再定夺。
- `build-the-lever`，非琐碎编辑、迁移、分析或检查优先编写可复跑脚本或生成器，代替纯手工操作。
- `model-the-domain`，将散落分支与重复状态假设编码进状态机、注册表或类型结构。
- `boundary-discipline`，在系统边界集中完成解析与校验，内部信任类型并保持核心逻辑纯函数化。
- `type-system-discipline`，用类型令非法状态不可表示，为语义原语打品牌标记并穷尽分支检查。
- `make-operations-idempotent`，令命令与生命周期步骤具备幂等性，中断重试后收敛至一致终态。
- `migrate-callers-then-delete-legacy-apis`，引入新内部接口时在同一批次迁移调用方并删除旧接口。
- `separate-before-serializing-shared-state`，并发冲突时优先消除状态共享，仅在确需单写者时串行化。
- `prove-it-works`，结束前必须在真实运行产物上验证行为，不接受仅凭编译通过或口头自述交差。
- `fix-root-causes`，追踪症状至系统首次出错处修复根因，不为非法状态加掩盖式判断。
- `sequence-verifiable-units`，将大工作拆成每步均可独立验证的小单元并按序组织提交。
- `test-behavior-not-implementation`，测试只断言外部可观测行为，确保内部重构不误伤测试。
- `explain-the-number`，采信测量指标前先查清瓶颈限制器，排除测偏或工作未真实执行的假象。
- `guard-the-context-window`，将大文件读取与海量扫描下放给子代理，主会话只保留摘要。
- `never-block-on-the-human`，对可逆的本地技术细节直接拍板验证并汇报理由，仅在不可逆动作与真实偏好分歧前暂停询问。
- `encode-lessons-in-structure`，遇到重复叮嘱或同类纠正时，写成 Lint、类型或脚本而非堆砌说明文字。

## 6. 内置配套脚本与参考模板（位于 `../poteto/`）

- `scripts/watch-pr/watch-pr`，基于 Bun 与 GitHub CLI（`gh`）的 PR 及 PR 栈状态轮询检查器。
- `scripts/worktree-audit.sh`，只读扫描本地 Git worktree 磁盘占用、合并状态、未提交修改与关联 PR 的审计脚本。
- `scripts/sync_from_pstack.py`，从本地上游 `pstack` 仓库同步、剥离编辑器私有绑定并校验内部链接的维护脚本。
- `subskills/statechart/scripts/statechart`，调用 TLC 检验 TLA+ 模型并生成 Mermaid 状态图的命令行工具。
- `subskills/show-me-your-work/scripts/log.sh`，向 `decisions.tsv` 安全追加单行决策日志的辅助脚本。
- `references/worker.md`、`references/poteto-agent.md`、`references/comment-sicko.md`、`references/bugbot-triage.md`，子代理通用纪律、委派包装器、注释审查角色与机器评审甄别指南。

## 7. 相比上游 `pstack` 剔除的模块备案

以下上游组件因深度绑定特定编辑器私有接口、本地会话存储路径或与本仓库规范冲突而未纳入 `poteto`：
- 剔除的 6 个技能：`setup-pstack`（编辑器模型规则生成）、`make-bot-ui`（私有 Webhook Routine 面板）、`automate-me`（扫描编辑器私有会话历史生成个人 mode）、`recall`（扫描编辑器私有会话历史）、`ketchup-video`（聊天窗内嵌字幕短视频渲染）、`reflect`（拷贝改写编辑器插件缓存目录技能）。
- 剔除的 4 个剧本：`authoring-a-skill`（绑定内置 `create-skill` 且与本仓库规范不一致）、`session-pickup`（绑定私有会话路径与云端代理链接）、`autopilot-full` 与 `autopilot-stack`（绑定云端代理集群、内部 `origin` CLI 且默认自动强推合入）。
- 剔除的自动化包：`automations/benny`（仅限特定编辑器后台 Automations 运行的 Slack 机器人包）。
