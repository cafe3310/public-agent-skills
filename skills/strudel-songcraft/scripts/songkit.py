#!/usr/bin/env python3
"""songkit: style-agnostic helpers for building Strudel songs from music-theory data.

What it gives you (nothing here is tied to a particular style):
  - chord symbol parsing  (Chord, parse_chord)         "Dm7", "BbM7", "G7/B", "C#m7b5", "Fadd9" ...
  - close-position voicing with smooth voice leading  (Voicer)
  - bass note picking                                  (bass_notes)
  - melody bars written as (syllable, note, eighths)   (bar, bar_mini, bar_eighths)
  - theory self-checks                                 (check_melody)
  - mini-notation helpers for long <...> sequences     (rle_bar, song_pattern, cyc)
  - a Hydra VFX block driven by the same data          (vfx_js)

Typical use: see examples/skeleton/song.py.
Unknown chord qualities raise ValueError on purpose: add them to QUALITIES instead of guessing.
"""
import re

# ------------------------------------------------------------------ pitch basics
LETTER_PC = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
SHARP_NAMES = ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']
FLAT_NAMES = ['c', 'db', 'd', 'eb', 'e', 'f', 'gb', 'g', 'ab', 'a', 'bb', 'b']


def name_to_pc(name):
    """'c#' -> 1, 'bb' -> 10, 'e' -> 4 (octave-less pitch class)."""
    n = name.lower()
    pc = LETTER_PC[n[0]]
    for ch in n[1:]:
        pc += 1 if ch == '#' else (-1 if ch == 'b' else 0)
    return pc % 12


def midi(note):
    """'c#4' -> 61."""
    m = re.fullmatch(r'([a-g][#b]*)(-?\d)', note.lower())
    if not m:
        raise ValueError(f'bad note name: {note!r}')
    return (int(m.group(2)) + 1) * 12 + name_to_pc(m.group(1))


def pc_of(note):
    return midi(note) % 12


# ------------------------------------------------------------------ chords
# suffix -> intervals in semitones from the root (order = stacking order, root first)
QUALITIES = {
    '': [0, 4, 7], 'm': [0, 3, 7], 'dim': [0, 3, 6], 'aug': [0, 4, 8],
    'sus2': [0, 2, 7], 'sus4': [0, 5, 7],
    '6': [0, 4, 7, 9], 'm6': [0, 3, 7, 9],
    '7': [0, 4, 7, 10], 'M7': [0, 4, 7, 11], 'm7': [0, 3, 7, 10], 'mM7': [0, 3, 7, 11],
    'm7b5': [0, 3, 6, 10], 'dim7': [0, 3, 6, 9], '7sus4': [0, 5, 7, 10], 'aug7': [0, 4, 8, 10],
    'add9': [0, 4, 7, 2], 'madd9': [0, 3, 7, 2],
    '9': [0, 4, 7, 10, 2], 'M9': [0, 4, 7, 11, 2], 'm9': [0, 3, 7, 10, 2],
    '7b9': [0, 4, 7, 10, 1], '7#9': [0, 4, 7, 10, 3], '7b13': [0, 4, 7, 10, 8],
    '11': [0, 4, 7, 10, 2, 5], 'm11': [0, 3, 7, 10, 2, 5], '13': [0, 4, 7, 10, 2, 9],
}
ALIASES = {
    'maj': '', 'M': '', 'min': 'm', '-': 'm',
    'maj7': 'M7', 'Maj7': 'M7', 'Δ': 'M7', 'Δ7': 'M7',
    'min7': 'm7', '-7': 'm7', 'ø': 'm7b5', 'ø7': 'm7b5', 'm7-5': 'm7b5', 'min7b5': 'm7b5',
    'dom7': '7', 'o': 'dim', 'o7': 'dim7', '+': 'aug', 'maj9': 'M9', 'Maj9': 'M9', 'min9': 'm9',
}
_CHORD_RE = re.compile(r'^([A-Ga-g][#b]?)([^/]*)(?:/([A-Ga-g][#b]?))?$')


