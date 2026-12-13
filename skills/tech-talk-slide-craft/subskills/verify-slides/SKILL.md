---
name: verify-slides
description: >-
  On-demand subskill of tech-talk-slide-craft for end-to-end verification of open-slide decks.
  Covers Launch, Doctor, tiered Drive (typecheck, static constraints S01-S08, copy/tone/desensitize
  T01-T07, and real 1920x1080 Headless Chrome render checks R01-R06), Evidence inspection, safe
  Cleanup, counterexample self-tests, and subjective visual/spoken-notes review rubrics.
license: Apache-2.0
author: github/cafe3310
depends_on_skill:
  - tech-talk-slide-craft
  - openslide
depends_on_binary:
  - node
  - npx
  - curl
---

# 子技能：幻灯片端到端验证与视觉复核（`verify-slides`）

本子技能隶属 `tech-talk-slide-craft`，在完成初稿、每批结构或文案修改、以及封板导出前按需加载，用来对任意 `open-slide` 仓库执行「确定性脚本门禁 + 1920×1080 真实浏览器渲染取证 + 主观视觉与口播复核」。

内置脚本位于上级目录 `../../scripts/`，同时兼容两种仓库布局：

- 单项目布局：`<repo_root>/slides/<slide-id>/index.tsx`
- Monorepo 布局：`<repo_root>/projects/openslides/slides/<slide-id>/index.tsx`

当仓库内只有一个 Deck 时可省略 `--slide-id`；存在多个 Deck 时显式传入 `--slide-id <id>`（或设置环境变量 `SLIDE_ID`）。下文 `<skill_dir>` 指 `tech-talk-slide-craft` 根目录。

## 1. Launch（启动本地预览服务）

静态与文风检查不依赖浏览器；执行渲染检查前，先在后台启动 `open-slide` Vite 预览服务（避免弹窗阻塞）：

- 单项目仓库：

```bash
cd <repo_root>
rm -f node_modules/.open-slide/server.json
npm run dev
```

- Monorepo 仓库（`projects/openslides/`）：

```bash
cd <repo_root>/projects/openslides
rm -f node_modules/.open-slide/server.json
npm run dev
```

就绪条件：`http://localhost:5173/s/<slide-id>/preview?p=1` 返回 HTTP 200。如果 `5173` 端口已被占用，记录实际端口并在后续命令中通过 `--url http://localhost:<port>`（或环境变量 `SLIDE_URL`）传入。

## 2. Doctor（只读环境就绪检查）

在调用 Headless Chrome 渲染检查前，先确认预览服务与本机 Chrome 二进制均可用：

```bash
curl -sf -o /dev/null http://localhost:5173/s/<slide-id>/preview?p=1 && echo "PREVIEW_OK"
CHROME="${CHROME_BIN:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
test -x "$CHROME" && echo "CHROME_OK"
```

在 Linux 或自定义路径环境中，通过 `--chrome <path>` 或 `CHROME_BIN=<path>` 指定 Chromium / Google Chrome 可执行文件。

## 3. Drive（分层执行验证门禁）

### 3.1 快速门禁（无需浏览器）

在仓库（或 `projects/openslides`）目录执行类型检查，再运行静态工程约束（S01–S08）与文案/文风/脱敏检查（T01–T07）：

```bash
npm run typecheck
node <skill_dir>/scripts/verify-static.mjs --repo <repo_root> --slide-id <slide-id>
node <skill_dir>/scripts/verify-tone.mjs --repo <repo_root> --slide-id <slide-id>
```

如果项目有额外脱敏词表（例如内部平台代号、客户名、未公开项目名），准备一个 JSON 数组文件并通过 `--desensitize-file <path>` 传入（数组元素可为字符串或 `{ "pattern": "...", "flags": "i", "label": "..." }`）：

```bash
node <skill_dir>/scripts/verify-tone.mjs \
  --repo <repo_root> \
  --slide-id <slide-id> \
  --desensitize-file <desensitize.json>
```

### 3.2 完整渲染门禁（1920×1080 真实 Headless Chrome）

检查真实视口下的画布滚动溢出、元素越界（R01）、孤儿换行（R02）、正文字号下限（R03）、单页中文字数密度（R04）、显性边框容器数（R05）以及单边圆角粗边装饰（R06）：

```bash
node <skill_dir>/scripts/verify-render.mjs \
  --repo <repo_root> \
  --slide-id <slide-id> \
  --url http://localhost:5173
```

