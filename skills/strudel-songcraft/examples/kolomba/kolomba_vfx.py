#!/usr/bin/env python3
"""Build a music-theory-driven Hydra VFX block for kolomba_song.js.

Grid (4 columns x 4 rows):
  rows 1-3 = 12 pitch classes laid out on the circle of fifths
             Bb F  C  G
             D  A  E  B
             F# C# G# D#
           -> the 7 notes of D minor / F major are the first 7 cells (a contiguous band);
              when the bridge modulates (Ab major, B major) the lit band visibly shifts.
           per cell brightness:
             key scale tone (current key)          -> dim
             chord tone (current chord, per 8th)   -> bright, colored by harmonic function
             melody note being sung (per 8th)      -> white flash on top
  row 4    = drums: kick | backbeat (clap/snare) | hats | small percussion (rim/cowbell/toms)
             each hit = a 16th-note flash
All timing is written as Strudel mini-notation strings and read by Hydra through H().
"""
import re
from kolomba_gen import (CH, NOTE_PC, midi, INTRO, VERSE, CHORUS, BRIDGE, OUTRO,
                         VERSE_MEL, CHORUS_MEL, BACK_MEL, BRIDGE_MEL)

FIFTHS = ['bb', 'f', 'c', 'g', 'd', 'a', 'e', 'b', 'f#', 'c#', 'g#', 'd#']
CELL_OF_PC = {NOTE_PC[n]: i for i, n in enumerate(FIFTHS)}

def pcs_of(names):
    return {NOTE_PC[n] for n in names}

KEY_DMIN = pcs_of(['d', 'e', 'f', 'g', 'a', 'bb', 'c'])
KEY_AB = pcs_of(['ab', 'bb', 'c', 'db', 'eb', 'f', 'g'])
KEY_B = pcs_of(['b', 'c#', 'd#', 'e', 'f#', 'g#', 'a#'])

# harmonic-function colors (r, g, b)
COL = {
    'T': (0.16, 0.68, 1.0),   # tonic: cyan
    'S': (1.0, 0.62, 0.1),    # subdominant / ii: amber
    'D': (1.0, 0.18, 0.3),    # dominant / secondary dominant: red
    'X': (1.0, 0.3, 0.9),     # chromatic passing / pivot I7: magenta
    'N': (0.3, 1.0, 0.4),     # new tonic after a modulation: green
}
FUNC = {'Dm7': 'T', 'Dm9': 'T', 'FM7': 'T', 'Am7': 'D', 'A7': 'D', 'C7': 'D', 'C': 'D',
        'E7': 'D', 'F7': 'D', 'Gm7': 'S', 'BbM7': 'S', 'Em7b5': 'S',
        'DbM7': 'X', 'CM7': 'X', 'BM7': 'X'}
BRIDGE_FUNC = {'Gm7': 'S', 'C7': 'D', 'FM7': 'N', 'F7': 'X', 'Bbm7': 'S', 'Eb7': 'D',
               'AbM7': 'N', 'Ab7': 'X', 'C#m7': 'S', 'F#7': 'D', 'BM7': 'N', 'B7': 'X',
               'E7': 'D', 'A7': 'D'}
BRIDGE_KEYS = [KEY_DMIN, KEY_DMIN, KEY_AB, KEY_AB, KEY_B, KEY_B, KEY_DMIN, KEY_DMIN]

CHROMA_8THS = ['Dm7', 'DbM7', 'CM7', 'BM7', 'BbM7', 'BbM7', 'A7', 'A7']

def bar_chords_8ths(bar):
    if bar == 'CHROMA':
        return CHROMA_8THS
    a, b = bar
    return [a] * 4 + [b] * 4

# ---------------- timeline: 56 bars ----------------
SECTIONS = [  # (chord bars, main melody bars or None, back melody or None, section name)
    (INTRO, None, None, 'intro'),
    (VERSE, VERSE_MEL, None, 'verse'),
    (CHORUS, CHORUS_MEL, None, 'chorus'),
    (INTRO + INTRO, 'SOLO', None, 'solo'),
    (BRIDGE, BRIDGE_MEL, None, 'bridge'),
    (CHORUS + CHORUS, CHORUS_MEL + CHORUS_MEL, BACK_MEL + BACK_MEL, 'final'),
    (OUTRO, None, None, 'outro'),
]

