#!/usr/bin/env python3
"""Generate a ころんば-style Strudel song from explicit chords + lyric melody.

Harmony vocabulary taken from verified ChordWiki sheets:
  - イワシがつちからはえてくるんだ (135bpm, Dm): Dm7-Am7 vamp, Gm7-C7 / Em7(b5)-A7 ii-V,
    FM7-F7 -> BbM7 (I7 as V/IV), chromatic parallel-maj7 descent Dm7-DbM7-CM7-BM7-A7,
    2 chords per bar, dual vocals singing two different songs at once in the last chorus.
  - ヤツメ穴 (130bpm, C#m): AM7-G#7-C#m7-E7 loop (bVI-V-i-III7),
    bridge = chain of ii-V-IM7-I7 rising a minor third each time.
Everything here is transposed / recombined; melody and lyrics are original.
"""
import re

NOTE_PC = {'c':0,'c#':1,'db':1,'d':2,'d#':3,'eb':3,'e':4,'f':5,'f#':6,'gb':6,
           'g':7,'g#':8,'ab':8,'a':9,'a#':10,'bb':10,'b':11,'cb':11,'fb':4}

def midi(n):
    m = re.fullmatch(r'([a-g][#b]?)(\d)', n)
    return (int(m.group(2)) + 1) * 12 + NOTE_PC[m.group(1)]

# chord symbol -> (root, pitch-class names)
CH = {
 'Dm7':  ('d',  ['d','f','a','c']),
 'Am7':  ('a',  ['a','c','e','g']),
 'BbM7': ('bb', ['bb','d','f','a']),
 'Gm7':  ('g',  ['g','bb','d','f']),
 'C7':   ('c',  ['c','e','g','bb']),
 'C':    ('c',  ['c','e','g']),
 'FM7':  ('f',  ['f','a','c','e']),
 'F7':   ('f',  ['f','a','c','eb']),
 'A7':   ('a',  ['a','c#','e','g']),
 'Em7b5':('e',  ['e','g','bb','d']),
 'DbM7': ('db', ['db','f','ab','c']),
 'CM7':  ('c',  ['c','e','g','b']),
 'BM7':  ('b',  ['b','d#','f#','a#']),
 'Bbm7': ('bb', ['bb','db','f','ab']),
 'Eb7':  ('eb', ['eb','g','bb','db']),
 'AbM7': ('ab', ['ab','c','eb','g']),
 'Ab7':  ('ab', ['ab','c','eb','gb']),
 'C#m7': ('c#', ['c#','e','g#','b']),
 'F#7':  ('f#', ['f#','a#','c#','e']),
 'B7':   ('b',  ['b','d#','f#','a']),
 'E7':   ('e',  ['e','g#','b','d']),
 'Dm9':  ('d',  ['f','a','c','e']),
}

# ---------------- voicing: close position, smooth voice leading ----------------
LO, HI = midi('e3'), midi('g4')
_prev = None
def voice(sym):
    global _prev
    pcs = CH[sym][1]
    best = None
    for base_oct in (2, 3, 4):
        # build ascending stack starting from each chord tone
        for i in range(len(pcs)):
            rot = pcs[i:] + pcs[:i]
            notes, last = [], None
            o = base_oct
            for p in rot:
                n = f'{p}{o}'
                while last is not None and midi(n) <= last:
                    o += 1; n = f'{p}{o}'
                notes.append(n); last = midi(n)
            ms = [midi(x) for x in notes]
            if ms[0] < LO or ms[-1] > HI:
                continue
            cost = 0 if _prev is None else sum(min(abs(a - b) for b in _prev) for a in ms)
            cost += abs(sum(ms) / len(ms) - midi('b3')) * 0.3
            if best is None or cost < best[0]:
                best = (cost, notes, ms)
    _prev = best[2]
    return '[' + ','.join(best[1]) + ']'

def bass_note(sym, octave_low=True):
    r = CH[sym][0]
    # keep roots between D2 and C#3
    for o in (1, 2, 3):
        if midi('d2') <= midi(f'{r}{o}') <= midi('c#3'):
            return f'{r}{o}', f'{r}{o+1}'
    return f'{r}2', f'{r}3'

