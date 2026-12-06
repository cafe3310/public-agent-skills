---
name: poteto-help
description: >
  poteto 套件的交互选型与提示词引导技能。当用户不清楚该使用 poteto 中的哪个剧本、子技能或工程原则，
  询问两个相近工具的区别，遇到执行跑偏需要纠偏，或希望在正式运行前先拿到一条可直接发送的 `poteto ...` 提示词时使用。
  仅负责解答、推荐与构造提示词，不直接启动代码修改或并发子代理。
license: MIT
author: https://github.com/cursor/plugins/tree/main/pstack
depends_on_skill:
  - github/cafe3310/public-agent-skills -> poteto
depends_on_binary: []
---

# Skill: poteto-help

本技能保留并适配自上游 `pstack` 的 `poteto-help`，专门为本地复合技能 `poteto`（位于兄弟目录 `../poteto/`）提供用法解答、场景选型、相近工具辨析、跑偏纠偏以及提示词起草服务。

注意事项：
- 当用户提出用法或选型疑问（例如“审查这个分支该用哪个技能”、“怎么用 poteto 做性能优化”）时，只给出判断、对应文件路径和一条可直接复制发送的 `poteto ...` 提示词，不要擅自直接启动重型任务（因为并发评审与验证会消耗大量上下文与调用额度）。
- 当用户只是想浏览 `poteto` 现有的全部工具、剧本、脚本和 24 条原则清单时，引导或直接配合 `../poteto-list/SKILL.md`（`poteto-list`）展示完整目录。
- 当用户的消息并非提问而是明确要求干活（例如“用 poteto 修掉这个重连死循环”）时，直接读取 `../poteto/SKILL.md` 进入执行。

## 1. 判断用户诉求

优先从当前对话上下文判断用户卡在哪里；若意图确实模糊，可用简短选项向用户确认属于哪一类，再针对性作答：

- 了解 `poteto <分类> <名称>` 与 `poteto mode` 的调用方式
- 为手头具体任务挑选最合适的子技能或剧本
- 区分两个容易混淆的工具
- 为复杂或无人值守任务拟定高质量提示词
- 纠正正在跑偏或流于表面验证的任务

结合当前仓库状态补充提醒（仅在与问题直接相关时提及）：
- 当用户询问如何证明界面或命令行行为没坏，而目标仓库还没有本地端到端验证技能时，提示可先运行 `poteto verify create-verification-skill`（详见 `../poteto/subskills/create-verification-skill/SKILL.md`）。
- 当用户询问并发竞态、重试幂等、状态机或协议死锁等常规单测难以触达的缺陷时，提示可使用 `poteto verify create-formal-verification-skill` 或 `poteto verify statechart`（详见 `../poteto/subskills/statechart/SKILL.md`）。

## 2. 场景选型映射

推荐具体工具前，先读取 `../poteto/` 下对应的目标文件核对细节，再给出一条结合用户当前仓库路径的示例提示词（提示词写法参考 [prompting.md](references/prompting.md) 与 [recipes.md](references/recipes.md)）：