SOLO = [
    "[d5 ~ f5 a5] [c6 a5 f5 d5] [e5 ~ g5 a5] [c6 ~ a5 ~]",
    "[d6 ~ c6 bb5] [a5 f5 d5 f5] [e5 a5 c6 e6] [d6 c6 a5 ~]",
    "[f5 ~ ~ e5] [d5 ~ c5 d5] [e5 ~ ~ g5] [a5 ~ ~ ~]",
    "[bb5 a5 g5 f5] [d5 f5 g5 bb5] [a5 c#6 e6 g6] [e6 c#6 a5 g5]",
    "[f5 a5 d6 f6] [e6 d6 c6 a5] [g5 a5 c6 e6] [d6 ~ c6 ~]",
    "[bb5 ~ a5 ~] [f5 ~ d5 ~] [c5 e5 a5 c6] [b5 c6 e6 ~]",
    "[d6 ~ ~ ~] [c6 ~ a5 ~] [g5 ~ e5 ~] [c5 ~ d5 e5]",
    "[f5 g5 bb5 d6] [f6 ~ d6 ~] [c#6 ~ e6 ~] [a6 ~ ~ ~]",
]

def solo_8ths(i):
    toks = re.findall(r'[a-g][#b]?\d|~', SOLO[i % 8])
    assert len(toks) == 16
    out = []
    for j in range(0, 16, 2):
        n = toks[j] if toks[j] != '~' else (toks[j + 1] if toks[j + 1] != '~' else None)
        out.append(n)
    return out

def mel_8ths(bar):
    out = []
    for mora, n, l in bar:
        out += [n] * l
    assert len(out) == 8
    return out

bars = []  # per bar: dict(chords8, key, func8, mel8, back8, section, idx)
for chords, mel, back, name in SECTIONS:
    for i, cb in enumerate(chords):
        c8 = bar_chords_8ths(cb)
        if name == 'bridge':
            key = BRIDGE_KEYS[i]
            f8 = [BRIDGE_FUNC[c] for c in c8]
        else:
            key = KEY_DMIN
            f8 = [FUNC[c] for c in c8]
        if mel == 'SOLO':
            m8 = solo_8ths(i)
        elif mel:
            m8 = mel_8ths(mel[i])
        else:
            m8 = [None] * 8
        b8 = mel_8ths(back[i]) if back else [None] * 8
        bars.append(dict(c8=c8, key=key, f8=f8, m8=m8, b8=b8, sec=name, i=i))
assert len(bars) == 56, len(bars)

# ---------------- drums: 16 steps per bar, 4 lanes ----------------
def steps(s):
    return [1 if ch == 'x' else 0 for ch in s.replace(' ', '')]

K4 = steps('x... x... x... x...')
BB = steps('.... x... .... x...')          # clap / snare on 2 & 4
H8 = steps('x.x. x.x. x.x. x.x.')
H16 = steps('xxxx xxxx xxxx xxxx')
RIM = steps('..x. .... ..x. ..x.')         # "~ rim ~ ~ ~ rim ~ rim" in 8ths
BELL = steps('.... ...x .... x...')        # "~ ~ ~ [~ cb] ~ ~ cb ~"
TOMS = steps('.... .... .... xxx.')
K1 = steps('x... .... .... ....')
Z = [0] * 16

def orl(*lanes):
    return [max(v) for v in zip(*lanes)]

def drum_bar(b):
    sec, i = b['sec'], b['i']
    if sec == 'intro':
        return (Z, Z, H8, RIM) if i < 2 else (K4, Z, H8, RIM)
    if sec == 'verse':
        return (K4, BB, H8, orl(RIM, BELL))
    if sec in ('chorus', 'solo', 'final'):
        return (K4, BB, H16, BELL)
    if sec == 'bridge':
        if i < 6:
            return (K4, Z, H8, RIM)
        if i == 6:
            return (K4, Z, H8, orl(RIM, BELL))
        return (K1, Z, Z, TOMS)
    if sec == 'outro':
        if i < 2:
            return (K4, Z, H8, RIM)
        if i == 2:
            return (K1, Z, Z, Z)
        return (Z, Z, Z, Z)
    raise ValueError(sec)