# ---------------- sections: bars of (chordA, chordB) ----------------
INTRO   = [('Dm7','Am7'), ('BbM7','Am7'), ('Dm7','Am7'), ('Gm7','A7')]
VERSE   = [('Dm7','Am7'), ('Gm7','C7'), ('FM7','F7'), ('BbM7','A7'),
           ('Dm7','C'),   ('BbM7','Am7'), ('Gm7','C7'), 'CHROMA']
CHORUS  = [('BbM7','A7'), ('Dm7','F7'), ('BbM7','A7'), ('Dm7','C7'),
           ('FM7','F7'),  ('BbM7','Am7'), ('Gm7','C7'), ('Em7b5','A7')]
BRIDGE  = [('Gm7','C7'), ('FM7','F7'), ('Bbm7','Eb7'), ('AbM7','Ab7'),
           ('C#m7','F#7'), ('BM7','B7'), ('E7','E7'), ('A7','A7')]
OUTRO   = [('Dm7','Am7'), ('BbM7','Am7'), ('Gm7','A7'), ('Dm9','Dm9')]

def chord_bar(bar, style):
    if bar == 'CHROMA':
        v = [voice(s) for s in ('Dm7','DbM7','CM7','BM7','BbM7','A7')]
        return f'[{v[0]}@2 {v[1]}@2 {v[2]}@2 {v[3]}@2 {v[4]}@4 {v[5]}@4]'
    a, b = bar
    va, vb = voice(a), voice(b)
    if style == 'pad':      # sustained
        return f'[{va}@8 {vb}@8]'
    if style == 'comp':     # 3-3-2 re-attack per half bar
        return f'[{va}@3 {va}@3 {va}@2 {vb}@3 {vb}@3 {vb}@2]'
    if style == 'bridge':
        return f'[{va}@6 {va}@2 {vb}@6 {vb}@2]'
    if style == 'end':
        return f'[{va}@16]'
    raise ValueError(style)

def bass_bar(bar, style):
    if bar == 'CHROMA':
        return '[d2 db2 c2 b1 bb1 bb1 a1 a1]'
    a, b = bar
    (al, ah), (bl, bh) = bass_note(a), bass_note(b)
    if style == 'oct':
        return f'[{al} {ah} {al} {ah} {bl} {bh} {bl} {bh}]'
    if style == 'pump':
        return f'[{al} ~ {al} {ah} {bl} ~ {bl} {bh}]'
    if style == 'hold':
        return f'[{al}@4 {bl}@4]'
    if style == 'end':
        return f'[{al}@8]'
    raise ValueError(style)

def arp_half(sym):
    pcs = CH[sym][1]
    # chord tones from C5 upward
    ms = []
    for o in (5, 6):
        for p in pcs:
            m = midi(f'{p}{o}')
            if midi('c5') <= m <= midi('d6'):
                ms.append((m, f'{p}{o}'))
    ms.sort()
    names = [n for _, n in ms][:4]
    while len(names) < 4:
        names.append(names[-1])
    up = names + [names[2], names[1], names[3], names[1]]
    return ' '.join(up)

def arp_bar(bar):
    if bar == 'CHROMA':
        return '~'
    a, b = bar
    return f'[{arp_half(a)} {arp_half(b)}]'

# ---------------- melody: (mora, note, len in 8ths) ----------------
def V(*items):
    return list(items)
R = None  # rest marker

VERSE_MEL = [
 V(('ki','a4',1),('no','a4',1),('u','g4',1),('no','f4',1),('u','e4',2),('mi','g4',1),('ga','a4',1)),
 V(('so','bb4',1),('ra','a4',1),('ni','g4',1),('a','f4',1),('ru','e4',2),(R,R,2)),
 V(('ma','a4',1),('do','a4',1),('ka','g4',1),('ra','f4',1),('sa','eb4',1),('ka','f4',1),('na','a4',1),('ga','c5',1)),
 V(('no','d5',1),('zo','c5',1),('i','a4',1),('te','bb4',1),('ru','c#5',2),(R,R,2)),
 V(('da','d5',2),('re','c5',1),('mo','a4',1),('i','g4',1),('na','e4',1),('i','g4',2)),
 V(('ka','f4',1),('i','d4',1),('sa','f4',1),('tsu','a4',1),('de','c5',2),(R,R,2)),
 V(('a','bb4',1),('shi','a4',1),('ta','g4',1),('no','f4',1),('ki','e4',1),(R,R,1),('pu','g4',1),('o','bb4',1)),
 V(('ka','a4',1),('i','ab4',1),('ma','g4',1),('shi','f#4',1),('ta','f4',2),('a','c#5',2)),
]

