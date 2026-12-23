"""
The synthesizers in the notes: #synth, #set, #tail; the instruments of each synthesizer (the chip's, the NES's, FM's
operators) into their bytes, their errors naming the line and the column; instruments by name; sets (the ready ones,
the project's), their errors, a set's instruments only as used; the synthesizer given and a song's own; DGMU version 1
for the chip, version 3 for FM's settings beyond the OPL2's, version 2 otherwise; the command line of fm_synth_music.py.
"""
import os
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from fm_synth_music import FM, MusicError, assemble, engine_set, read_set  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)


def head(b):
    """version, channels, instruments, tempo, synth, tail (None for version 1)."""
    magic, version, channels, count, tempo = struct.unpack_from("<IHBBH", b)
    assert magic == 0x554D4744
    synth, tail = (None, None) if version == 1 else (b[10], struct.unpack_from("<H", b, 12)[0])
    return version, channels, count, tempo, synth, tail


def fm_records(b):
    """The FM instruments of a song: (connect, volume, feedback, mod, car), an operator (mult2, level, ksl, flags, wave, sustain, attack, decay, release)."""
    count = b[7]
    out = []
    for i in range(count):
        r = b[14 + 28 * i:14 + 28 * (i + 1)]
        ops = [struct.unpack_from("<BBBBBBHHH", r, 4 + 12 * k) for k in range(2)]
        out.append((r[0], r[1], r[2], ops[0], ops[1]))
    return out


def tones(b):
    v = head(b)
    at = 10 if v[0] == 1 else 14
    return [struct.unpack_from("<BBBBHHH", b, at + 10 * i) for i in range(v[2])]


def refused(text, *words, **kw):
    try:
        assemble(text, **kw)
    except MusicError as e:
        check(all(w in str(e) for w in words), f"{text!r}: {e} (wanted {words})")
        return
    check(False, f"{text!r}: not refused")


# the chip: version 1, the same bytes from the song's #synth or the project's
plain = assemble("@1 = square 25%\nA @1 c", synth="chip")
check(head(plain)[0] == 1 and assemble("#synth chip\n@1 = square 25%\nA @1 c") == plain, "the chip: version 1, #synth chip the same")
# a song and its project naming none: FM
check(assemble("@1 = fm car(mult 2)\nA @1 c") == assemble("#synth fm\n@1 = fm car(mult 2)\nA @1 c"), "FM when none is named")
refused("@1 = square 25%\nA @1 c", "#synth chip or nes")

# the NES: version 2, synth 1; its duties and noise modes; the chip's instruments the same records
n = assemble("#synth nes\n@1 = square 75%\n@2 = noise short\n@3 = noise long\n@4 = square 12.5% attack 2 decay 40 sustain 8 release 30 volume 9\nA @1 c")
check(head(n)[:3] == (2, 1, 5) and head(n)[4:] == (1, 0xFFFF), f"the NES's head: {head(n)}")
check([t[0] for t in tones(n)] == [2, 5, 6, 4, 0] and tones(n)[4] == (0, 9, 8, 0, 2, 40, 30), f"the NES's waves: {tones(n)}")
check(assemble("@1 = square 75%\nA @1 c", synth="nes") == assemble("#synth nes\n@1 = square 75%\nA @1 c"), "the project's NES")
refused("@1 = square 75%\nA @1 c", "line 1, column 13", "75%", "NES", synth="chip")
refused("@1 = noise short\nA @1 c", "line 1, column 12", "NES", synth="chip")
refused("#synth nes\n@1 = square 30%\nA @1 c", "line 2, column 13", "75%")

# FM: version 2, synth 2, 28 bytes an instrument; the operators' settings into their bytes
f = assemble("#synth fm\n@1 = fm mod(mult 0.5 level 30 ksl 1.5 attack 2 decay 40 sustain 8 release 30 wave half-sine feedback 5 "
             "percussive ksr) car(mult 15 level 0 ksl 6 attack 1ms decay never sustain 15 release 80 wave quarter-sine vibrato tremolo) "
             "connect add volume 12\nA @1 c")
