---
name: tech-talk-slide-craft
description: >-
  Workflow, visual taste, revision habits, deterministic verification scripts, stage-cue handoff,
  and on-demand style-reference curation for building clean, paper-white technical talk Slide Decks
  with open-slide in cafe3310's style. Use whenever the user asks to create, restructure, declutter,
  tone-polish, verify, export, write stage scripts, or curate/archive style references (external web
  slides, videos, style guides, PNG compression) for a technical presentation deck.
license: Apache-2.0
author: github/cafe3310
depends_on_skill:
  - openslide
  - guide
  - content-tone-adjuster
depends_on_binary:
  - node
  - npx
  - pngquant
---

# 技术分享 Slide Deck 制作与协作工作流

本技能沉淀自 5 套真实 2026 技术分享幻灯片（ClawCon、WAIC Cafe、Ant Ling Webinar、浙大开源轻训营、AAIF 北京 Meetup）的完整合作轨迹、纠偏记录与验证套件，专门用于和讲者协作制作「纸面浅色、布局简洁、平实同行语气、可验证交付」的 `open-slide` 技术分享 Deck。

本技能负责讲者的个人协作节奏、审美边界、语感纠偏与确定性验证；底层 `open-slide` 原语契约继续遵守 `openslide` 技能，文档与提交节奏遵守 `guide` 技能，逐句消词遵守 `content-tone-adjuster` 技能。

## 1. 按需加载专项子技能与参考文档（不要一次性全部读入）

根据当前所处阶段或任务类型，读取对应的专项子技能或参考规范：

- 按需子技能——端到端验证与视觉复核（Launch 启动预览、Doctor 检查环境、分层 Drive 执行静态/文风/脱敏/1920×1080 真实渲染门禁、Evidence 证据核查、安全 Cleanup 回收进程，以及布局简洁度与口播台词主观复核清单）：
  读取 [subskills/verify-slides/SKILL.md](./subskills/verify-slides/SKILL.md)
- 按需子技能——整理与归档风格参考（外部 Web Slide 仓库深/浅双版截图与离线 HTML、保留交互 `web-app/` 与视频、自建 Style Guide 归档、演讲视频切分素材入库、`pngquant` 高保真压缩、总索引同步及可选 Obsidian 演讲解析联动）：
  读取 [subskills/curate-style-reference/SKILL.md](./subskills/curate-style-reference/SKILL.md)
- 启动项目、收集素材、听口述定大纲、分批按页纠偏与隐藏/拆页操作：
  读取 [references/collaboration-and-revision.md](./references/collaboration-and-revision.md)
- 画布视觉体系、去框留白、禁用装饰、合成软件界面演示与页面节奏：
  读取 [references/layout-and-visual-style.md](./references/layout-and-visual-style.md)
- 讲者高频文案纠偏语感库（生造词、压缩词、大词、比喻的真实改写对照与脱敏红线）：
  读取 [references/copy-tone-and-corrections.md](./references/copy-tone-and-corrections.md)
- 封板纪律、PPTX 与单页无页码 PDF 导出、三段式串场手册与手机纯文本提词稿：
  读取 [references/freeze-export-and-stage-cues.md](./references/freeze-export-and-stage-cues.md)
- 多 Deck Monorepo 组织、`style-reference/` 截图与单页离线 HTML 归档、历史 Tailwind 工程迁入样式隔离与逐像素验证踩坑：
  读取 [references/monorepo-style-archive-and-migration.md](./references/monorepo-style-archive-and-migration.md)

## 2. 六阶段标准协作流程

1. 建骨架与收素材（先查事实，不急着画 PPT）
   - 按项目目录约定组织 `slides/<id>/{index.tsx,shared.tsx,pages/,assets/}`、`references/`、`backlog/`、`TODO.md`、`AGENTS.md`。
   - 先收集并归档活动信息、受众背景、同场嘉宾议题、脱敏边界与讲者本地原始资料（Obsidian、笔记、Clips、历史 Deck）。
   - 若需要写 Deep Research 提示词，保持发散开放，帮讲者找行业案例与不同视角，禁止把大纲框死成固定模板。
2. 听口述收大纲（结构先于视觉）
   - 先承接讲者随性口述整理大纲草稿，常见主线顺序：封面 → 今天聊什么 → 团队与背景脉络 → 正题展开 → 行动号召/工具 → 总结 → 联系方式。
   - 确认叙事主轴（如生命周期时间轴、问题→拆解→实操→收束）后再批量写页面代码。
3. 跑初稿并启动预览（先看真画面）
   - 完整写出初稿页面与 `durations`，通过 `npm run typecheck` 和 `npm run build` 后，立刻跑预览让讲者直接看浏览器页面，不在没有视觉反馈前空转细修。