CHORUS_MEL = [
 V(('ho','d5',1),('ta','d5',1),('te','c5',1),('ga','d5',1),('so','e5',1),('ra','d5',1),('ka','c#5',1),('ra','a4',1)),
 V(('o','d5',2),('ri','c5',1),('te','a4',1),('ku','eb5',1),('ru','c5',2),(R,R,1)),
 V(('a','d5',2),('sa','c5',1),('no','bb4',1),('go','a4',2),('ji','g4',1),('ni','a4',1)),
 V(('o','a4',2),('ri','g4',1),('te','f4',1),('ku','e4',1),('ru','g4',2),(R,R,1)),
 V(('bo','c5',1),('ku','c5',1),('ra','a4',1),('no','c5',1),('ma','eb5',2),('chi','d5',1),('wa','c5',1)),
 V(('mi','d5',2),('zu','c5',1),('no','d5',1),('so','e5',2),('ko','c5',2)),
 V(('da','bb4',1),('re','bb4',1),('mo','a4',1),('shi','g4',1),('ra','e4',1),('zu','g4',1),('ni','bb4',2)),
 V(('ne','bb4',1),('mu','a4',1),(R,R,1),('te','g4',1),('ru','c#5',4)),
]

# second singer (final chorus only) - a different song sung over the same chords
BACK_MEL = [
 V((R,R,1),('sa','d4',1),('n','d4',1),('ma','f4',1),('ga','e4',2),('se','g4',1),('n','g4',1)),
 V(('ro','f4',2),('o','a4',1),('ha','a4',1),('shi','eb4',1),(R,R,1),('te','f4',1),('ku','a4',1)),
 V((R,R,1),('a','d4',1),('shi','f4',1),('ta','f4',1),('no','e4',1),('hi','g4',1),('ru','g4',1),('ni','a4',1)),
 V(('ha','a4',2),('shi','f4',1),(R,R,1),('te','e4',1),('ku','g4',2),(R,R,1)),
 V(('bo','f4',1),('ku','f4',1),('ra','a4',1),('o','f4',1),('no','eb4',1),('se','eb4',1),('zu','f4',1),('ni','a4',1)),
 V(('ha','f4',2),('shi','d4',1),(R,R,1),('te','c4',1),('ku','e4',2),(R,R,1)),
 V(('da','d4',2),('re','f4',1),('mo','g4',1),('i','e4',2),('na','g4',1),('i','bb4',1)),
 V(('ho','g4',2),('u','bb4',2),('e','a4',4)),
]

BRIDGE_MEL = [
 V(('ka','bb4',1),('i','a4',1),('da','g4',1),('n','f4',1),('o','e4',2),('o','g4',1),('ri','bb4',1)),
 V(('te','a4',2),(R,R,1),('i','c5',1),('ki','eb5',1),('ma','c5',1),('shi','a4',1),('ta','f4',1)),
 V(('shi','db5',1),('ra','c5',1),('na','bb4',1),('i','ab4',1),('ho','g4',1),('o','g4',1),('mu','bb4',1),('ga','db5',1)),
 V(('a','c5',2),('ri','bb4',1),('ma','ab4',1),('shi','gb4',1),('ta','ab4',2),(R,R,1)),
 V(('de','e4',1),('n','e4',1),('sha','g#4',1),('wa','b4',1),('u','a#4',2),('mi','c#5',1),('e','a#4',1)),
 V(('i','b4',1),('ku','d#5',1),('so','c#5',1),('u','b4',1),('de','a4',1),('su','f#4',2),(R,R,1)),
 V(('ki','g#4',1),(R,R,1),('pu','b4',1),('wa','e5',1),('a','d5',2),('ri','b4',1),('ma','g#4',1)),
 V(('se','g4',1),('n','g4',1),('de','e4',1),('shi','g4',1),('ta','a4',2),('a','c#5',2)),
]

def vowel(m):
    if m == 'n':
        return 'u'
    return m[-1]