check(head(f)[:3] == (2, 1, 2) and head(f)[4] == 2, f"FM's head: {head(f)}")
recs = fm_records(f)
check(recs[1] == (1, 12, 5, (1, 30, 1, 3, 1, 8, 2, 40, 30), (30, 0, 3, 12, 3, 15, 1, 0xFFFF, 80)), f"FM's instrument: {recs[1]}")
# @0 undefined: a sine (the modulator silent: its attack never); no mod(): the same silent modulator
check(recs[0] == (0, 15, 0, (2, 0, 0, 0, 0, 15, 0xFFFF, 0, 0), (2, 0, 0, 0, 0, 15, 0, 0, 0)), f"FM's @0: {recs[0]}")
g = fm_records(assemble("#synth fm\n@1 = fm car(mult 2)\nA @1 c"))[1]
check(g[3][6] == 0xFFFF and g[4][0] == 4 and g[0] == 0, f"no mod(): {g}")
check(len(assemble("#synth fm\n@1 = fm\nA @1 c")) == len(assemble("#synth fm\n@1 = fm mod(attack never) car()\nA @1 c")), "fm alone: all unsaid")
check(assemble("#synth fm\n@1 = fm car(mult 2)\nA @1 c") == assemble("@1 = fm car ( mult 2 )\nA @1 c", synth="fm"), "the project's FM; spaces in the brackets")
# its errors, with the line and the column
refused("#synth fm\n@1 = square\nA c", "line 2, column 6", "fm mod")
refused("@1 = fm car(mult 2)\nA c", "line 1, column 6", "FM", "#synth fm", synth="chip")
refused("#synth fm\n@1 = fm car(mult 32)\nA c", "line 2, column 18", "mult 0.1..31")
refused("#synth fm\n@1 = fm car(level 64)\nA c", "line 2, column 19", "level 0..63")
refused("#synth fm\n@1 = fm car(ksl 2)\nA c", "line 2, column 17", "ksl 0, 1.5, 3 or 6")
refused("#synth fm\n@1 = fm car(wave saw)\nA c", "line 2, column 18", "wave sine")
refused("#synth fm\n@1 = fm car(attack 65535)\nA c", "line 2, column 20", "never")
refused("#synth fm\n@1 = fm car(sustain 16)\nA c", "line 2, column 21", "sustain 0..15")
refused("#synth fm\n@1 = fm car(feedback 3)\nA c", "line 2, column 13", "modulator's")
refused("#synth fm\n@1 = fm mod(feedback 8)\nA c", "line 2, column 22", "feedback 0..7")
refused("#synth fm\n@1 = fm car(mult 1 mult 2)\nA c", "line 2, column 20", "once")
refused("#synth fm\n@1 = fm car(mult 1\nA c", "line 2, column 12", "( without its )")
refused("#synth fm\n@1 = fm car mult 1\nA c", "line 2, column 9", "car(")
refused("#synth fm\n@1 = fm car() car()\nA c", "line 2, column 15", "once")
refused("#synth fm\n@1 = fm connect both\nA c", "line 2, column 17", "connect fm")
refused("#synth fm\n@1 = fm volume 16\nA c", "line 2, column 16", "volume 0..15")
refused("#synth fm\n@1 = fm sine\nA c", "line 2, column 9", "'sine'")
refused("#synth fm\n@1 = fm car(percussive percussive)\nA c", "line 2, column 24", "once")

