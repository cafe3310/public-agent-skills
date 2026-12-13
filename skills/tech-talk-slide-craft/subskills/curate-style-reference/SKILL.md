---
name: curate-style-reference
description: >-
  On-demand subskill of tech-talk-slide-craft for collecting, exporting, compressing, verifying,
  and indexing slide style references under style-reference/YYYY-MM-DD-stylename/ (covering external
  web slide apps/repos with dark & light modes + video/animations, self-authored open-slide style guides,
  talk video slide extractions, and brand screenshots, plus optional Obsidian study note handoff).
license: Apache-2.0
author: github/cafe3310
depends_on_skill:
  - tech-talk-slide-craft
depends_on_binary:
  - node
  - pngquant
---

# 子技能：风格参考素材整理与归档（`curate-style-reference`）

本子技能隶属 `tech-talk-slide-craft`，仅在用户需要「整理参考」「归档外部演讲 Slides」「导出 Style Guide 资产」「压缩或维护 `style-reference/`」时按需加载。

## 1. 目录命名与必备契约

所有跨项目复用的风格、配色、版式与演讲参考一律集中在仓库根目录 `style-reference/`，严禁散放在具体 Deck 目录下：

- 一级目录命名：`style-reference/YYYY-MM-DD-stylename/`（日期为收集或整理日期，名称使用小写英文与连字符；一份独立参考集占一个一级子目录）。
- 必备说明文件：每个子目录必须包含 `README.md`，至少写明：
  - 原始来源（演讲/文档标题、作者或频道、原始 URL、原发布日期）
  - 创建方式（克隆构建、Headless Chrome 截屏参数、单页离线 HTML 导出方式、视频抽帧去重流程或人工截图）
  - 收录内容概要（页数、深/浅色截图数、是否含离线 HTML 与交互构建产物、典型版式与配色特征、本地浏览方式）
- 常见子目录组织：
  - `screenshots/`：默认或深色模式 1920×1080 PNG 截图（按 `01-<slug>.png` 补零顺序命名）
  - `screenshots-light/`：存在浅色模式时单独存放的 1920×1080 PNG 截图
  - `html-export/`：可双击 `file://` 离线浏览的单文件 HTML（深/浅版可拆为 `*-dark.html`、`*-light.html`）及共享去重后的 `assets/`
  - `web-app/`：当原外部演讲依赖复杂交互、动画或视频时保留的完整静态构建产物（需确认打包使用相对路径 `base: "./"`）
  - `manifest.json`：结构化元信息（标题、活动、讲者、来源、主题模式、逐页序号/ID/标题/截图路径/视频列表）

## 2. 四类参考来源的标准处理流程

### 类型 A：外部 Web Slide 仓库 / Hugging Face Space / GitHub 项目

1. 隔离构建与本地起服
   - 克隆源仓库到临时目录（不放进主仓库工作区），安装依赖并本地 `npm run build` 生成静态产物，再用本地静态 HTTP 服务挂载预览；避免直接抓取公网 URL 受网络抖动影响。
2. 先查源码确认主题模式与切换机制（禁止猜测）
   - 读取源仓库的主题与状态文件（如 `ThemeContext`、`themes/`、`config`），确认是否同时提供 `dark` 与 `light` 两套主题，以及准确的 `localStorage` 键名（例如 `ptdj-mode`）或快捷键（例如 `t`）。
   - 在截屏脚本导航完成后、开始截第一页前，必须对 `getComputedStyle(document.documentElement).backgroundColor` 做运行时断言，命中目标主题背景色后才继续，防止设置错键名导致浅色目录实际截出深色图。
3. 1920×1080 截屏与离线 HTML 导出
   - 通过 CDP 设置 `1280×720 @ 1.5x`（或 `1920×1080 @ 1x`）输出标准 1920×1080 PNG；注入样式隐藏播放器顶底 Chrome 导航栏。
   - 逐页切换后等待 `document.fonts.ready`、`img.complete` 与动效稳定时长；外部资源拉取一律设置 `AbortSignal.timeout(5000)` 防止网络中断导致脚本卡死。
   - 遇到 `<video>` 页面时，等待 `loadeddata` 并 seek 到代表性时间点再暂停截屏；离线 HTML 中优先保留真实 `<video src="../web-app/..." autoplay loop muted playsinline controls poster="assets/...">`，并在切页脚本中切离页面自动 `pause()`、切入页面自动 `muted` 播放。
