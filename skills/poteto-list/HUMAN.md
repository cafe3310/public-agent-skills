---
title: poteto-list 全景清单技能说明与集成记录
date created: 2026-11-22 01:46
creator: cafe3310 与 Coding Agent 协作生成
background: 将上游 pstack 的数十个子技能与剧本下沉收敛进单一 poteto 目录后，虽然避免了污染全局技能列表，但用户在日常终端或编辑器对话中无法再通过斜杠菜单一眼看到所有内部子项。为此单独设立 poteto-list 技能，供用户随时按分类查阅 poteto 的全部工具、剧本、执行规则与工程原则，并与 poteto、poteto-help 形成完整配合。
references:
  - https://github.com/cursor/plugins/tree/main/pstack
  - ./SKILL.md
  - ../poteto/SKILL.md
  - ../poteto-help/SKILL.md
---

# poteto-list 技能说明

`poteto-list` 是为复合技能 `poteto` 配套编写的全景目录查阅技能，用于在任意 Agent 会话中随时列出 `poteto` 收录的所有剧本、专项工具、内置脚本、跨宿主运行规则、24 条工程原则以及相比上游 `pstack` 的裁剪备案。

## 关联技能与协同关系

由于复合技能架构将原本分散的数十个子技能隐藏在 `skills/poteto/subskills/` 与 `playbooks/` 内部，三个关联技能各司其职以兼顾上下文整洁与可发现性：

- `poteto-list`（`skills/poteto-list/`，即本技能）负责“看全貌”。当忘记某个子技能或原则叫什么名字、想查看 `verify` 或 `design` 分类下有哪些工具，或者想核对当前保留与剔除了哪些上游模块时调用。
- `poteto-help`（`skills/poteto-help/`）负责“帮选型与写提示词”。当面对具体研发问题拿不准该组合哪个剧本或工具时调用，它会给出针对性建议与可直接发送的提示词。
- `poteto`（`skills/poteto/`）负责“真执行”。确定目标后，通过 `poteto <分类> <名称>`、`poteto <名称>` 或 `poteto mode <任务>` 启动实际调查、设计、编码或验证流程。

## 集成结构与维护约定

- `poteto-list` 自身不携带任何重型脚本，仅通过 `SKILL.md` 结构化维护与 `../poteto/SKILL.md` 严格对齐的分类目录，并指示 Agent 在输出清单时将各条目渲染为指向本地 `skills/poteto/` 对应文件的可点击链接。
- 支持无参数查看全集（`poteto-list`），也支持传入分类名或关键词做局部查看（如 `poteto-list playbook`、`poteto-list verify`、`poteto-list principle`、`poteto-list 规则`）。
- 当未来通过 `skills/poteto/scripts/sync_from_pstack.py` 从上游 `pstack` 引入新子技能或调整分类时，需同步更新本目录下的 `SKILL.md`，保持列表与 `../poteto/` 物理文件一致。