# songs without a word beyond the OPL2: these very bytes
for text, kept in (
        ("#synth chip\n@1 = square 25% volume 9 attack 2 decay 300 sustain 8 release 30\nA @1 c",
         "44474d55010001027800020f0f000000000000000109080002002c011e0026000000ffffffff82013c30ff"),
        ("#synth nes\n#tail 250\n@1 = noise short\nA @1 c",
         "44474d550200010278000100fa00020f0f00000000000000060f0f000000000000002a000000ffffffff82013c30ff"),
        ("@1 = fm mod(mult 0.5 level 20 vibrato) car(mult 15 decay 840 sustain 0 percussive tremolo) volume 12\nA @1 c",
         "44474d550200010278000200ffff000f000002000000000fffff0000000002000000000f000000000000000c000001140004000f0000000000001e00000900000000"
         "480300004e000000ffffffff82013c30ff")):
    check(assemble(text).hex() == kept, f"{text!r}: {assemble(text).hex()}")


def one(instrument):
    """A song of one FM instrument, @0."""
    return assemble(f"#synth fm\n@0 = {instrument}\nA c")


# a new word's value as the OPL2 has it too: the song stays version 2, its bytes the same
for new, old in (("car(mult 1.0)", "car(mult 1)"), ("car(mult 0.50)", "car(mult 0.5)"), ("car(detune 0)", "car()"), ("car(velocity 0)", "car()"),
                 ("car(hold 0)", "car()"), ("car(fade never)", "car()"), ("car(vibrato 7)", "car(vibrato)"), ("car(tremolo 1)", "car(tremolo)")):
    a, b = one(f"fm {new}"), one(f"fm {old}")
    check(head(a)[0] == 2 and a == b, f"{new}: as {old}")


def fm3_records(b):
    """The FM instruments of a song of version 3: (connect, volume, feedback, operators, lfo, delay, mod, car), an operator
    (frequency, level, ksl, flags, wave, sustain, velocity, vibrato, tremolo, attack, hold, decay, fade, release, 0)."""
    out = []
    for i in range(b[7]):
        at = 14 + 56 * i
        ops = [struct.unpack_from("<IBBBBBBBBHHHHHH", b, at + 8 + 24 * k) for k in range(2)]
        out.append(struct.unpack_from("<BBBBHH", b, at) + tuple(ops))
    return out


FREQUENCY, LEVEL, KSL_, FLAGS, WAVE, SUSTAIN, VELOCITY, VIBRATO, TREMOLO, ATTACK, HOLD, DECAY, FADE, RELEASE, SPARE = range(15)
# the car of fm car(): every setting unsaid
UNSAID = (65536, 0, 0, 0, 0, 15, 0, 0, 0, 0, 0, 0, 0xFFFF, 0, 0)


def with_(**settings):
    op = list(UNSAID)
    for name, value in settings.items():
        op[{"frequency": FREQUENCY, "flags": FLAGS, "velocity": VELOCITY, "vibrato": VIBRATO, "tremolo": TREMOLO, "hold": HOLD, "fade": FADE}[name]] = value
    return tuple(op)


# each new word alone: version 3, 56 bytes an instrument, its field and no other; in either operator
for word, field in (("mult 1.414", {"frequency": round(1.414 * 65536)}), ("mult 11", {"frequency": 11 * 65536}),
                    ("mult 0.1", {"frequency": 6554}), ("mult 31", {"frequency": 31 * 65536}),
                    ("detune 4", {"frequency": round(2 ** (4 / 1200) * 65536)}), ("detune +4", {"frequency": round(2 ** (4 / 1200) * 65536)}),
                    ("detune -100", {"frequency": round(2 ** (-100 / 1200) * 65536)}), ("detune 100", {"frequency": round(2 ** (100 / 1200) * 65536)}),
                    ("freq 180", {"frequency": 180 * 65536, "flags": 1}), ("freq 1", {"frequency": 65536, "flags": 1}),
                    ("freq 20000", {"frequency": 20000 * 65536, "flags": 1}), ("freq 55.5", {"frequency": 55 * 65536 + 32768, "flags": 1}),
                    ("velocity 3", {"velocity": 3}), ("velocity 7", {"velocity": 7}), ("hold 120", {"hold": 120}), ("hold 65534ms", {"hold": 65534}),
                    ("fade 800", {"fade": 800}), ("fade 0", {"fade": 0}), ("vibrato 20", {"vibrato": 20}), ("vibrato 1", {"vibrato": 1}),
                    ("vibrato 100", {"vibrato": 100}), ("tremolo 3", {"tremolo": 12}), ("tremolo 0.25", {"tremolo": 1}),
                    ("tremolo 24", {"tremolo": 96})):
    for which in (0, 1):
        s = one(f"fm {('mod', 'car')[which]}({word})")
        check(head(s)[0] == 3 and head(s)[4] == 2 and len(s) == 14 + 56 + 8 + 3, f"{word}: {head(s)}, {len(s)} bytes")
        r = fm3_records(s)[0]
        silent = UNSAID[:ATTACK] + (0xFFFF,) + UNSAID[ATTACK + 1:]
        want = [silent, UNSAID]
        want[which] = with_(**field)
        check(r == (0, 15, 0, 2, 0, 0, *want), f"{word} in {('mod', 'car')[which]}: {r}")
