# 多 Deck 同仓组织、风格资产归档与历史工程迁入规范

本参考文档沉淀自将 2026 年 4 月至 12 月共 6 个独立幻灯片工程整合为统一 `open-slide` Monorepo（9 套 159 页 Deck + 20 套 `style-reference` 资产库）时的实践与踩坑记录。

## 1. 多套 Deck 同仓组织与命名约定

当多个技术分享 Deck 收拢到一个长期仓库维护时，采用以下结构避免依赖冲突与目录膨胀：

- 统一 `open-slide` 工作区位于 `projects/openslides/`，所有 Deck 平铺在 `projects/openslides/slides/<YYYY-MM-slug>/` 一级目录（`open-slide` 仅发现一级 `slides/*/index.tsx`，目录名需匹配 `/^[a-z0-9_-]+$/i`）。
- 浏览器首页分组通过 `projects/openslides/slides/.folders.json` 维护，其中 folder ID 需匹配 `/^f-[a-f0-9]{8}$/`。
- 全量 Deck 的 `meta.title` 统一采用 `[YYYY-MM-DD] 标题` 格式；草稿、脱敏版或样式参考等变种统一在末尾追加 `(-变种)`，例如 `[2026-10-20] 浙大软院开源轻训营宣讲 (-脱敏版)`。
- 每场活动的调研材料、大纲、`DESIGN.md`、`backlog/` 与文字导出物按活动归档在 `projects/openslides/docs/<YYYY-MM-slug>/`，不与 `slides/` 的运行时代码混放。
- 若项目需要在仓库内独立维护校验套件，将 `verifiers/` 与 `.agents/skills/verify-slides/` 放在仓库根目录，通过 `SLIDE_ID=<deck-id>` 切换目标 Deck，确保从根目录运行 `./verifiers/verify run --tier fast|all` 即可覆盖 `projects/openslides/slides/`。
- 体积与冗余控制：
  - `slides/<id>/assets/` 只保留页面实际 `import` 的裁剪图与必需资源，未引用的大尺寸原图、旧工程备份目录（如 `archive/`、`inbox/`）与可重新导出的大体积 `.pptx` 及时清理。
  - 超百 MB 原始参考视频放入 `.gitignore` 覆盖的本地备份目录（如 `stripped-assets/`），不提交进 Git；若某页演示确实强依赖短视频，使用 `ffmpeg` 压至几 MB 内并在 `.gitignore` 中用 `!**/assets/videos/*.mp4` 精确放行。

## 2. `style-reference/` 风格参考库与单页离线 HTML 归档

所有跨项目复用的品牌规范、外部演讲截图、视频切分幻灯片与自建 Style Guide 统一收拢到仓库根目录 `style-reference/`，具体 Deck 目录不再保留零星风格参考图：

- 目录命名统一为 `style-reference/YYYY-MM-DD-stylename/`（一份独立参考集占一个一级子目录）。
- 每个子目录必配一份 `README.md`，明确记录原始来源（标题、作者或频道、原始 URL、发布或创作日期）、创建方式（截图、视频切分流程或 `open-slide` 导出方式）以及收录内容清单，并同步更新 `style-reference/README.md` 总索引。
- 将 `open-slide` 中的参考模板 Deck 或演讲附录里的 Style Guide 段落沉淀为额外资产时，无需删除原 Deck 页面，优先按「1920×1080 PNG 截图 + 单文件离线 HTML」归档：
  - `screenshots/`：等待外部字体加载完成后截取全量 1920×1080 PNG。
  - `html-export/<slug>.html`：提取各页 `[data-osd-canvas]` 渲染 DOM（剔除开发态 `data-osd-loc` 属性）、`--osd-*` Design Tokens、精简 Preflight、该 Deck 专属隔离 CSS 及外部字体 `<link>`，封装为带 1920×1080 自适应缩放、方向键/空格翻页与 `#p=N` 锚点的单文件离线 HTML。
  - 导出完成后直接通过 `file://` 在 Headless Chrome 中逐页打开离线 HTML 并与原预览截图做像素比对，确认脱离开发服务也能准确还原。

## 3. 历史 Vite + Tailwind v4 工程迁入 `open-slide` 的样式隔离踩坑

将早期独立 Vite + React + Tailwind CSS 工程迁入 `projects/openslides/slides/` 时，需严格防止样式泄漏污染 `open-slide` 播放器界面：

- 典型故障现象：从 `open-slide` 首页画廊点击进入任意 Deck（SPA 客户端跳转）时，主画布区域整块变黑、右侧 Format 面板与底部 Notes 栏消失；直接刷新该页面 URL 后又恢复正常。
- 根因：首页为了渲染全部 Deck 缩略图会动态加载所有 Deck 模块，将历史工程的 `styles.css` 注入 `<head>` 且排在 `open-slide` 自身样式表之后。若历史工程直接写 `@import "tailwindcss/utilities" source(".");`，会生成未分层或后加载的全局 `.flex-col`、`.p-2` 等工具类，覆盖 `open-slide` 播放页主容器上的响应式 `.md:flex-row` 等规则，把整个主区域变成纵向堆叠并把主画布顶出屏幕下方。
- 隔离做法：
  - 将历史 Deck 编译出的全部 Tailwind 工具类严格包裹进专属容器作用域（`@layer utilities { .deck-<id> { ... } }`），并将 `@layer theme` 中的 `:root, :host` 替换为 `.deck-<id>`，彻底消除对全局选择器和 `:root` 变量的污染。
  - 在对应 `SlideWrapper` 最外层增加 `<div className="deck-<id>" style={{ width: 1920, height: 1080 }}>` 作为作用域根节点，使原本挂在画布容器上的背景色、尺寸与 Flex 工具类均作为后代命中隔离规则。
  - 在 `.deck-<id>` 内通过 `@layer base` 恢复 `border-color: currentColor`，并显式重置 `letter-spacing: normal`、`font-feature-settings: normal`、`text-rendering: auto` 与 `-webkit-font-smoothing: auto`，抵消 `open-slide` 全局 `@layer base` 对字距和默认边框色的影响。
  - 仅在历史迁入工程中保留此类兼容样式与 `lucide-react` 依赖；所有新建 Deck 继续严格使用原生 `open-slide` 内联样式与绝对 `px`。

## 4. 迁移前后无头浏览器逐像素验证要点

做多工程合并、样式重构或离线 HTML 导出验证时，避免以下三个常见假阳性/假阴性陷阱：

- 预览路由仅在开发模式挂载：`/s/<id>/preview?p=N` 在 `open-slide` 中受 `import.meta.env.DEV` 控制，`open-slide preview` 静态预览下访问该路由会返回 404；验证脚本应先跑 `open-slide build` 确认生产打包通过，再拉起隔离端口的 `open-slide dev --no-skills-check` 采集逐页截图。
- 外部字体加载时序：页面包含 Google Fonts（如 `Inter`、`Lora`、`Space Grotesk`、`Spectral`）时，仅等 `[data-osd-preview="ready"]` 往往还来不及下载完外部字体，容易导致每个 Deck 的前 1–3 页回退系统字体并触发像素差异误报；采图前需显式等待 `document.fonts.ready`，并在首个冷启动页面预留足够网络加载时间。
- 含视频页面的确定性截帧：页面内含 `<video>` 元素时，截屏前先统一执行 `pause()`、等待 `readyState >= 2` 并将 `currentTime = 0`，保证迁移前后对比落在同一帧。
