"""
The data of the C tests, made by the component's tools: blobs of sounds and music with the headers of their numbers.
Run: make_sounds.py <out dir>.

    test_sounds       sounds of the mixer (test_mixer.c), test_given.h: their samples as given and as decoded here
    mu_sounds         music of the chip (test_music.c): songs of one note each to measure the synthesizer by (a square,
                      the envelope, noise, the clock at a tempo), ones that go round or end, a sound for the effects
                      beside them
    sy_sounds         the synthesizers (test_synth.c): songs of one note or a few on FM (a sine, a modulated carrier
                      with feedback, the envelope, the waves, the additive connection, a percussive envelope, the key
                      scale level; the hold, the fade, frequencies between and fixed, the velocity, an LFO of its
                      own, old settings in a song of version 3), on the NES (the pulse's four duties, the triangle, the noise's two modes, the
                      volume's 16 levels, a note below the timer's reach), a chip song with a tail, the synthesizer
                      given and a song's own, a set's instrument
    test_chip_sounds, test_fm_sounds, test_nes_sounds
                      the sounds of test_sounds with one song of each synthesizer (test_golden.c)
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from fm_synth_sounds import IMA_INDEX, IMA_STEPS, Sounds, ima_adpcm_stream  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def write(sounds, prefix):
    name = os.path.join(out, f"{prefix.lower()}_sounds")
    sounds.write(f"{name}.bin", f"{name}.h", prefix)


# ---- the mixer: two names only (they play nothing), then some with samples: 8 bits as given, a tone in ADPCM, stereo
# as the middle and the side (the side at half the rate), one going round
TONE = [0, 256, -256, 32512, -32768, 1024]
BEEP = [int(9000 * math.sin(i / 7)) for i in range(200)]
WIDE = [(int(8000 * math.sin(i / 5)), int(-4000 * math.sin(i / 5) + 3000 * math.sin(i / 3))) for i in range(64)]
HUM = [256, 512, 768, 1024]


def mixer_sounds():
    s = Sounds()
    assert s.add_sound("step") == 0 and s.add_sound("splash") == 1
    s.add_sound("tone", samples=TONE, rate=8000, codec="pcm8")
    s.add_sound("beep", samples=BEEP, rate=8000)
    s.add_sound("wide", samples=WIDE, rate=22050, stereo=True)
    s.add_sound("hum", samples=HUM, rate=8000, codec="pcm8", loop=True)
    s.add_sound("hush", samples=HUM, rate=8000, codec="pcm8", gain=0.5)  # half as loud: 128 256 384 512, in 8 bits 0 256 256 512
    return s


write(mixer_sounds(), "TEST")


# What the samples of the ADPCM sounds decode to, by IMA ADPCM done here apart from the component's C: test_mixer.c
# checks the mixer's decoder against it (and so the encoder of the tools against both)
def ima_decode(state, nibbles, count):
    pred, index, decoded = state[0], state[1], []
    for n in range(count):
        code = nibbles[n // 2] >> 4 if n & 1 else nibbles[n // 2] & 15
        step = IMA_STEPS[index]
        delta = (step >> 3) + (step if code & 4 else 0) + (step >> 1 if code & 2 else 0) + (step >> 2 if code & 1 else 0)
        pred = max(-32768, min(32767, pred - delta if code & 8 else pred + delta))
        index = max(0, min(88, index + IMA_INDEX[code & 7]))
        decoded.append(pred)
    return decoded


beep = ima_decode(*ima_adpcm_stream(BEEP), len(BEEP))
mid, dif = [(l + r) // 2 for l, r in WIDE], [(l - r) // 2 for l, r in WIDE]
side = [sum(dif[i:i + 2]) // len(dif[i:i + 2]) for i in range(0, len(dif), 2)]
m, d = ima_decode(*ima_adpcm_stream(mid), len(mid)), ima_decode(*ima_adpcm_stream(side), len(side))
wide = [(m[i] + d[i >> 1], m[i] - d[i >> 1]) for i in range(len(WIDE))]
with open(os.path.join(out, "test_given.h"), "w") as f:
    f.write("/* made by make_sounds.py: the sounds' samples as given and as IMA ADPCM decodes them apart from the component's C */\n")
    f.write(f"static const int16_t tone_given[] = {{{', '.join(map(str, TONE))}}};\n")
    f.write(f"static const int16_t hum_given[] = {{{', '.join(map(str, HUM))}}};\n")
    f.write(f"static const int16_t beep_given[] = {{{', '.join(map(str, BEEP))}}};\n")
    f.write(f"static const int16_t beep_decoded[] = {{{', '.join(map(str, beep))}}};\n")
    f.write(f"static const int32_t wide_decoded[][2] = {{{', '.join('{%d, %d}' % lr for lr in wide)}}};\n")

# ---- music of the chip
ROUND = "A o4 c8 $ e8 g8\nB o2 c2\n"  # going round from $: forever; two channels, one ending, one going round
mu = Sounds(synth="chip")
mu.add_music("theme", "A t240 o5 l16 c e g > c\n")
# noise at o4 c
mu.add_music("noise", "@2 = noise\nA o4 @2 c4\n")
# A4, 440 Hz, a square of 25%, a whole note at 120: two seconds, no envelope
mu.add_music("square", "@1 = square 25%\nA t120 o4 @1 a1\n")
# the envelope: attack 10 ms, decay 20 to a sustain of 5, release 30, the gate half the note (a half note at 120: 1 s)
mu.add_music("envelope", "@1 = square attack 10 decay 20 sustain 5 release 30\nA t120 o0 @1 q4 c2\n")
# the clock: a quarter note at 150, a rest; a quarter at 144 (not a whole number of samples at 22050)
mu.add_music("clock", "A t150 o4 c4 r4\n")
mu.add_music("odd", "A t144 o4 c4\n")
# the tempo changing, a tie: c4 at 120, c4 at 240 (half as long), c4&c4 at 240 one note of two quarters
mu.add_music("tempo", "A t120 o4 c4 r4 t240 c4 r4 c4&c4 r4\n")
mu.add_music("round", ROUND)
mu.add_sound("click", samples=[1000, 2000, 3000, 4000] * 50, rate=8000, codec="pcm8")
write(mu, "MU")

# ---- the synthesizers; songs without #synth here are of the chip
FM_MOD = "#synth fm\n@1 = fm mod(mult 2 level 10 feedback 5) car(mult 1)\nA t120 o4 @1 a1\n"
NES_PULSE = "#synth nes\n@1 = square 12.5%\n@2 = square 25%\n@3 = square 50%\n@4 = square 75%\nA t120 o4 @1 a4 @2 a4 @3 a4 @4 a4\n"
sy = Sounds(synth="chip")
# FM: the carrier alone (no mod(): the modulator silent), A4 a whole note at 120: two seconds
sy.add_music("fm_sine", "#synth fm\n@1 = fm car(mult 1)\nA t120 o4 @1 a1\n")
# the modulator (twice the note, 7.5 dB down) into the carrier, its feedback 5
sy.add_music("fm_mod", FM_MOD)
# the envelope: attack 10 ms, decay (96 dB) 100 ms to 9 dB down, the gate half the note (a half: 1 s), release 50 ms
sy.add_music("fm_env", "#synth fm\n@1 = fm car(attack 10 decay 100 sustain 12 release 50)\nA t120 o4 @1 q4 a2\n")
# the waves: half-sine, abs-sine, quarter-sine, a quarter each
sy.add_music("fm_waves", "#synth fm\n@1 = fm car(wave half-sine)\n@2 = fm car(wave abs-sine)\n@3 = fm car(wave quarter-sine)\nA t120 o4 @1 a4 @2 a4 @3 a4\n")
# both heard: the modulator (twice the note) beside the carrier
sy.add_music("fm_add", "#synth fm\n@1 = fm mod(mult 2) car(mult 1) connect add\nA t120 o4 @1 a1\n")
# percussive: past its sustain (9 dB down) it goes on down at its release's pace (500 ms a 96 dB) while the note sounds
sy.add_music("fm_perc", "#synth fm\n@1 = fm car(decay 100 sustain 12 release 500 percussive)\nA t120 o4 @1 a1\n")
# the key scale level: 6 dB an octave from G0; o2 a and o6 a, four octaves apart
sy.add_music("fm_ksl", "#synth fm\n@1 = fm car(ksl 6)\nA t120 @1 o2 a4 o6 a4\n")
# the lowest c (16.35 Hz): every place of the quarter of a sine in turn
sy.add_music("fm_low", "#synth fm\n@1 = fm car()\nA t120 o0 @1 c4\n")
# the release alone: the note over at 0.5 s, then 50 ms a 96 dB down to where nothing is heard, and the song is over
sy.add_music("fm_rel", "#synth fm\n@1 = fm car(release 50)\nA t120 o4 @1 a4\n")
# the tremolo (1 dB at 3.7 Hz) and the vibrato (7 cents at 6.1 Hz)
sy.add_music("fm_lfo", "#synth fm\n@1 = fm car(vibrato tremolo)\nA t120 o4 @1 a1\n")
# NES: the pulse of 12.5, 25, 50 and 75%, a quarter each
sy.add_music("nes_pulse", NES_PULSE)
# the triangle: no volume of its own (v8 says nothing to it)
sy.add_music("nes_tri", "#synth nes\n@1 = triangle\nA t120 o4 @1 v8 a4\n")
# the noise, long then short
sy.add_music("nes_noise", "#synth nes\n@1 = noise long\n@2 = noise short\nA t120 o4 @1 c4 @2 c4\n")
# the volume: v8 of the 16 levels; a note lower than the pulse's timer reaches (o1 c: 32.7 Hz), an octave up
sy.add_music("nes_volume", "#synth nes\nA t120 o4 v8 a4 o1 c4\n")
# the chip with a tail: its notes over, 100 ms more, then cut (its release of 1 s would ring on)
sy.add_music("chip_tail", "#tail 100ms\n@1 = square release 1000\nA t120 o4 @1 a4\n")
# the synthesizer given the NES: a song without #synth on it; one with its own, the chip
sy.add_music("project_nes", "@1 = square 75%\nA t120 o4 @1 a4\n", synth="nes")
sy.add_music("own_chip", "#synth chip\nA t120 o4 a4\n", synth="nes")
# a set's instrument by its name
sy.add_music("set_piano", "#synth fm\n#set msx-music\nA t120 o4 @piano a4\n")
# beyond the OPL2, songs of version 3. Held at the top 40 ms, then down at the decay's pace into silence
sy.add_music("fm_hold", "#synth fm\n@1 = fm car(hold 40 decay 100 sustain 0)\nA t120 o4 @1 a1\n")
# the fade from the sustain: at 500 ms what fm_perc is by its release
sy.add_music("fm_fade", "#synth fm\n@1 = fm car(decay 100 sustain 12 fade 500)\nA t120 o4 @1 a1\n")
# frequencies: 1.5 of the note's, 50 cents up, 100 Hz whatever the note
sy.add_music("fm_ratio", "#synth fm\n@1 = fm car(mult 1.5)\n@2 = fm car(detune 50)\n@3 = fm car(freq 100)\nA t120 o4 @1 a4 @2 a4 @3 a4 o6 c4\n")
# the velocity: the modulator quieter by 1.5 dB a step of v, the carrier by 0.75: at v15, v10, v5
sy.add_music("fm_velocity", "#synth fm\n@1 = fm mod(level 10 velocity 4) car(velocity 2)\nA t120 o4 @1 a4 v10 a4 v5 a4\n")
# an LFO of its own, 5 Hz after 100 ms: from its start with a new note, on through a joined one
sy.add_music("fm_own_lfo", "#synth fm\n@1 = fm car(vibrato 50 tremolo 6) lfo 5 delay 100\nA t120 o4 @1 a4&b4 a4\n")
# the deepest, 2 Hz, after 3.5 s
sy.add_music("fm_deep_lfo", "#synth fm\n@1 = fm car(vibrato 100 tremolo 24) lfo 2 delay 3500\nA t50 o4 @1 a1\n")
# held at the top until the note is over, then the release: as fm_rel; a fade of no time: silent past the start
sy.add_music("fm_hold_never", "#synth fm\n@1 = fm car(hold never decay 10 sustain 0 release 50)\nA t120 o4 @1 a4\n")
sy.add_music("fm_fade_0", "#synth fm\n@1 = fm car(fade 0)\nA t120 o4 @1 a4\n")
# every setting of the OPL2, alone and beside an instrument that makes the song version 3
OLD = """#synth fm
@1 = fm mod(mult 3 level 12 ksl 3 attack 5 decay 200 sustain 9 release 60 feedback 5 ksr vibrato percussive) car(mult 0.5 ksl 1.5 attack 20 decay 900 sustain 12 release 90 wave abs-sine tremolo) volume 13
@2 = fm mod(attack 9 decay 90 sustain 4 release 40 tremolo) car(mult 15 level 9 decay never release 200 vibrato percussive) connect add
"""
OLD_NOTES = "A t150 l8 o3 @1 a v9 c+ >e&f @2 g v15 <<b4 r8 @1 c2\nB o5 l4 @2 q6 c d @1 e f\n"
sy.add_music("fm_old", OLD + OLD_NOTES)
sy.add_music("fm_old_in_3", OLD + "@3 = fm car(hold 1)\n" + OLD_NOTES)
write(sy, "SY")

# ---- the mixer's sounds and a song of each synthesizer beside them
for prefix, song in (("TEST_CHIP", ROUND), ("TEST_FM", FM_MOD), ("TEST_NES", NES_PULSE)):
    s = mixer_sounds()
    s.add_music("song", song, synth="chip")
    write(s, prefix)