class Chord:
    def __init__(self, sym, root, quality, pcs, bass_pc):
        self.sym, self.root, self.quality = sym, root.lower(), quality
        self.pcs = pcs            # pitch classes in stacking order, root first
        self.root_pc = pcs[0]
        self.bass_pc = bass_pc    # differs from root_pc for slash chords

    def names(self, spell=None):
        """Note names (no octave). spell='flat'|'sharp'|None(auto from the root's spelling)."""
        if spell is None:
            spell = 'flat' if ('b' in self.root[1:] or self.root == 'f') else 'sharp'
        table = FLAT_NAMES if spell == 'flat' else SHARP_NAMES
        return [table[p] for p in self.pcs]

    def __repr__(self):
        return f'Chord({self.sym})'


def parse_chord(sym):
    s = sym.strip().replace('(', '').replace(')', '')
    m = _CHORD_RE.match(s)
    if not m:
        raise ValueError(f'cannot parse chord {sym!r}')
    root, suffix, slash = m.group(1), m.group(2), m.group(3)
    q = suffix if suffix in QUALITIES else ALIASES.get(suffix)
    if q is None or q not in QUALITIES:
        raise ValueError(f'unknown chord quality {suffix!r} in {sym!r}; add it to QUALITIES/ALIASES')
    rpc = name_to_pc(root)
    pcs = [(rpc + i) % 12 for i in QUALITIES[q]]
    return Chord(sym, root, q, pcs, name_to_pc(slash) if slash else rpc)


def as_chord(c):
    return c if isinstance(c, Chord) else parse_chord(c)


# ------------------------------------------------------------------ voicing
class Voicer:
    """Close-position voicings inside [lo, hi], choosing the inversion that moves least from the previous chord."""

    def __init__(self, lo='e3', hi='g4', center='b3', spell=None):
        self.lo, self.hi, self.center, self.spell = midi(lo), midi(hi), midi(center), spell
        self.prev = None

    def voice(self, chord):
        chord = as_chord(chord)
        pcs = list(chord.pcs)
        for attempt in (pcs, [p for i, p in enumerate(pcs) if i != 2] if len(pcs) > 4 else None):
            if attempt is None:
                continue
            best = self._best(attempt, chord)
            if best:
                self.prev = best[1]
                return best[2]
        raise ValueError(f'no voicing of {chord.sym} fits {self.lo}-{self.hi}; widen the range')

    def _best(self, pcs, chord):
        table = FLAT_NAMES if (self.spell or ('flat' if ('b' in chord.root[1:] or chord.root == 'f') else 'sharp')) == 'flat' else SHARP_NAMES
        best = None
        for start_oct in range(1, 6):
            for i in range(len(pcs)):
                rot = pcs[i:] + pcs[:i]
                ms, last, o = [], None, start_oct
                for p in rot:
                    m = o * 12 + 12 + p
                    while last is not None and m <= last:
                        m += 12
                    ms.append(m)
                    last = m
                if ms[0] < self.lo or ms[-1] > self.hi:
                    continue
                cost = 0 if self.prev is None else sum(min(abs(a - b) for b in self.prev) for a in ms)
                cost += abs(sum(ms) / len(ms) - self.center) * 0.3
                if best is None or cost < best[0]:
                    names = [f'{table[m % 12]}{m // 12 - 1}' for m in ms]
                    best = (cost, ms, names)
        return best


def bass_notes(chord, lo='d2', hi='c#3'):
    """(low, high) octave pair of the bass note (slash bass if given, else the root) inside [lo, hi]."""
    chord = as_chord(chord)
    table = FLAT_NAMES if ('b' in chord.root[1:] or chord.root == 'f') else SHARP_NAMES
    name = table[chord.bass_pc]
    for o in range(0, 5):
        if midi(lo) <= midi(f'{name}{o}') <= midi(hi):
            return f'{name}{o}', f'{name}{o + 1}'
    raise ValueError(f'bass note {name} not in {lo}-{hi}')


# ------------------------------------------------------------------ melody
REST = None


def bar(*items):
    """A melody bar: items are (syllable, note_or_None, eighths). Must total 8 eighths (4/4)."""
    total = sum(n for _, _, n in items)
    if total != 8:
        raise ValueError(f'bar totals {total} eighths, expected 8: {items}')
    return list(items)


