---
title: poteto 复合工程技能套件说明与集成记录
date created: 2026-11-22 01:46
creator: cafe3310 与 Coding Agent 协作生成
background: 上游 cursor/plugins 仓库中的 pstack 包含 58 个细粒度技能、22 个剧本与专属自动化脚本。若直接平铺安装会挤占全局命名空间，且其中部分模块深度绑定特定编辑器的私有配置、会话路径与自动合入假设。为在多宿主环境下干净复用其软件工程方法论与验证工具，将其剥离编辑器绑定后收敛为 poteto、poteto-help、poteto-list 三个相互配合的顶层技能，并在本文档记录整体集成方案。
references:
  - https://github.com/cursor/plugins/tree/main/pstack
  - ./SKILL.md
  - ../poteto-help/SKILL.md
  - ../poteto-list/SKILL.md
---

# poteto 复合技能说明

`poteto` 是从上游 `cursor/plugins/pstack`（基于 `0.15.46` 版本）裁剪并解耦宿主绑定后收敛而成的复合技能套件，专注于高质量代码研发、并发评审与实证验证。

## 关联技能与协同分工

这套能力在仓库顶层拆分为三个相互关联的独立技能，平时互不污染上下文，按需配合使用：

- `poteto`（位于 `skills/poteto/`）承担实际工程执行与路由调度。支持 `poteto <分类> <名称>`、`poteto <名称>` 以及总控模式 `poteto mode <任务>`，在内部按需读取 18 个执行剧本与 50 个子技能（26 个专项工具加 24 条原子工程原则）。
- `poteto-help`（位于 `skills/poteto-help/`）承担交互式选型顾问与提示词起草职责。当不确定手头问题该调哪个剧本或子技能、不清楚两个相近工具的区别，或想在消耗大量调用额度前先拿到一条结构扎实的 `poteto ...` 提示词时调用，它只负责解答与给提示词，不直接改代码。
- `poteto-list`（位于 `skills/poteto-list/`）承担静态全景目录查阅职责。当需要快速浏览 `poteto` 收录的所有工具、内置剧本、运行脚本、安全边界规则与 24 条工程原则（支持按分类过滤，如 `poteto-list verify`）时直接调用。

## 集成与裁剪方式

相比上游原始 `pstack` 目录，本次集成做了以下结构收敛与去绑定改造：

- 收敛目录层级以保护上下文
  原仓库平铺的技能全部下沉至 `skills/poteto/subskills/<name>/SKILL.md`，原 `poteto-mode/playbooks/` 收纳至 `skills/poteto/playbooks/<name>.md`，子代理提示词与机器审查甄别规则收纳至 `skills/poteto/references/`，运行时脚本收纳至 `skills/poteto/scripts/`（同时排除了上游约 3.6MB 的单测快照语料库 `statechart/scripts/test/` 与 `*.test.ts`）。
- 统一显式触发语法
  设计了 `playbook`、`understand`、`design`、`verify`、`craft`、`ops`、`principle` 七个英文短词分类。由于所有子项名称全局唯一，既可写全称如 `poteto verify blast-radius`、`poteto principle prove-it-works`，也可简写为 `poteto blast-radius`、`poteto prove-it-works`，或用 `poteto mode <任务>` 自动匹配剧本。由于只在点名 `poteto` 时触发，日常普通对话不会被接管。
- 剔除特定编辑器绑定与不适用模块
  移除了 6 个强绑定私有接口或本地路径的技能（`setup-pstack`、`make-bot-ui`、`automate-me`、`recall`、`ketchup-video`、`reflect`）、4 个强绑定云端代理集群或与本仓库规范不一致的剧本（`authoring-a-skill`、`session-pickup`、`autopilot-full`、`autopilot-stack`），以及仅限特定后台运行的 `automations/benny/`。
- 对齐跨宿主运行与全局安全规则
  去除了对 `pstack-models.mdc` 及特定厂商模型 slug 的硬编码，默认继承当前会话模型；将缺失的 `cursor-team-kit` 界面控制映射至本仓库已有的 `agent-browser` 或宿主浏览器代理；修正了原版无需询问直接执行外部动作的激进设置，明确要求删除文件、清理 worktree、推送远端、创建或合并 PR 等高风险动作必须先给预览并获人工确认；日常沟通语言与排版服从用户全局中文规范。

## 日常使用示例

- 按指定分类调用专项工具
  `poteto verify blast-radius 检查当前改动在 grep 之外可能破坏哪些上下游契约，并写脚本实跑求证`
- 省略分类直接调用子技能或剧本
  `poteto interrogate 对当前分支 diff 做对抗式审查，只保留实跑证实的缺陷`
  `poteto bug-fix 导出任务在中途重试时会写出重复行，先在真实入口复现再修复并验证`
- 使用总控模式自动匹配剧本
  `poteto mode 给配置加载器补齐边界校验，保持现有合法配置输出不变并实跑验证`

## 上游同步维护方式

本目录内置了确定性转换与校验脚本 `scripts/sync_from_pstack.py`。当本地克隆的上游 `cursor/plugins` 仓库拉取更新后，可显式传入 `pstack` 目录路径重新同步子技能、剧本、脚本并自动核查所有内部相对链接与宿主解耦状态：

```bash
python3 skills/poteto/scripts/sync_from_pstack.py <path-to-pstack>
```

若上游新增或删减了子技能，同步后按需对照更新顶层 `SKILL.md`、`poteto-help` 与 `poteto-list` 即可。
