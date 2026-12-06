---
name: build-html-report
description: >-
  Convert a Markdown technical or alignment document into a standalone, single-file paper-white editorial HTML report with outline-first confirmation, inline light-mode SVGs, semantic color-coded left-tree right-change diagrams, seamless collapsible details, and headless Chrome visual verification.
---

# 从文档创建编辑风 HTML 报告

## 适用场景

将已经写好的 Markdown 方案、调研或评审文档转为可直接发给团队在浏览器中打开的单文件 HTML 沟通报告。

## 执行步骤

### 1. 先确认结构，再读取样式基准

- 先完整读取源 Markdown 文档，确认事实依据与配图位置。
- 若报告较长或面向跨团队/管理层沟通，**先拟定简洁的章节列表与用户确认**，再生成完整 HTML，避免写完后整章返工。
- 参考 `../../references/design-tokens.css` 构建单文件 HTML（所有 CSS 与 SVG 全部内联，不依赖外部本地文件）。
- 顶部提供简洁目录导航（`.toc-strip`）与一键展开/折叠所有 `<details class="detail-fold">` 的按钮。

### 2. 结构化组织内容（避免一上来就堆砌杂乱元素）

- **不用中间点 `·`**：页眉元信息、图题、模块小标题中全面避免使用 `·` 中间点，改用逗号、空格或换行分隔。
- **开头概括直接用无序列表**：按模块或仓库分成清晰的分组无序列表，不写一整段密集长句；不要凭空增加「核心判断与当前态势」这类宏大总括节。
- **多要点映射用简洁表格 + 单元格无序列表**：涉及「仓库 / 变更内容 / 对应产品」等映射关系时，使用简洁表格呈现，表格中的多条内容用无序列表（`<ul>`）拆开。
- **主卡片与附属折叠块无缝贴合**：当某个层面的主卡片下方挂有延伸细节或 `<details class="detail-fold">` 折叠块时，主卡片可加浅底色区分，并与下方的折叠块紧贴不留空隙（共用边框容器），避免视觉上散成两块。
- **同类条目形态一致，未定项如实标注**：尚无具体方案的探索性条目与已确认条目保持相同的视觉卡片形式，仅用朴素标签（如「仅设想」「待定」）区分，不编造确定性。
- **预留交互截图位**：需要用户后续补充实际界面截图时，使用 `.screenshot-grid` / `.screenshot-slot` 预留虚线占位框，写明每张图对应的场景和替换位置。
- **不加右侧二级标签**：不要在卡片、图表或折叠块标题栏右侧添加多余的副标题、状态徽标或装饰性说明。

### 3. 绘制内联 SVG 图示的硬性规范

- **架构与构建依赖顺序图**：保持极简，按自左向右 3 至 4 列呈现主干依赖顺序和最终产物，不在图内塞入过细的子命令或历史遗留细节。
- **仓库代码变更与影响范围图**：优先采用**左树右变更**版式：
  - 左侧：树状列出仓库的包目录结构。
  - 右侧：逐行对齐说明对左侧各个包做什么变更或新增什么机制。
  - **按语义角色分色**：当图内存在多种不同性质的改动时（例如「机制扩展」「扩展点新增/接入」「具体实例使用」「保持零改动」），用不同语义色清晰区分，不全部混成一个颜色。
- **严禁在浅色 HTML 页面的内联 `<svg>` 中加入 `@media (prefers-color-scheme: dark)`**，否则在系统深色模式下会出现黑底矩形。
- **唯一 ID 隔离**：同一 HTML 中包含多张内联 SVG 时，每张图的 `<marker id="...">` 与 `<clipPath id="...">` 必须带独立前缀（如 `s0-`、`tg1-`、`tg2-`），避免跨图冲突。
- **等宽字体留足宽度**：`Geist Mono` 字符较宽，计算容器与标签宽度时按 ASCII 字符约 `6.8px`、中文字符约 `11.5px` 预留内边距。

### 4. 无头 Chrome 目视校验（不可跳过）

每生成或修改 SVG，都必须用本地 Chrome 无头截图并读取图片核对，确认无文字截断、重叠、越界或连线错位：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new --disable-gpu --virtual-time-budget=2000 \
  --screenshot="/tmp/qa-check.png" \
  --window-size=1220,640 \
  "file:///absolute/path/to/diagram.svg"
```

用文件读取工具检查生成的 PNG，确认无视觉缺陷后再内联进 HTML。
