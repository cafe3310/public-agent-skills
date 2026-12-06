---
title: poteto-help 选型引导技能说明与集成记录
date created: 2026-11-22 01:46
creator: cafe3310 与 Coding Agent 协作生成
background: 将上游 pstack 收敛为本地复合技能 poteto 后，内部仍包含 18 套剧本、26 个专项工具与 24 条工程原则。为保留上游 poteto-help 在动手前帮用户低成本理清选型、辨析相近工具并拟定提示词的能力，将其独立为顶层技能 poteto-help，并与 poteto、poteto-list 配套协同。
references:
  - https://github.com/cursor/plugins/tree/main/pstack/skills/poteto-help
  - ./SKILL.md
  - ../poteto/SKILL.md
  - ../poteto-list/SKILL.md
---

# poteto-help 技能说明

`poteto-help` 衍生自上游 `pstack` 中的同名帮助技能，面向本地裁剪集成后的 `poteto` 套件提供用法答疑、工具选型、跑偏纠偏与提示词生成。

## 关联技能与协同关系

本仓库通过三个同系列顶层技能共同承载原 `pstack` 的工程能力：

- `poteto`（`skills/poteto/`）是执行主体，通过 `poteto <分类> <名称>`、`poteto <名称>` 或 `poteto mode <任务>` 按需加载内部剧本与子技能完成实际研发与验证任务。
- `poteto-help`（`skills/poteto-help/`，即本技能）是前置选型与提问顾问。因为 `poteto` 中的 `arena`、`interrogate`、`swarm` 或长剧本执行往往会派生多个子代理并运行真实测试，在还不确定哪个工具最合适时，先问 `poteto-help` 可以零副作用拿到准确的选型建议与一条改写好的 `poteto ...` 提示词，由人类确认后再发送执行。
- `poteto-list`（`skills/poteto-list/`）是静态全景速查表。当不想交互提问、只想直接展开查看 `poteto` 包含的全部剧本、工具、规则和原则列表时，调用 `poteto-list`。

## 集成改造要点

将上游 `poteto-help` 独立迁移到本目录时，做了以下本地化适配：

- 更新了全部命令语法映射，将原版的斜杠命令与特定编辑器 Custom Mode 操作说明替换为跨宿主通用的 `poteto <分类> <名称>`、`poteto <名称>` 与 `poteto mode <任务>` 调用方式。
- 同步剔除了指向上游已移除模块（如 `setup-pstack`、`make-bot-ui`、`automate-me`、`recall`、`ketchup-video`、`reflect`）的无效推荐项，确保推荐出去的每一个子技能与剧本都在 `../poteto/` 中真实可用。
- 将 `references/prompting.md`（提示词要素拆解）与 `references/recipes.md`（按理解、构建、设计评审、整理留痕组织的提示词模板）改写为平实直观的中文参考模板，方便直接复制套用。

## 使用示例

- 询问场景选型
  `poteto-help 我想检查这个小重构会不会把下游序列化搞坏，该用 poteto 里的哪个工具？`
- 辨析相近能力
  `poteto-help interrogate 和 blast-radius 分别适合什么时候用？`
- 辅助起草复杂任务指令
  `poteto-help 帮我写一条用 poteto 排查并修复定时任务偶发死锁的提示词`