def bar_eighths(b):
    """Per-eighth note list of length 8 (a held note repeats; None = rest)."""
    out = []
    for _, note, n in b:
        out += [note] * n
    return out


def bar_mini(b):
    """Strudel mini-notation for one bar, e.g. [a4@2 ~ ~ g4]."""
    toks = []
    for _, note, n in b:
        if note is None:
            toks += ['~'] * n
        else:
            toks.append(note + (f'@{n}' if n > 1 else ''))
    return '[' + ' '.join(toks) + ']'


def bar_syllables(b):
    return [s for s, _, _ in b]


DEGREE = {0: 'root', 1: 'b9', 2: '9', 3: '#9/m3', 4: '3', 5: '11', 6: '#11/b5', 7: '5', 8: 'b13', 9: '13', 10: 'b7', 11: 'maj7'}


def check_melody(name, melody_bars, chord_bars8, strong=(0, 2, 4, 6), verbose=True):
    """List melody notes on strong eighths that are not chord tones, with their degree over the chord.
    chord_bars8[i] is a list of 8 chord symbols/Chords (one per eighth). Returns [(bar, slot, note, chord, degree)].
    This is a review aid, not a pass/fail test: 9/11/13 are normal tensions, a b9 over a major chord may not be."""
    found = []
    for bi, (b, cs) in enumerate(zip(melody_bars, chord_bars8)):
        notes = bar_eighths(b)
        for slot in strong:
            n = notes[slot]
            if n is None:
                continue
            ch = as_chord(cs[slot])
            if pc_of(n) not in ch.pcs:
                deg = DEGREE[(pc_of(n) - ch.root_pc) % 12]
                found.append((bi + 1, slot, n, ch.sym, deg))
                if verbose:
                    print(f'  {name} bar{bi + 1} slot{slot}: {n} over {ch.sym} -> {deg}')
    return found