# the frequency: the ratio with detune in it
r = fm3_records(one("fm car(mult 3.5 detune -7)"))[0]
check(r[7][FREQUENCY] == round(3.5 * 2 ** (-7 / 1200) * 65536) and r[7][FLAGS] == 0, f"mult with detune: {r[7]}")
# lfo in 0.01 Hz and delay in ms, the instrument's; the plain vibrato and tremolo are 7 cents and 1 dB
for words, lfo, delay in (("car(vibrato) lfo 5.5", 550, 0), ("mod(tremolo) lfo 0.1 delay 300", 10, 300), ("car(vibrato) delay 65534ms lfo 20", 2000, 65534),
                          ("car(vibrato) lfo 4.5 delay 0", 450, 0)):
    s = one(f"fm {words}")
    r = fm3_records(s)[0]
    check(head(s)[0] == 3 and r[4:6] == (lfo, delay), f"{words}: {r}")
r = fm3_records(one("fm mod(tremolo) car(vibrato) lfo 6"))[0]
check((r[6][TREMOLO], r[6][VIBRATO], r[7][VIBRATO], r[7][TREMOLO]) == (4, 0, 7, 0), f"the plain depths: {r}")
# percussive in version 3: a fade at the pace of the release
r = fm3_records(one("fm mod(velocity 1) car(release 300 percussive)"))[0]
check((r[7][FADE], r[7][RELEASE], r[7][FLAGS]) == (300, 300, 0), f"percussive: {r[7]}")
# an instrument of old words beside a new one: its meaning kept
s = assemble("#synth fm\n@1 = fm mod(mult 0.5 level 30 ksl 1.5 attack 2 decay 40 sustain 8 release 30 wave half-sine feedback 5 percussive ksr) "
             "car(mult 15 ksl 6 attack 1 decay never release 80 wave quarter-sine vibrato tremolo) connect add volume 12\n"
             "@2 = fm car(hold 5)\nA @1 c @2 d")
r = fm3_records(s)
check(head(s)[0] == 3 and len(r) == 3 and r[1] == (1, 12, 5, 2, 0, 0, (32768, 30, 1, 2, 1, 8, 0, 0, 0, 2, 0, 40, 30, 30, 0),
                                                  (15 * 65536, 0, 3, 0, 3, 15, 0, 7, 4, 1, 0, 0xFFFF, 0xFFFF, 80, 0)), f"old beside new: {r}")
# a set of new words: only the instruments used say the version
both = "#synth fm\n@1 plain = fm car(mult 2)\n@2 deep = fm car(vibrato 20)\n"
for notes, version in (("A @plain c", 2), ("A @deep c", 3), ("A @plain c @deep d", 3), ("A c @plain d", 2)):
    s = assemble(f"#synth fm\n#set mine\n{notes}", sets=lambda n: both)
    check(head(s)[0] == version, f"{notes}: version {head(s)[0]}")

