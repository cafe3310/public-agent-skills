// 海鲜市场（ころんば）风格原创曲『ホタテがそらからおりてくる』 132 BPM, D minor
// 和声语汇对照 ChordWiki 实谱:
//   《イワシがつちからはえてくるんだ》: Dm7-Am7 循环, Gm7-C7 / Em7(b5)-A7 二五, FM7-F7 -> BbM7, 平行大七和弦半音下行, 每小节两个和弦
//   《ヤツメ穴》: bVIM7-V7-i7-III7 循环 (这里是 BbM7-A7-Dm7-F7), 桥段每次上行小三度的 ii-V-IM7-I7 连续转调
// 结构: 前奏4 / 主歌8 / 副歌8 / 合成器solo 8 / 桥段8(连续转调) / 双人声副歌16 / 尾奏4 = 56 小节
// 人声旋律用方波 + 三角波 (UTAU 歌词对应的旋律线, 不做元音合成)
setcpm(132/4)

const r = note("~")
const dr = s("~")

// ==================== 和弦 (电钢, 4 音密集排列, 声部就近连接) ====================
$: arrange(
  [4,  note(`{{introC}}`)],
  [8,  note(`{{verseC}}`)],
  [8,  note(`{{chorusC}}`)],
  [8,  note(`{{soloC}}`)],
  [8,  note(`{{bridgeC}}`)],
  [16, note(`{{chorusC}}`)],
  [4,  note(`{{outroC}}`)]
)
  .s("gm_epiano1")
  .clip(0.95)
  .release(0.25)
  .hpf(180)
  .lpf(2600)
  .room(0.3)
  .pan(0.42)
  .color("#ffec27")
  .gain(0.40)

// ==================== 贝斯 (方波 8bit 贝斯 + 正弦低频) ====================
const bassLine = arrange(
  [4,  note(`{{introB}}`)],
  [8,  note(`{{verseB}}`)],
  [8,  note(`{{chorusB}}`)],
  [8,  note(`{{soloB}}`)],
  [8,  note(`{{bridgeB}}`)],
  [16, note(`{{chorusB}}`)],
  [4,  note(`{{outroB}}`)]
)

$: bassLine
  .s("square")
  .lpf(1100)
  .attack(0.005).decay(0.12).sustain(0.5).release(0.05)
  .clip(0.85)
  .color("#ff004d")
  .gain(0.16)

$: bassLine
  .transpose(-12)
  .s("sine")
  .clip(0.9)
  .color("#7e2553")
  .gain(0.30)

// ==================== 8bit 和弦琶音 (前奏 / 副歌) ====================
$: arrange(
  [4,  note(`{{introA}}`)],
  [8,  r],
  [8,  note(`{{chorusA}}`)],
  [8,  r],
  [8,  r],
  [16, note(`{{chorusA}}`)],
  [4,  r]
)
  .s("square")
  .hpf(900)
  .attack(0.002).decay(0.06).sustain(0).release(0.03)
  .delay(0.2).delaytime(0.227).delayfeedback(0.25)
  .pan(0.68)
  .color("#29adff")
  .gain(0.055)

// ==================== 主唱旋律 (方波 + 三角波, 无颤音) ====================
const mainVox = arrange(
  [4,  r],
  [8,  note(`{{verseVn}}`)],
  [8,  note(`{{chorusVn}}`)],
  [8,  r],
  [8,  note(`{{bridgeVn}}`)],
  [16, note(`{{chorusVn}}`)],
  [4,  r]
)

$: mainVox
  .s("square")
  .attack(0.01).decay(0.1).sustain(0.85).release(0.06)
  .clip(0.92)
  .hpf(160)
  .lpf(3200)
  .delay(0.15).delaytime(0.227).delayfeedback(0.2)
  .room(0.25)
  .pan(0.52)
  .color("#fff1e8")
  .gain(0.26)

$: mainVox
  .s("triangle")
  .clip(0.92)
  .lpf(2500)
  .pan(0.52)
  .color("#fff1e8")
  .gain(0.26)

// ==================== 第二人声 (最后副歌同时唱另一首歌, 对应原作双人声) ====================
$: arrange(
  [36, r],
  [16, note(`{{backVn}}`)],
  [4,  r]
)
  .s("sawtooth")
  .attack(0.01).decay(0.1).sustain(0.8).release(0.06)
  .clip(0.92)
  .hpf(180)
  .lpf(1800)
  .room(0.3)
  .pan(0.30)
  .color("#ff77a8")
  .gain(0.16)