# ------------------------------------------------------------------ mini-notation helpers
def fmt(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    return s if s else '0'


def rle_bar(vals):
    """[1,1,1,0] -> '[1!3 0]' (run-length with Strudel's !n)."""
    toks, prev, n = [], None, 0
    for v in list(vals) + [object()]:
        if v == prev:
            n += 1
        else:
            if prev is not None:
                toks.append(fmt(prev) + (f'!{n}' if n > 1 else ''))
            prev, n = v, 1
    return '[' + ' '.join(toks) + ']'


def song_pattern(per_bar):
    """List of per-bar strings -> '<bar bar!3 ...>' with identical consecutive bars merged."""
    out, prev, n = [], None, 0
    for b in list(per_bar) + [None]:
        if b == prev:
            n += 1
        else:
            if prev is not None:
                out.append(prev + (f'!{n}' if n > 1 else ''))
            prev, n = b, 1
    return '<' + ' '.join(out) + '>'


def cyc(bars):
    """Bars (one mini-notation string each) -> a <...> sequence, one bar per cycle, one per line."""
    return '<\n  ' + '\n  '.join(bars) + '\n>'


def steps_to_mini(steps, name, rest='~'):
    """[1,0,0,0, ...] (16 sixteenths) -> 'bd ~ ~ ~ ...' so drum audio and drum lights come from one list."""
    return ' '.join(name if s else rest for s in steps)


def steps_from_str(s):
    """'x... x... x... x...' -> 16-step list."""
    return [1 if ch == 'x' else 0 for ch in s.replace(' ', '')]


# ------------------------------------------------------------------ VFX
FIFTHS = ['bb', 'f', 'c', 'g', 'd', 'a', 'e', 'b', 'f#', 'c#', 'g#', 'd#']
CHROMATIC = ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']
LAYOUTS = {'fifths': FIFTHS, 'chromatic': CHROMATIC}

# colour per harmonic-function label (r, g, b in 0..1). Labels are yours to define per style.
DEFAULT_PALETTE = {
    'T': (0.16, 0.68, 1.0),   # tonic
    'S': (1.0, 0.62, 0.1),    # subdominant / pre-dominant
    'D': (1.0, 0.18, 0.3),    # dominant / secondary dominant
    'X': (1.0, 0.3, 0.9),     # chromatic passing / pivot
    'N': (0.3, 1.0, 0.4),     # new tonic after a modulation
}
DEFAULT_DRUM_COLORS = [(1, 1, 1), (1, 0.47, 0.66), (0.6, 0.6, 0.7), (1, 0.93, 0.15)]


def scale_pcs(tonic, mode='major'):
    """Pitch-class set of a scale, e.g. scale_pcs('d','minor'). Modes: major, minor (natural), dorian, mixolydian, lydian, phrygian."""
    steps = {'major': [0, 2, 4, 5, 7, 9, 11], 'minor': [0, 2, 3, 5, 7, 8, 10], 'dorian': [0, 2, 3, 5, 7, 9, 10],
             'mixolydian': [0, 2, 4, 5, 7, 9, 10], 'lydian': [0, 2, 4, 6, 7, 9, 11], 'phrygian': [0, 1, 3, 5, 7, 8, 10]}[mode]
    t = name_to_pc(tonic)
    return {(t + s) % 12 for s in steps}


def half_bar(a, b=None):
    """Eight per-eighth chord symbols for a bar with one chord (a) or two (a then b)."""
    return [a] * 8 if b is None else [a] * 4 + [b] * 4


def vfx_js(bars, layout='fifths', palette=None, drum_colors=None, glue=0.5):
    """Hydra block that reads lanes generated from `bars`.

    bars: list of dicts, one per bar, in playing order:
      c8    8 chord symbols (one per eighth)            e.g. half_bar('Dm7','G7')
      key   set of pitch classes of the current key     e.g. scale_pcs('d','minor')
      f8    8 function labels (keys of palette)         e.g. ['T']*4 + ['D']*4
      m8    8 lead notes or None                        e.g. bar_eighths(melody_bar)
      b8    8 second-voice notes or None (optional)
      drums 4 lists of 16 ints: lane0..lane3 (default meaning: kick, backbeat, hats, percussion)
    The picture: 12 pitch-class cells (order from `layout`) plus 4 drum cells, as a 4x4 grid.
    Cell brightness = in key (dim) / chord tone (lit in the function colour) / sung note (white flash).
    """
    palette = palette or DEFAULT_PALETTE
    drum_colors = drum_colors or DEFAULT_DRUM_COLORS
    order = LAYOUTS[layout] if isinstance(layout, str) else layout
    key_lane, chord_lane, mel_lane = [], [], []
    for cell in range(12):
        pc = name_to_pc(order[cell])
        kb, cb, mb = [], [], []
        for b in bars:
            kb.append(rle_bar([1 if pc in b['key'] else 0] * 8))
            cb.append(rle_bar([1 if pc in as_chord(c).pcs else 0 for c in b['c8']]))
            mv = []
            for m, bk in zip(b['m8'], b.get('b8') or [None] * 8):
                if m is not None and pc_of(m) == pc:
                    mv.append(1)
                elif bk is not None and pc_of(bk) == pc:
                    mv.append(0.55)
                else:
                    mv.append(0)
            mb.append(rle_bar(mv))
        key_lane.append(song_pattern(kb))
        chord_lane.append(song_pattern(cb))
        mel_lane.append(song_pattern(mb))
    col = [song_pattern([rle_bar([palette[f][ch] for f in b['f8']]) for b in bars]) for ch in range(3)]
    drum_lane = [song_pattern([rle_bar(b['drums'][lane]) for b in bars]) for lane in range(4)]

    def js_list(name, items):
        return f'const {name} = [\n  ' + ',\n  '.join('"' + s + '"' for s in items) + '\n]'

    dc = ', '.join('[' + ', '.join(fmt(x) for x in c) + ']' for c in drum_colors)
    return f'''await initHydra({{ feedStrudel: 1 }})

{js_list('keyLane', key_lane)}
{js_list('chordLane', chord_lane)}
{js_list('melLane', mel_lane)}
{js_list('drumLane', drum_lane)}
const fnR = H("{col[0]}")
const fnG = H("{col[1]}")
const fnB = H("{col[2]}")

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
const drumCol = [{dc}]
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
img.add(src(s0), {fmt(glue)}).out()
'''