# the new words' errors: the column is where ^ stands
for marked, *words in (
        ("car(mult ^0.09)", "mult 0.1..31"), ("car(mult ^31.5)", "mult 0.1..31"), ("car(mult ^x)", "mult 0.1..31"), ("car(mult ^-1)", "mult 0.1..31"),
        ("car(detune ^101)", "detune -100..100"), ("car(detune ^-101)", "detune -100..100"), ("car(detune ^1.5)", "detune -100..100"),
        ("car(freq ^0.5)", "freq 1..20000"), ("car(freq ^20001)", "freq 1..20000"), ("car(freq ^never)", "freq 1..20000"),
        ("car(velocity ^8)", "velocity 0..7"), ("car(velocity ^-1)", "velocity 0..7"),
        ("car(hold ^65535)", "hold 0..65534"), ("car(hold ^1.5)", "hold 0..65534"), ("car(fade ^65535)", "fade 0..65534"),
        ("car(vibrato ^0)", "vibrato 1..100"), ("car(vibrato ^101)", "vibrato 1..100"), ("car(vibrato ^7.5)", "vibrato 1..100"),
        ("car(tremolo ^0)", "tremolo 0.25..24"), ("car(tremolo ^24.25)", "tremolo 0.25..24"), ("car(tremolo ^0.3)", "tremolo 0.25..24"),
        ("car(vibrato) lfo ^0.05", "lfo 0.1..20"), ("car(vibrato) lfo ^20.5", "lfo 0.1..20"), ("car(vibrato) lfo ^fast", "lfo 0.1..20"),
        ("car(vibrato) lfo 5 delay ^65535", "delay 0..65534"), ("car(vibrato) lfo 5 delay ^never", "delay 0..65534"),
        ("car(mult 2 ^mult 3)", "once"), ("car(detune 1 ^detune 1)", "once"), ("car(freq 9 ^freq 9)", "once"), ("car(velocity 1 ^velocity 1)", "once"),
        ("car(hold 1 ^hold 1)", "once"), ("car(fade 1 ^fade 1)", "once"), ("car(vibrato 9 ^vibrato)", "once"), ("car(tremolo ^tremolo 2)", "once"),
        ("car(vibrato) lfo 5 ^lfo 5", "once"), ("car(vibrato) lfo 5 delay 1 ^delay 1", "once"),
        ("car(mult 2 ^freq 100)", "freq and mult"), ("car(freq 100 ^mult 2)", "freq and mult"), ("car(detune 1 ^freq 100)", "freq and detune"),
        ("car(freq 100 ^detune 0)", "freq and detune"), ("car(percussive ^fade 9)", "fade and percussive"), ("car(fade never ^percussive)", "fade and percussive"),
        ("car(vibrato) ^delay 5", "lfo"), ("^lfo 5", "neither operator"), ("car(velocity 1) ^lfo 5", "neither operator"),
        ("car(^mult)", "mult <value>"), ("car(^detune)", "detune <value>"), ("car(^freq)", "freq <value>"), ("car(^velocity)", "velocity <value>"),
        ("car(^hold)", "hold <value>"), ("car(^fade)", "fade <value>"), ("car(vibrato) ^lfo", "lfo <number>"), ("car(vibrato) lfo 5 ^delay", "delay <number>")):
    line = f"@1 = fm {marked}"
    refused(f"#synth fm\n{line.replace('^', '')}\nA c", f"line 2, column {line.index('^') + 1}:", *words)

# the settings: once, before the instruments and the notes; their errors
refused("#synth saw\nA c", "line 1, column 8", "#synth chip, nes or fm")
refused("A c\n#synth fm", "line 2, column 1", "before")
refused("#synth fm\n#synth fm\nA c", "line 2, column 1", "once")
refused("#tempo 120\nA c", "line 1, column 1", "#synth")
refused("#tail x\nA c", "line 1, column 7", "#tail 0..65534")
refused("#set Piano!\nA c", "line 1, column 6", "#set")
check(head(assemble("#tail 250ms\nA c", synth="chip"))[4:] == (0, 250) and head(assemble("#tail 0\nA c", synth="chip"))[5] == 0,
      "the tail: version 2 of the chip")