def mel_bar(bar):
    tot = sum(l for _, _, l in bar)
    assert tot == 8, (bar, tot)
    ns, vs = [], []
    for mora, n, l in bar:
        suf = f'@{l}' if l > 1 else ''
        if n is None:
            ns.append(' '.join(['~'] * l)); vs.append(' '.join(['~'] * l))
        else:
            ns.append(n + suf); vs.append(vowel(mora) + suf)
    return '[' + ' '.join(ns) + ']', '[' + ' '.join(vs) + ']'

def cyc(bars):
    return '<\n  ' + '\n  '.join(bars) + '\n>'

# ---------------- harmony check for the melodies ----------------
TENS_OK = {0, 2, 3, 4, 5, 7, 9, 10, 11}  # interval classes allowed vs root on strong beats (filtered below)
def check(name, mel, chords):
    for bi, (bar, ch) in enumerate(zip(mel, chords)):
        pos = 0
        for mora, n, l in bar:
            if n is not None and pos % 2 == 0:
                if ch == 'CHROMA':
                    seq = ['Dm7','DbM7','CM7','BM7','BbM7','BbM7','A7','A7']
                    sym = seq[pos]
                else:
                    sym = ch[0] if pos < 4 else ch[1]
                pcs = {NOTE_PC[p] for p in CH[sym][1]}
                root = NOTE_PC[CH[sym][0]]
                pc = midi(n) % 12
                if pc not in pcs:
                    iv = (pc - root) % 12
                    tag = {2:'9th',5:'11th',9:'13th',1:'b9',3:'#9/m3',6:'#11/b5',8:'b13',10:'7',11:'maj7',4:'3',7:'5'}.get(iv)
                    print(f'  {name} bar{bi+1} slot{pos}: {n} over {sym} -> {tag}')
            pos += l

if __name__ == '__main__':
    print('melody non-chord tones on strong 8ths (for review):')
    check('verse', VERSE_MEL, VERSE)
    check('chorus', CHORUS_MEL, CHORUS)
    check('back', BACK_MEL, CHORUS)
    check('bridge', BRIDGE_MEL, BRIDGE)

    sec = {}
    _prev = None
    sec['introC']  = cyc([chord_bar(b, 'pad') for b in INTRO])
    sec['verseC']  = cyc([chord_bar(b, 'pad') for b in VERSE])
    sec['chorusC'] = cyc([chord_bar(b, 'comp') for b in CHORUS])
    sec['soloC']   = cyc([chord_bar(b, 'comp') for b in INTRO + INTRO])
    sec['bridgeC'] = cyc([chord_bar(b, 'bridge') for b in BRIDGE])
    sec['outroC']  = cyc([chord_bar(b, 'pad') for b in OUTRO[:3]] + [chord_bar(OUTRO[3], 'end')])

    sec['introB']  = cyc([bass_bar(b, 'pump') for b in INTRO])
    sec['verseB']  = cyc([bass_bar(b, 'pump') for b in VERSE])
    sec['chorusB'] = cyc([bass_bar(b, 'oct') for b in CHORUS])
    sec['soloB']   = cyc([bass_bar(b, 'oct') for b in INTRO + INTRO])
    sec['bridgeB'] = cyc([bass_bar(b, 'hold') for b in BRIDGE])
    sec['outroB']  = cyc([bass_bar(b, 'pump') for b in OUTRO[:3]] + [bass_bar(OUTRO[3], 'end')])

    sec['introA']  = cyc([arp_bar(b) for b in INTRO])
    sec['chorusA'] = cyc([arp_bar(b) for b in CHORUS])

    for key, mel in [('verseV', VERSE_MEL), ('chorusV', CHORUS_MEL), ('backV', BACK_MEL), ('bridgeV', BRIDGE_MEL)]:
        ns, vs = zip(*[mel_bar(b) for b in mel])
        sec[key + 'n'] = cyc(list(ns))
        sec[key + 'v'] = cyc(list(vs))

    tpl = open(__file__.replace('kolomba_gen.py', 'kolomba_template.js'), encoding='utf-8').read()
    for k, v in sec.items():
        tpl = tpl.replace('{{' + k + '}}', v)
    assert '{{' not in tpl, re.findall(r'\{\{\w+\}\}', tpl)
    out = __file__.replace('kolomba_gen.py', 'kolomba_song.js')
    open(out, 'w', encoding='utf-8').write(tpl)
    print('wrote', out, len(tpl.splitlines()), 'lines')