4. 分批结构与版式纠偏（每批 `/guide log`）
   - 讲者通常按页码分段下批改指令（例如先调 P01–P09，再调 P10–P23），或集中发多条「`旧文案 -- 新文案` / `删掉` / `隐藏` / `对调`」。
   - 严格手术式执行，不擅自重写未点名页面；「隐藏页面」指从 `export default` 注释移出并同步对齐 `durations` / `notes` 索引，保留 `.tsx` 原文件。
   - 跑确定性验证脚本清理溢出、孤儿换行、侧边装饰与画布过密，再进入下一批。
5. 补齐演讲者大纲与文风消词
   - 结构稳定后，参考讲者既往宣讲风格补齐全套 `export const notes`（平实口播主干 + `---` + 备查要点）。
   - 执行 `content-tone-adjuster`，优先选用「`移除大词风格`」与「`消除生造词（Gemini 4 用）`」两种方向（并按其流程先加载 `experiences/` 中对应的幻灯片 `.diff` 样本），输出 diff 请讲者挑选定稿，同步更新画布与 `notes`。
6. 导出、封板与临场交付
   - 导出原生可编辑 PPTX（含演讲者备注）及按需导出单页无页码 16:9 矢量 PDF。
   - 一旦讲者确认「已发主办方 / 封板」，立即冻结 `slides/` 目录不再改任何 `.tsx` 文件；随后按需产出「逐页三段式串场手册」和「无 Markdown 符号 + 带累计时间窗口的手机纯文本提词稿 `.txt`」。

## 3. 最高优先级硬禁忌（首稿即默认遵守）

- 禁止 `array.map` 渲染重复 UI 元素；禁止 `rem`/`vw`/`vh`，一律绝对 `px`；禁止 `overflow: auto/scroll/hidden` 掩盖画布溢出。
- 禁止使用「侧边 `{` / 单边圆角粗边」装饰（如 `borderLeft` 叠圆角或底色），直接用纯色块、细横线或留白分组。
- 禁止冗余 `TopBar` 顶栏、全页品牌角标、彩色 pill 副标、目录里的 `~X min` 预告时间、多余的 `01/02` 序号、中间圆点 `·` 拼接以及同义全大写英文装饰标签。
- 禁止在文本或卡片使用 `opacity < 0.5`（导出 PDF 易产生文字粘连），弱化层级一律用浅灰实色。
- 画布简洁、复杂进台词：单页目标 `<= 160` 中文字，显性边框容器 `<= 4` 个；底部 takeaway 用横线分割且字号足够大（推荐 `28–30px`）。
- 讲软件机制时，优先合成轻量微缩软件界面（DOM 属性、`/dev` 调试台、澄清弹窗、轨迹面板）替代纯文字方块。
- 中文统一使用直角引号 `「」` 和 `『』`，禁用弯引号；禁用宣传腔、企业黑话、居高临下引导词与生造压缩词；严禁泄露内部平台代号、工单 URL 与本机绝对路径。

## 4. 内置可复用验证脚本

位于 [scripts/](./scripts/)，已去除特定项目硬编码，可在任意 `open-slide` 仓库中直接运行：

- 静态工程与索引对齐检查（S01–S08）：
  `node <skill_dir>/scripts/verify-static.mjs --repo <repo_root> [--slide-id <id>]`
- 视觉降噪、中文引号、文风与脱敏检查（T01–T07）：
  `node <skill_dir>/scripts/verify-tone.mjs --repo <repo_root> [--slide-id <id>] [--desensitize-file <json>]`
- 1920×1080 真实 Headless Chrome 渲染检查（R01–R06，输出截图与 `metrics.json`）：
  `node <skill_dir>/scripts/verify-render.mjs --repo <repo_root> [--slide-id <id>] [--url http://localhost:5173]`
- 规则反例自测（验证 S01–S05/S08 与 T01–T07 规则均能拦截真实违规样本且干净样本零误报）：
  `node <skill_dir>/scripts/selftest-verifiers.mjs`
- `style-reference/` PNG 高保真压缩（`pngquant --quality=80-95 --speed 1 --skip-if-larger`，支持 `--dry-run`）：
  `node <skill_dir>/scripts/compress-style-pngs.mjs <target_dir> [--dry-run]`

说明：完整端到端验证规程（Launch / Doctor / Drive / Evidence / Cleanup）与主观视觉/口播复核清单见按需子技能 [subskills/verify-slides/SKILL.md](./subskills/verify-slides/SKILL.md)。`verify-render.mjs` 依赖本地 `open-slide` 开发预览服务（`open-slide dev`）和本机 Chrome 二进制，自动等待 `document.fonts.ready`、使用临时 `--user-data-dir` 并在结束时仅关闭自身子进程 PID；三套脚本均自动兼容单项目 `slides/<id>` 与 Monorepo `projects/openslides/slides/<id>` 两种目录结构。