# instruments by name: @name in the notes; unknown, twice, a bad name
named = assemble("@1 lead = square 25%\n@2 bass = triangle\nA @lead c @bass d @1 e", synth="chip")
check(named == assemble("@1 = square 25%\n@2 = triangle\nA @1 c @2 d @1 e", synth="chip"), "@name is its number")
refused("@1 lead = square\nA @leed c", "line 2, column 3", "@leed", synth="chip")
refused("@1 lead = square\n@2 lead = triangle\nA c", "line 2, column 4", "once", synth="chip")
refused("@1 9lead = square\nA c", "line 1, column 4", "name", synth="chip")

# sets: the ready ones (chip, msx-music); only the instruments used go in, in their order, @0 when a channel plays before naming one
s = assemble("#set chip\nA @bass c @lead d", synth="chip")
check(head(s)[2] == 2 and [t[0] for t in tones(s)] == [1, 3], f"the chip set, two used: {tones(s)}")
s = assemble("#set chip\nA c @hat d", synth="chip")
check(head(s)[2] == 2 and tones(s)[0][0] == 2 and tones(s)[1][0] == 4, f"@0 first when a note comes before any: {tones(s)}")
lead = tones(assemble("#set chip\nA @lead c", synth="chip"))
check(lead == [(1, 15, 10, 0, 2, 80, 60)], f"a set's instrument as written there: {lead}")
# the song's own of a number takes the set's place; of another number beside it; by number too
own = tones(assemble("#set chip\n@1 = triangle\nA @1 c @bass d @2 e", synth="chip"))
check(own == [(3, 15, 15, 0, 0, 0, 0), (0, 15, 9, 0, 2, 60, 50), (3, 15, 15, 0, 0, 0, 30)], f"own over the set's: {own}")
refused("#set chip\n@1 = triangle\nA @lead c", "line 3, column 3", "@lead", synth="chip")  # its name went with the set's @1
# the NES takes the chip's set; FM does not; msx-music is FM's
check(head(assemble("#synth nes\n#set chip\nA @lead c"))[4] == 1, "a chip set for the NES")
refused("#synth fm\n#set chip\nA c", "line 2, column 6", "set chip is of the chip")
refused("#set msx-music\nA c", "line 1, column 6", "of the fm", synth="chip")
refused("#set chip\nA c", "line 1, column 6", "set chip is of the chip")  # FM when none is named
m = assemble("#synth fm\n#set msx-music\nA @piano c @violin d @15 e")
check(head(m)[2] == 3 and len(m) == 14 + 3 * 28 + 8 + 13, f"msx-music: three of its fifteen: {len(m)}")
synth, inst, names = read_set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "music_sets", "msx-music.mml")).read())
check(synth == "fm" and sorted(inst) == list(range(1, 16)) and len(names) == 15 and names["piano"] == 3 and names["electric-guitar"] == 15,
      f"msx-music: {sorted(names)}")
synth, inst, names = read_set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "music_sets", "chip.mml")).read())
check(synth == "chip" and names["square"] == 0 and names["snare"] == 8, f"chip: {names}")
refused("#set nothing-such\nA c", "line 1, column 6", "no set", "msx-music")
# the project's sets: a function of the name, before the ready ones
mine = "#synth fm\n@1 bell = fm mod(mult 7 level 20) car(mult 1 decay 900 sustain 0 percussive)\n"
check(fm_records(assemble("#synth fm\n#set chip\nA @bell c", sets=lambda n: mine if n == "chip" else None))[0][3][0] == 14, "the project's set first")
for bad, words in (("@1 = square\n", ("line 1", "#synth")), ("#synth fm\nA c\n", ("line 2", "only instruments")),
                   ("#synth fm\n@1 = square\n", ("line 2", "fm mod")), ("", ("no #synth",))):
    try:
        read_set(bad, "x")
        check(False, f"a set {bad!r} refused")
    except MusicError as e:
        check(all(w in str(e) for w in words), f"a set {bad!r}: {e}")