常用可选参数：

- `--out <dir>`：自定义截图与指标输出目录（默认为 `<repo_root>/verifiers/evidence/latest`）。
- `--strict-density 1`（或 `STRICT_DENSITY=1`）：将单页字数超阈值与边框数超阈值从告警升级为失败退出码。
- `--chrome <path>`：指定 Chrome 二进制路径。

### 3.3 规则反例自测

修改 `verify-static.mjs`、`verify-tone.mjs` 或 `deck-parser.mjs` 后，运行内置反例自测确认每条规则仍能准确拦截违规样本且干净样本零误报：

```bash
node <skill_dir>/scripts/selftest-verifiers.mjs
```

## 4. Evidence（检查截图与指标证据）

运行 `verify-render.mjs` 后，输出目录（默认 `verifiers/evidence/latest/`）会留存两类证据，供人工或 Agent 逐页复核：

- `p01.png` ... `pNN.png`：按 `export default` 顺序逐页截取的 1920×1080 真实渲染图（已等待 `document.fonts.ready`）。
- `metrics.json`：逐页记录 `scrollOverflowX/Y`、越界元素清单、孤儿换行节点、最小字号、渲染中文字数、`notes` 长度、边框容器数与单边装饰检测结果。

建议将 `verifiers/evidence/` 加入目标仓库的 `.gitignore`，避免每次实跑截图进入 Git 历史。

## 5. Cleanup（进程与临时目录安全回收）

`verify-render.mjs` 通过 Node 内置 `fetch` 与 `WebSocket` 在临时随机端口启动隔离的 Headless Chrome（使用 `os.tmpdir()` 下的独立 `--user-data-dir`），并在 `finally` 中仅终止自身拉起的子进程 PID 并清理临时配置目录，同时保留截图与 `metrics.json` 证据。

操作纪律：严禁使用 `pkill` 或按进程名清理 Chrome，避免误杀用户正在使用的浏览器窗口。验证结束后如需关闭预览服务，仅停止启动预览的对应终端或后台任务。

## 6. 主观视觉与口播台词复核清单

脚本门禁通过后，结合 `p01.png` ... `pNN.png` 与 `export const notes` 做一轮主观复核，覆盖脚本无法判断的设计与语感问题。

### 6.1 布局简洁度、去框留白与软件界面合成

- 一眼一个焦点：观众 3 秒内应能看懂本页唯一要传达的结论或结构，而不是阅读成段文字。
- 画布留锚点、细节进台词：当画布出现超过 2 行的完整解释段落，且 `notes` 里重复讲了一遍时，优先删减画布长句，把因果推理与案例细节留给口播。
- 去多余框线与底色：能靠留白、对齐和字号层级表达分组的区域，不强行套带边框卡片；避免连续 3 页以上重复完全相同的「标题 + 三卡片 + 底部条」模板。
- 去装饰性同义英文标签：中文标题已经表达清楚时，删除角落或底部的同义全大写英文角标。
- 讲软件机制优先合成微缩界面：讲解交互流程、调试台、澄清弹窗、轨迹侧栏、代码检查或审批流时，优先用轻量拟真软件界面替代泛泛的矩形框加箭头。

### 6.2 中文工程文风与口播台词语气

- 平视的工程师同行交流：客观交代架构、边界、真实代价和可验证现象，不做布道者，不喊口号，不制造焦虑，不对自家项目做商业吹捧。
- 留有余地的条件判断：优先使用「倒也不是……，但……」「不妨理解为……」「大概率……」「往往是因为……」等限定表述，避免绝对化断言。
- 清理残留表达问题：配合 `verify-tone.mjs` 复查 AI 腔过渡词、战争隐喻、企业黑话、高密度名词叠加压缩词，以及高频破折号和机械排比。
- 画布与 `notes` 分工：画布放短句、结构标签、对比词与图示；超过 25–30 字的推演与故事放进 `export const notes`。台词读出声应顺口自然，需保留备查事实或数据时采用「口播主干 + `---` 分隔线 + 备查要点」结构；画布上的缩写或数字应在台词中补齐口径与对比前提。

### 6.3 复核输出格式

逐页巡检后，仅针对有问题的页面按页码列出：

- 页码与对应文件路径
- 观察到的问题（画布过密、边框过多、可改为软件界面示意、文风偏硬或口播缺口径）
- 具体改动建议（移入台词的原句、可移除的边框或建议替换的界面草图）
