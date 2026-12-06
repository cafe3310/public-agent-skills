---
name: editorial-html-report
description: >-
  Composite skill for turning Markdown documents into clean, single-file paper-white editorial HTML communication reports, cleaning up visual clutter and redundant secondary labels, and polishing Chinese technical prose into a natural, plain tone.
  Acts as the router for 3 on-demand subskills under subskills/<name>:
  build-html-report (single-file HTML generation, inline light-mode SVGs, left-tree right-change diagrams, headless Chrome visual QA),
  cleanup-html-report (removing right-aligned secondary tags/hints, replacing dense text walls with unordered lists, pruning redundant sections and checking cross-section consistency),
  polish-tone (keeping natural 的/地/得, eliminating numeral+noun shorthands, stiff engineering abbreviations, corporate jargon, and personification).
license: Apache-2.0
author: github/cafe3310
depends_on_skill: []
depends_on_binary: []
---

# 编辑风 HTML 沟通报告工作流（Composite Skill Router）

本技能沉淀「先写源文档 -> 生成单文件纸白编辑风 HTML 沟通报告 -> 清理杂乱元素与整理文风语气」的完整工作流。按需加载 `subskills/<name>/SKILL.md`，避免一次性把全部细节塞进上下文。

## 意图路由表

根据当前阶段或用户指令，读取对应的子技能执行：

- 从 Markdown 文档生成纸白编辑风单文件 HTML 报告、绘制架构顺序图或左树右变更图、预留截图占位框：
  读取 [build-html-report/SKILL.md](./subskills/build-html-report/SKILL.md)
- 清理 HTML 报告中的杂乱视觉元素、删除标题栏右侧二级标签、把长段文字或表格说明改成无序列表、删减重复章节与核对跨章节一致性：
  读取 [cleanup-html-report/SKILL.md](./subskills/cleanup-html-report/SKILL.md)
- 整理 HTML 或 Markdown 文档的文风与语气（不省略「的、地、得」、去除数词+名词缩略、替换生硬工程缩略与职场黑话、去除拟人修辞）：
  读取 [polish-tone/SKILL.md](./subskills/polish-tone/SKILL.md)

## 标准全流程执行顺序

当用户需要从零交付一份对外沟通 HTML 报告时，按以下顺序推进（任一环节也可单独触发）：

1. 先基于事实完成 Markdown 源文档，与用户确认核心内容。
2. 按 `build-html-report` 生成单文件 HTML 报告，并用无头 Chrome 截图自检 SVG 与版面。
3. 按 `cleanup-html-report` 清除冗余二级标签、压平过密的文字段落并核对一致性。
4. 按 `polish-tone` 逐段顺通文风语气，并按需同步回 Markdown 源文档。

## 参考样式资产

- 纸白编辑风基准 CSS：[references/design-tokens.css](./references/design-tokens.css)