refused("#set broken\nA c", "line 1, column 6", "set broken", "line 2", sets=lambda n: "#synth chip\n@1 = saw\n")

check(engine_set("chip").count("\n@") == 9 and engine_set("nothing-such") is None and engine_set("../music_sets/chip") is None, "a ready set by its name")
check(FM() == FM() and FM().bytes()[:4] == bytes([0, 15, 0, 0]), "FM's default")

# the command line: a file into a song
with tempfile.TemporaryDirectory() as tmp:
    src, dst = os.path.join(tmp, "s.mml"), os.path.join(tmp, "s.dgmu")
    with open(src, "w") as fh:
        fh.write("#set msx-music\nA @organ c\n")
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "fm_synth_music.py")
    r = subprocess.run([sys.executable, "-I", tool, src, dst, "--synth", "fm"], capture_output=True, text=True)
    check(r.returncode == 0 and "the fm" in r.stdout and open(dst, "rb").read() == assemble("#set msx-music\nA @organ c\n", "fm"), f"the command line: {r}")
    r = subprocess.run([sys.executable, "-I", tool, src, dst], capture_output=True, text=True)
    check(r.returncode == 0 and open(dst, "rb").read() == assemble("#set msx-music\nA @organ c\n", "fm"), f"the command line, FM unsaid: {r}")
    r = subprocess.run([sys.executable, "-I", tool, src, "--synth", "chip"], capture_output=True, text=True)
    check(r.returncode == 1 and "of the fm" in r.stderr, f"the command line's error: {r.stderr}")
    # what is wrong told in a line naming the file; nothing written
    os.mkdir(os.path.join(tmp, "sets"))
    with open(os.path.join(tmp, "sets", "latin.mml"), "wb") as fh:
        fh.write("#synth fm\n; caf\u00e9\n".encode("latin-1"))
    for name, data, said in (("bad.mml", b"A c\nA c x\n", "bad.mml: line 2, column 5: 'x'"), ("latin.mml", b"; caf\xe9\nA c\n", "latin.mml: not a text in UTF-8"),
                             ("uses.mml", b"#set latin\nA c\n", os.path.join("sets", "latin.mml") + ": not a text in UTF-8"), ("none.mml", None, "none.mml: No such file")):
        if data is not None:
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(data)
        out = os.path.join(tmp, name + ".dgmu")
        r = subprocess.run([sys.executable, "-I", tool, os.path.join(tmp, name), out, "--sets", os.path.join(tmp, "sets")], capture_output=True, text=True)
        check(r.returncode == 1 and said in r.stderr and r.stderr.count("\n") == 1 and not os.path.exists(out), f"{name}: {r}")
    r = subprocess.run([sys.executable, "-I", tool, src, os.path.join(tmp, "nowhere", "s.dgmu")], capture_output=True, text=True)
    check(r.returncode == 1 and "s.dgmu: No such file" in r.stderr and r.stderr.count("\n") == 1, f"a song that cannot be written: {r}")
    # an editor's mark of UTF-8 at the start is no command
    with open(src, "wb") as fh:
        fh.write(b"\xef\xbb\xbfA c\n")
    r = subprocess.run([sys.executable, "-I", tool, src, dst], capture_output=True, text=True)
    check(r.returncode == 0 and open(dst, "rb").read() == assemble("A c\n"), f"a mark of UTF-8 at the start: {r}")

if failed:
    print("\n".join(failed))
    sys.exit(1)
print("test_synths.py: ok")