# ---------------- mini-notation helpers ----------------
def fmt(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    return s if s else '0'

def rle_bar(vals):
    toks, prev, n = [], None, 0
    for v in vals + [object()]:
        if v == prev:
            n += 1
        else:
            if prev is not None:
                toks.append(fmt(prev) + (f'!{n}' if n > 1 else ''))
            prev, n = v, 1
    return '[' + ' '.join(toks) + ']'

def song_pattern(per_bar):
    # collapse identical consecutive bars with ! as well
    out, prev, n = [], None, 0
    for b in per_bar + [None]:
        if b == prev:
            n += 1
        else:
            if prev is not None:
                out.append(prev + (f'!{n}' if n > 1 else ''))
            prev, n = b, 1
    return '<' + ' '.join(out) + '>'

# ---------------- build lanes ----------------
key_lane, chord_lane, mel_lane = [], [], []
for cell in range(12):
    pc = NOTE_PC[FIFTHS[cell]]
    kb, cbars, mbars = [], [], []
    for b in bars:
        kb.append(rle_bar([1 if pc in b['key'] else 0] * 8))
        cbars.append(rle_bar([1 if pc in {NOTE_PC[p] for p in CH[c][1]} else 0 for c in b['c8']]))
        mv = []
        for m, bk in zip(b['m8'], b['b8']):
            if m is not None and midi(m) % 12 == pc:
                mv.append(1)
            elif bk is not None and midi(bk) % 12 == pc:
                mv.append(0.55)
            else:
                mv.append(0)
        mbars.append(rle_bar(mv))
    key_lane.append(song_pattern(kb))
    chord_lane.append(song_pattern(cbars))
    mel_lane.append(song_pattern(mbars))

col_lane = []
for ch in range(3):
    col_lane.append(song_pattern([rle_bar([COL[f][ch] for f in b['f8']]) for b in bars]))

drum_lane = []
for lane in range(4):
    drum_lane.append(song_pattern([rle_bar(drum_bar(b)[lane]) for b in bars]))

def js_list(name, items):
    body = ',\n  '.join('"' + s + '"' for s in items)
    return f'const {name} = [\n  {body}\n]'

VFX = f'''// ==================== 乐理驱动的方形色块 (Hydra) ====================
// 4x4 方格. 上三行 = 12 个音名, 按五度圈排列:
//   Bb F  C  G
//   D  A  E  B
//   F# C# G# D#
// D 小调 / F 大调的 7 个音正好是前 7 格; 桥段转到 Ab 大调、B 大调时, 亮起的调式区域会整体移位
// 每格亮度: 当前调式内的音 = 暗亮, 当前和弦音 = 按和声功能着色发光, 正在唱 / solo 的旋律音 = 白色闪亮
// 和声功能配色: 主和弦 = 青, 下属 / ii = 琥珀, 属 / 副属 = 红, 半音经过 / 转调枢纽 I7 = 品红, 转调后的新主和弦 = 绿
// 第四行 = 鼓: 底鼓 | 拍手 + 军鼓 | 踩镲 | 边击 / 牛铃 / 通鼓, 每次击打闪一个十六分音符
await initHydra({{ feedStrudel: 1 }})

{js_list('keyLane', key_lane)}
{js_list('chordLane', chord_lane)}
{js_list('melLane', mel_lane)}
{js_list('drumLane', drum_lane)}
const fnR = H("{col_lane[0]}")
const fnG = H("{col_lane[1]}")
const fnB = H("{col_lane[2]}")

const pos = (i) => [(i % 4 - 1.5) / 4, (Math.floor(i / 4) - 1.5) / 4]
let img = solid(0, 0, 0)
for (let i = 0; i < 12; i++) {{
  const [x, y] = pos(i)
  const k = H(keyLane[i]), c = H(chordLane[i]), m = H(melLane[i])
  const lv = () => 0.06 + 0.12 * k() + 0.62 * c()
  img = img
    .add(shape(4, 0.15, 0.01).scroll(x, y)
      .color(() => fnR() * lv() + 0.8 * m(), () => fnG() * lv() + 0.8 * m(), () => fnB() * lv() + 0.8 * m()))
    .add(shape(4, 0.21, 0.4).scroll(x, y)
      .color(() => fnR() * c(), () => fnG() * c(), () => fnB() * c()), 0.16)
}}
const drumCol = [[1, 1, 1], [1, 0.47, 0.66], [0.6, 0.6, 0.7], [1, 0.93, 0.15]]
for (let d = 0; d < 4; d++) {{
  const [x, y] = pos(12 + d)
  const v = H(drumLane[d])
  const [r, g, b] = drumCol[d]
  img = img
    .add(shape(4, 0.15, 0.01).scroll(x, y)
      .color(() => r * (0.06 + 0.8 * v()), () => g * (0.06 + 0.8 * v()), () => b * (0.06 + 0.8 * v())))
    .add(shape(4, 0.21, 0.4).scroll(x, y)
      .color(() => r * v(), () => g * v(), () => b * v()), 0.16)
}}
img.add(src(s0), 0.5).out()
'''

if __name__ == '__main__':
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    song = open(os.path.join(here, 'kolomba_song.js'), encoding='utf-8').read()
    assert '//__VFX__' in song
    song = song.replace('//__VFX__', VFX.rstrip())
    open(os.path.join(here, 'kolomba_song.js'), 'w', encoding='utf-8').write(song)
    print('VFX chars', len(VFX), 'song lines', len(song.splitlines()), 'song chars', len(song))
    # quick sanity print for a few bars
    for bi in (4, 11, 30, 32):
        b = bars[bi]
        print(bi + 1, b['sec'], b['c8'][0], b['c8'][4], b['f8'][0], b['f8'][4], b['m8'])