// ==================== 合成器 solo (方波主音, 间奏 8 小节) ====================
$: arrange(
  [20, r],
  [8, note(`<
    [[d5 ~ f5 a5] [c6 a5 f5 d5] [e5 ~ g5 a5] [c6 ~ a5 ~]]
    [[d6 ~ c6 bb5] [a5 f5 d5 f5] [e5 a5 c6 e6] [d6 c6 a5 ~]]
    [[f5 ~ ~ e5] [d5 ~ c5 d5] [e5 ~ ~ g5] [a5 ~ ~ ~]]
    [[bb5 a5 g5 f5] [d5 f5 g5 bb5] [a5 c#6 e6 g6] [e6 c#6 a5 g5]]
    [[f5 a5 d6 f6] [e6 d6 c6 a5] [g5 a5 c6 e6] [d6 ~ c6 ~]]
    [[bb5 ~ a5 ~] [f5 ~ d5 ~] [c5 e5 a5 c6] [b5 c6 e6 ~]]
    [[d6 ~ ~ ~] [c6 ~ a5 ~] [g5 ~ e5 ~] [c5 ~ d5 e5]]
    [[f5 g5 bb5 d6] [f6 ~ d6 ~] [c#6 ~ e6 ~] [a6 ~ ~ ~]]
  >`)],
  [28, r]
)
  .s("square")
  .attack(0.003).decay(0.12).sustain(0.4).release(0.05)
  .clip(0.9)
  .lpf(3800)
  .delay(0.18).delaytime(0.227).delayfeedback(0.25)
  .room(0.25)
  .pan(0.6)
  .color("#00e436")
  .gain(0.12)

// ==================== 鼓组 (TR-909 四拍底鼓 + TR-808 牛铃/边击等小件打击乐) ====================
const hats8  = s("hh*8").bank("RolandTR909").gain(".10 .05 .14 .05").pan(0.6)
const hats16 = s("hh*16").bank("RolandTR909").gain(".09 .04 .13 .04").pan(0.6)
const kick   = s("bd*4").bank("RolandTR909").gain(0.42)
const clap   = s("[~ cp]*2").bank("RolandTR909").gain(0.24)
const snare  = s("[~ sd]*2").bank("RolandTR909").gain(0.20)
const ohat   = s("[~ oh]*4").bank("RolandTR909").gain(0.09).pan(0.62)
const bell   = s("~ ~ ~ [~ cb] ~ ~ cb ~").bank("RolandTR808").gain(0.12).pan(0.38)
const rim    = s("~ rim ~ ~ ~ rim ~ rim").bank("RolandTR808").gain(0.16).pan(0.45)

const introD = arrange(
  [2, stack(hats8, rim)],
  [2, stack(kick, hats8, rim)]
)
const verseD  = stack(kick, clap.gain(0.18), hats8, rim, bell)
const chorusD = stack(kick, clap, snare, hats16, ohat, bell)
const bridgeD = arrange(
  [6, stack(kick, hats8, rim)],
  [1, stack(kick, hats8, rim, bell)],
  [1, stack(s("bd ~ ~ ~").bank("RolandTR909").gain(0.42), s("~ ~ ~ [ht mt lt ~]").bank("RolandTR909").gain(0.26))]
)
const crash = s("cr").bank("RolandTR909").gain(0.18)
const outroD = arrange(
  [2, stack(kick, hats8, rim)],
  [1, s("bd ~ ~ ~").bank("RolandTR909").gain(0.38)],
  [1, dr]
)

$: arrange(
  [4,  introD],
  [8,  verseD],
  [8,  chorusD],
  [8,  chorusD],
  [8,  bridgeD],
  [16, chorusD],
  [4,  outroD]
).color("#83769c")

$: arrange(
  [12, dr], [1, crash], [7, dr],
  [1, crash], [15, dr],
  [1, crash], [7, dr], [1, crash], [7, dr],
  [4, dr]
).color("#c2c3c7")

// ==================== 可视化 (海鲜市场 PV 风: 黑底 + 方框网格 + 发声时填满) ====================
// 每个不同的音高 / 鼓件占一行 (fold), 未发声的音符只画框线, 正在发声的填满成实心方块
// 颜色按轨道区分 (PICO-8 复古调色板): 白=主唱 粉=第二人声 黄=电钢 青=8bit琶音 绿=solo 红=贝斯 灰紫=鼓
all(x => x
  .punchcard({
    background: "#000000",
    cycles: 2,
    playhead: 0.5,
    fold: 1,
    fill: 0,
    stroke: 1,
    fillActive: 1,
    strokeActive: 1,
    colorizeInactive: 1,
    playheadColor: "#ffffff"
  })
)

//__VFX__