4. 保留完整交互动效与必要视频（按用户需求）
   - 将构建产物 `dist/` 复制到 `web-app/`，并在 `README.md` 注明通过 `python3 -m http.server 8080` 本地体验完整交互动效与实时深浅切换。
   - 若仓库 `.gitignore` 全局忽略 `*.mp4` 且用户确认保留特定演示视频，在 `.gitignore` 中为精确路径追加放行规则（如 `!style-reference/<dir>/web-app/.../*.mp4`），并用 `git check-ignore` 与 `git ls-files` 验证确实被 Git 跟踪。
5. 离线 HTML 资源清理与按内容去重
   - 多次导出或深/浅双版导出容易在 `html-export/assets/` 留下孤立或按临时端口哈希重复的图片。收尾时清除所有未被 HTML 引用的孤立文件，再按文件 SHA-256 去重并重写 HTML 引用，确保深/浅双版共享唯一图片资源且 0 断链。

### 类型 B：自建 `open-slide` Style Guide 或演讲中的样式规范附录

- 无需删除原 Deck 页面。启动隔离端口 `open-slide dev`，等待 `document.fonts.ready` 后从 `/s/<id>/preview?p=N` 截取 1920×1080 PNG，并提取 `[data-osd-canvas]`（去除 `data-osd-loc`）与该 Deck 专属隔离样式封装为单页离线 HTML。具体细节见 [references/monorepo-style-archive-and-migration.md](../../references/monorepo-style-archive-and-migration.md)。

### 类型 C：外部技术演讲视频（YouTube / 本地录屏）

- 原始大体积 `.mp4` / `.mov` 不放入 `style-reference/`（留在 `.gitignore` 覆盖的本地备份目录，如 `stripped-assets/`）。
- 仅将切帧、裁切、去重与人工审计后的静态 PNG 与 `manifest.json` 归档至 `style-reference/YYYY-MM-DD-stylename/`，并在 `README.md` 写明原视频标题、频道、URL、发布日期与切分方法。

### 类型 D：品牌视觉规范与人工截图

- 按单一来源归入独立子目录，清理无意义重复副本，在 `README.md` 记录来源链接与收集日期。

## 3. 入库前强制收尾与验证清单

1. PNG 高保真压缩
   - 对新增或更新目录中的所有 `.png` 执行统一压缩脚本（内部调用 `pngquant --quality=80-95 --speed 1 --skip-if-larger` 并校验 PNG 文件头）：
     `node <tech-talk-slide-craft>/scripts/compress-style-pngs.mjs <target_dir>`
   - 提交时使用普通 `git commit`，不改写既有 Git 历史。
2. 目视抽检 + 真实浏览器校验（禁止跳过）
   - 用读图工具目视抽检代表性 PNG（封面页、核心结构图、含视频页、总结页；若导出浅色版，必须实际查看浅色 PNG 确认背景色与对比度）。
   - 若生成了离线 HTML，用 Headless Chrome 以 `file://` 打开验证 `brokenImgs === 0`、锚点 `#p=N` 跳转正常、视频 `readyState >= 2` 且 `videoWidth > 0`。
   - 若保留了 `web-app/`，用本地 HTTP 服务拉起验证 0 控制台报错、主题切换和视频解码正常。
3. 更新总索引
   - 同步更新 `style-reference/README.md` 顶部的总套数、总参考图片数、离线 HTML 数量与 Web App 数量，并补齐条目链接；若删除了旧参考目录，同步剔除条目并核对实际文件总数。

## 4. 可选联动：同步沉淀至 Obsidian 知识库

当用户同时要求将某场高质量外部演讲整理为可检索的 Markdown 技术解析文档并嵌入幻灯片截图时：

- 按需激活 `obs-archive` 技能，并先读取目标 Obsidian 仓库根目录的 `AGENTS.md`（遵循其命名如 `YYYY-MM-DD-HH ...`、附件目录 `_attachments/` 局部归档与去 AI 腔规则）。
- 将所需幻灯片 PNG 复制到本地化附件目录并以 `![[...]]` 内嵌，核对每一处嵌入均存在对应文件。
- 若源仓库附带原始讲稿（如 `SPEAKER_NOTES.md`），按需完整附在文末折叠块（如 `> [!quote]-`）中，并将内部一级标题降级，避免污染文档大纲层级。
