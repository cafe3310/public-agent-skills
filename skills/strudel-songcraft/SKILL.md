---
name: strudel-songcraft
description: >-
  依据乐理在 https://strudel.cc/ 为任意风格构建完整小曲子，并做与和声、调式、旋律、鼓点一致的可视化（VFX）。
  内容包括：把目标风格写成带依据的乐理参数表；按由细到粗的顺序（单首实谱、同一创作者、风格圈、通论、画面参考）找参考并核对；
  用数据和生成脚本写和弦、旋律、鼓型并做乐理自查；让声音与画面共用同一份数据；与浏览器子代理和用户交接。
  适用于用户要求用 Strudel 写歌、模仿某个创作者或风格作曲、给 Strudel 曲子做 VFX、
  修改已有 Strudel 曲子的和声、旋律与混音时。
license: Apache-2.0
author: github/cafe3310
depends_on_skill:
  - agent-browser
depends_on_binary:
  - python3
---

# 依据乐理做曲子与 VFX

这个技能不绑定任何一种风格。流程是：把风格拆成乐理参数，每个参数都要有依据；到参考里核对这些参数；把参数写成数据，由脚本生成声音和画面；每一轮只改用户指出的问题。

## 1. 按需读取

- 用户给了风格、创作者或曲目，要先写参数表：
  读取 [references/style-brief-template.md](./references/style-brief-template.md)
- 要查参考、核对参数，或不知道去哪个网站找：
  读取 [references/reference-hierarchy.md](./references/reference-hierarchy.md)
- 要把参数写成和弦、旋律、节奏、混音：
  读取 [references/theory-to-song.md](./references/theory-to-song.md)
- 要给曲子做可视化：
  读取 [references/music-vfx.md](./references/music-vfx.md)
- 要让浏览器子代理加载代码、验证，或请用户处理验证页、导出：
  读取 [references/workflow-and-handoff.md](./references/workflow-and-handoff.md)
- 写 Strudel 代码时遇到语法、音色、设置方面的问题：
  读取 [references/strudel-notes.md](./references/strudel-notes.md)

## 2. 脚本与示例

- [scripts/songkit.py](./scripts/songkit.py)：与风格无关的工具库。解析和弦符号、就近连接的和弦声部、低音、旋律小节（音节、音高、时值）、旋律自查、长序列的 mini-notation 辅助，以及从同一份数据生成 Hydra 可视化。
- [examples/skeleton/song.py](./examples/skeleton/song.py)：最小的完整例子。从数据到 Strudel 代码到可视化，换风格时复制这个目录，改数据。
- [examples/kolomba/](./examples/kolomba/)：一个具体风格的案例，含当时查到的参考结论（`NOTES.md`）、生成脚本和结果。是历史记录，不是新风格的起点。

## 3. 做法

1. 写参数表：调性与调式、和声节奏、和弦词汇、和弦功能、低音线条、转调方式、曲式、节奏骨架、音色、人声编排、画面语汇。每项写依据，没有依据的标「待查」。
2. 按由细到粗的顺序查「待查」项，并用下一级核对上一级的结论。搜索摘要只当线索。
3. 把曲子写成数据，用脚本生成 Strudel 代码，运行乐理自查。
4. 画面从同一份数据生成；画面上的每个变化都要对应一条乐理含义。
5. 交给浏览器子代理加载并验证，听感由用户判断。
6. 每轮只改用户指出的问题：改数据或模板，重新生成，不在编辑器里手改。

## 4. 必须遵守

- 用户说风格不对时，先怀疑自己对这个风格的参数假设（和声、转调、节奏），去查更细一级的参考；不要在原有写法上继续微调。
- 越复杂不等于越像。先复现参考里实际用到的手法，再考虑添加。
- 摘要里的和弦、BPM、调性写成确定事实之前，要用实谱或一手资料核对；读不到就写明是推断。
- 遇到 Cloudflare、CAPTCHA 等验证页，停下，请用户在浏览器面板里自己完成，不要绕过。
- 我听不到曲子，不对音量和音色的听感下结论，只报告改了什么。