- 希望按完整工程规范推进任意非琐碎任务，使用 `poteto mode <目标与完成判据>`（自动匹配 `../poteto/playbooks/` 下的 18 个剧本）。
- 想在动手前确认代理是否真正读懂了目标与问题边界，使用 `poteto understand in-your-own-words`（或简写 `poteto in-your-own-words`）。
- 想把一句粗糙指令改写得更深入（补齐资深工程师会看的前置材料、方法与外部验证标准）而不立刻开跑，使用 `poteto understand sharpen`。
- 想弄清某个子系统现在怎么运转、新代码该放哪一层，使用 `poteto understand how`。
- 想查清某段奇怪逻辑或某个阈值当初为什么这么写（查提交、PR 与单据而非瞎猜），使用 `poteto understand why`。
- 想把机制和历史动机揉在一起配图彻底讲懂，使用 `poteto understand teach`。
- 离开一会回来，想快速看清本轮对话改了什么以及有哪些事正等自己拍板，使用 `poteto understand ketchup`。
- 改动跨越函数或模块边界，想先敲定调用方形态与类型签名再写代码，使用 `poteto design architect`。
- 想让多个独立候选同时尝试同一任务，选出最佳底座再把其他方案的优点嫁接进来，使用 `poteto design arena`。
- 想把分片扫描、包级检查或竞速验证并发派给多个子代理并汇总成一份报告，使用 `poteto design swarm`。
- 手头有一份 diff 或设计，想派多个对抗评审代理用实跑结果挑刺找漏洞，使用 `poteto design interrogate`。
- 面对超大规模迁移或内置 18 个剧本都套不上的复杂任务，想先定制一套带假设循环的可审计剧本，使用 `poteto design figure-it-out`。
- 看到一个小改动心里没底，想排查 grep 搜不到的上下游破坏面并用脚本实跑证明安全前提，使用 `poteto verify blast-radius`。
- 修缺陷且本地有低成本测试路径，想严格先写失败测试再修，使用 `poteto verify tdd`。
- 刚跑出一个性能提升或退化数字，汇报前想核查有没有测偏或瓶颈限制器假象，使用 `poteto verify benchmark-checklist`。
- 想用 TLA+ 检验状态流转规则并画出标有最短触发缺陷路径的 Mermaid 状态图，使用 `poteto verify statechart`。
- 想给项目生成或维护本地真实应用驱动验证技能与功能地图，使用 `poteto verify create-verification-skill` 或 `poteto verify maintain-verification-skill`。
- 想给高危并发或状态逻辑建立或同步形式化验证技能，使用 `poteto verify create-formal-verification-skill` 或 `poteto verify maintain-formal-verification-skill`。
- 读写 TypeScript 代码需要严格类型约束模式参考，使用 `poteto craft typescript-best-practices`。
- 提交审查前想清理无用注释与可疑的静态检查抑制符，并将注释里声称的约束编码进结构，使用 `poteto craft no-comments`。
- 想洗掉英文文稿或回复里的 AI 套话与生硬句式，使用 `poteto craft unslop`（若处理中文风格调整，也可考虑本仓库独立的 `content-tone-adjuster` 技能）。
- 撰写或审校英文技术文档、RFC、README、PR 说明，使用 `poteto craft technical-writing`。
- 嫌上一条回复术语太多，想听直白口语版，使用 `poteto craft bro`。
- 长任务需要维护可事后审计的 `decisions.tsv` 决策轨迹，使用 `poteto ops show-me-your-work`。
- 代理在同一仓库反复犯同类错误，想从架构、类型、Lint、测试层面根治，使用 `poteto ops correct`。
- 想直接套用某项内置剧本（如 `bug-fix`、`refactoring`、`hillclimb`、`runtime-forensics`、`trace-forensics`、`prototype`、`visual-parity`、`multi-phase-plan`、`babysit`、`shipping`、`worktree-cleanup`），使用 `poteto playbook <剧本名> <任务>` 或 `poteto <剧本名> <任务>`。

## 3. 相近工具辨析

- `how`、`why` 与 `teach` 的区别：`how` 解释当前代码怎么跑；`why` 查历史记录解释当初为什么这么定；`teach` 串联两者并由浅入深配图讲透。
- `arena` 与 `swarm` 的区别：`arena` 让所有候选做同一道题，最后选底座并手工嫁接各家之长；`swarm` 把大任务切成不同分片或做竞速检查，最后汇总成一份报告。
- `interrogate` 与 `blast-radius` 的区别：`interrogate` 聚焦于设法击穿当前 diff 本身，只有实跑报错的发现才保留；`blast-radius` 聚焦于 diff 之外的序列化、时序与三方库隐含契约，并写脚本证明改动赖以安全的那个核心事实。
- `figure-it-out` 与 `autonomous-run` 的区别：`figure-it-out` 负责为没有现成套路的复杂任务设计专属分阶段剧本；`autonomous-run` 负责围绕一个明确的通过判据持续循环推进直至达标。
- `poteto-help` 与 `poteto-list` 的区别：`poteto-help` 按当前问题帮你选型并写好提示词；`poteto-list` 用来完整查阅 `poteto` 收录的全部组件、规则与原则目录。

## 4. 常见跑偏症状与纠偏指令

- 代理只看编译通过就宣称改好了：直接点名原则纠偏，例如发送 `poteto principle prove-it-works 在真实运行入口跑一遍并贴出实际输出，不要只看编译通过`。
- 代理连续两次顺着同一个假设打补丁都没修好：发送 `poteto principle attack-the-premise 先停下补丁，把你默认成立的前提写出来直接验证它是否成立`。
- 多个并行子代理互相覆盖了文件：要求每个写文件的子代理使用独立的 `git worktree` 或宿主分支隔离工作区（对应 `separate-before-serializing-shared-state` 原则）。
- 切换了讨论话题但代理仍把新问题当成上一个剧本的后续步骤：在消息开头明确写“新任务”，或脱离 `poteto mode` 直接提问。

## 5. 回复格式要求

直接回答用户问题，给出不超过一条贴合当前上下文的示例提示词代码块（可从 [recipes.md](references/recipes.md) 改写），并附上所引用的 `../poteto/` 内部文件链接。除非用户主动要求看全量地图，否则保持简短。
