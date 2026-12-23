# Music by notes

[По-русски](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/music-ru.md)

A song is a text file `*.mml` in the folder of sounds. MML, Music Macro Language, is how music was written for the
sound chips of home computers and consoles: letters are notes, numbers are lengths. The build assembles the text
into a compact song, and the mixer synthesizes it while it plays.

- [A first song](#a-first-song)
- [Notes and commands](#notes-and-commands)
- [Settings of the song](#settings-of-the-song)
- [The fm synthesizer](#the-fm-synthesizer)
- [The chip synthesizer](#the-chip-synthesizer)
- [The nes synthesizer](#the-nes-synthesizer)
- [Sets of instruments](#sets-of-instruments)
- [Echo](#echo)
- [Loudness](#loudness)
- [Errors](#errors)

## A first song

```mml
; two channels on FM: an instrument of its own for the tune, a sine for the bass
@1 musicbox = fm mod(mult 4 level 30 decay 900 sustain 0 release 700 percussive) car(attack 2 decay 5000 sustain 6 release 1200 percussive)
@2 bass = fm car(attack 6 decay 4000 sustain 8 release 400)
A t120 o5 l8 @musicbox v12 $ c e g > c < b g e4
B o3 l2 @bass v10 $ c g
```

A line is one of three things: a setting of the song (`#...`), an instrument (`@1 = ...`) or notes. A line of notes
begins with the name of a channel, `A` to `H`. All channels start together, each plays one note at a time.

Here channel A sets the tempo to 120 quarter notes a minute, takes octave 5 and eighth notes as the default length,
the instrument `musicbox` and the volume 12. Then come the notes; `$` marks the place where the channel's loop
begins. Every channel has its `$`, and both parts are four quarter notes long, so they stay together.

## Notes and commands

| MML | what it does |
|---|---|
| `A ...`, `CD ...` | notes of channel A; several names give the same notes to each of them. More lines with the same name continue the channel |
| `c d e f g a b` | notes; `+` or `#` after a note is a sharp, `-` is a flat: `f+`, `c#`, `b-` |
| `c4`, `c8.`, `c16..`, `c3` | the length after a note: 1 is a whole note, then 2, 4, 8, 16, 32, 64, and 3, 6, 12, 24, 48 for triplets. Each dot adds half of what was added before it |
| `r4` | a rest |
| `c4&c8`, `c4&d4` | a tie. The same pitch makes one longer note; another pitch continues the first note without a new attack |
| `o4`, `<`, `>` | the octave, 0 to 9 (`o4 a` is 440 Hz); one octave down, one up. 4 at the start |
| `l8`, `l8.` | the length of notes written without one; a quarter note at the start |
| `t150` | the tempo, 1 to 999 quarter notes a minute, for the whole song from this moment; 120 at the start |
| `v12` | the volume of the channel, 0 to 15; 15 at the start |
| `@1`, `@musicbox` | the instrument, by its number or name. A name ends at a space |
| `q6` | how much of its length a note sounds, in eighths, 1 to 8. The rest is its release; 8 at the start |
| `[c e g]3`, `[c d \| e]2` | a repeat, twice when there is no number. The part after `\|` is left out the last time |
| `$` | the start of the loop: after its last note the channel returns here. Without it the channel ends |
| `; ...` | a comment to the end of the line |

Names of channels are capital letters; in the commands case does not matter, and spaces are free.

Time is counted in ticks, 48 to a quarter note, so every length in the table is a whole number of ticks. Channels do not
wait for each other at `$`: if one part is a beat longer than another, they drift apart with every loop.

## Settings of the song

They stand before the instruments and the notes, each at most once.

| setting | what it does |
|---|---|
| `#synth fm` | the synthesizer: `fm`, `chip` or `nes`. Without it `fm`, or the one named by `SYNTH` in `fm_synth_sounds()` |
| `#set msx-music` | a [set of instruments](#sets-of-instruments) the song takes some of its instruments from |
| `#tail 300ms` | when all channels have played their notes, the song sounds this much longer and ends, cutting off what still rings; 0 to 65534 ms. Without it the song ends when the last note has died away |

An instrument is `@` with a number from 0 to 99, a name if you want one, and the description after `=`. A name begins
with a letter and has letters, digits, `_` and `-`. The description depends on the synthesizer. `@0` without a
description is a plain sine on `fm` and a square of 50% on the other two; a channel that names no instrument plays `@0`.

## The fm synthesizer

It is modelled on the OPL2 (YM3812), the chip of the AdLib card. A channel has two operators, a modulator and a
carrier. Each has a wave, a frequency that is a multiple of the note's, a level and an envelope. With `connect fm`
the output of the modulator shifts the phase of the carrier, and only the carrier is heard. The deeper the shift, the
more overtones; as the modulator has an envelope too, the timbre changes along the note, bright at the start and
soft at the end, as a struck string does. With `connect add` both are heard side by side.

```mml
#synth fm
@1 = fm mod(mult 2 level 20 attack 2 decay 300 sustain 6 release 100 feedback 4) car(mult 1 attack 5 decay 800 sustain 10 release 200) volume 14
A t120 o4 l4 @1 c e g > c2
```

An instrument is one line: `fm`, the settings of the modulator in `mod(...)`, those of the carrier in `car(...)`,
then the settings of the whole instrument. Without `mod(...)` the modulator is silent and the carrier is a plain wave.

| setting of an operator | what it does |
|---|---|
| `mult 2` | its frequency relative to the note: any number from 0.1 to 31, `mult 3.5` too; 1 by default. Whole ratios sound harmonic, fractional ones like metal or wood; a high modulator gives a metallic attack |
| `detune 5` | its frequency is shifted by so many cents, hundredths of a semitone: a whole number from -100 to 100; 0 by default |
| `freq 180` | a constant frequency, 1 to 20000 Hz, the same for every note. It replaces `mult`, so it cannot stand together with `mult` or `detune` |
| `level 20` | quieter by 0.75 dB a step, 0 to 63; 0, the loudest, by default. For the modulator it is the depth of the shift |
| `velocity 3` | how much the operator depends on `v`, 0 to 7: each step of `v` below 15 makes it quieter by 0.375 dB times this number. On the modulator a weak note is duller, on the carrier even quieter; 0 by default |
| `feedback 5` | only for the modulator: its output is added to its own phase, 0 to 7, and the tone gets harsher, up to noise; 0 by default |
| `wave half-sine` | `sine` (the default), `half-sine` (the lower half is silent), `abs-sine` (the lower half is turned up), `quarter-sine` (only the rising quarters) |
| `attack 5` | ms from silence to the top; `never` keeps the operator silent; 0 by default |
| `hold 120` | ms at the top, between `attack` and `decay`; 0 by default |
| `decay 800`, `release 200` | how fast it falls to the sustain level, and how fast it dies after the note: ms for a fall of 96 dB; `never` stops the stage; 0 by default |
| `sustain 10` | the level held while the note sounds: 15 is the top, each step is 3 dB lower, 0 is 93 dB lower; 15 by default |
| `fade 8000` | the sustain is not held: while the note sounds, the level goes on falling from there, in ms for a fall of 96 dB. Without it, or with `never`, the level is held |
| `percussive` | a `fade` at the pace of the release, so the two cannot stand together. This is how a struck or plucked instrument behaves |
| `ksr` | the envelope runs much faster on high notes. Without it, a little faster |
| `ksl 3` | quieter on high notes: 0, 1.5, 3 or 6 dB an octave above G0; 0 by default |
| `vibrato 20` | the pitch wavers by so many cents, a whole number from 1 to 100; `vibrato` without a number is 7 |
| `tremolo 3` | the level wavers by so many dB, 0.25 to 24 in steps of 0.25; `tremolo` without a number is 1 |

| setting of the instrument | what it does |
|---|---|
| `connect add` | both operators are heard; with `connect fm`, the default, the modulator shifts the phase of the carrier |
| `volume 14` | the volume of the instrument, 0 to 15; 15 by default |
| `lfo 5.5` | the speed of its `vibrato` and `tremolo`, 0.1 to 20 Hz; the wavering starts afresh with every note. At least one operator must have `vibrato` or `tremolo`. Without `lfo` the vibrato runs at 6.1 Hz and the tremolo at 3.7 Hz, through the whole song without regard to the notes |
| `delay 300` | the wavering begins so many ms after the start of the note, 0 to 65534; 0 by default. Only together with `lfo` |

Some of this goes beyond the OPL2. The chip has no `detune`, `freq`, `velocity`, `hold`, `fade`, `lfo` or `delay`; its `mult` is
only 0.5, 1 to 10, 12 or 15, and `vibrato` and `tremolo` without a number waver as on the chip.

The times of the envelope are whole ms, up to 65534, and are those of the lowest notes: as on the OPL2, the envelope runs faster with
pitch, and `hold` and `fade` get shorter along with the rest. `delay` is in real ms at any pitch. Keep `attack` within a second or so: a longer one is inexact, and one
of 10 seconds at 22050 Hz (5 at 44100) never gets to sound. The attack rises along a curve;
the decay, the fade and the release are straight lines in decibels.

A frequency above half the sample rate cannot be played: at 22050 Hz an operator above 11025 Hz is almost silent. That limits `freq`, and a
large `mult` on high notes.

`v` changes the loudness of the channel with any instrument; `velocity` acts on top of that. A note joined to the one before it
by `&` starts neither the envelope nor the wavering again.

To make an instrument, start from the ready one closest to it: their descriptions are in
[tools/music_sets/msx-music.mml](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/tools/music_sets/msx-music.mml).
Copy the line into the song, then change `level` of the modulator, then its `mult`.

### Recipes

A plucked string with strong and weak notes, and a bell above it:

```mml
; strong and weak notes of a plucked string, a bell above them
#synth fm
@1 pluck = fm mod(mult 3 level 18 velocity 4 decay 900 sustain 0 release 300) car(velocity 1 hold 120 decay 840 sustain 0 release 300)
@2 bell = fm mod(mult 3.5 level 14 decay 2500 sustain 9 fade 30000 release 9000) car(decay 9000 sustain 12 fade 30000 release 12000)
A t108 o4 l8 @pluck $ v15 e v9 g v12 b v9 g v15 a v9 e v12 g4 v15 f+ v9 a v12 > d v9 < a v15 b2
B o5 l1 @bell v10 $ e d
```

- **A strong note is brighter.** The modulator of `pluck` has `velocity 4`: at `v9` it is 9 dB quieter than at `v15`, and the
  note is softer in timbre, not only in loudness. `velocity 1` on the carrier makes the weak notes a little quieter still.
- **A plucked note stays, then drops.** `hold 120` keeps the carrier at the top, then a short `decay` takes it down to `sustain 0`.
  The modulator has no `hold`, so the timbre softens while the note is still loud.
- **A bell.** With `mult 3.5` on the modulator some of the overtones fall between the harmonics of the note, as they do in a bell.
  The envelope does the rest: the modulator drops quickly to `sustain 9`, which is the stroke, and then `fade` lets both operators die
  slowly, which is the ringing. Give the bell long notes: with short ones or a quick decay the same `mult 3.5` sounds like a xylophone.

A slow tune, a pad under it and a drum:

```mml
; a slow tune with vibrato, a pad of two layers, a drum
#synth fm
@1 violin = fm mod(level 30 attack 60 decay 2000 sustain 12 release 300) car(attack 80 release 300 vibrato 15 tremolo 1.5) lfo 5.5 delay 400
@2 pad = fm mod(wave half-sine detune 12 attack 150 release 600) car(wave half-sine attack 150 release 600) connect add volume 8
@3 drum = fm mod(freq 180 level 10 decay 150 sustain 0 release 150) car(freq 110 decay 900 sustain 0 release 300)
A t84 o5 l8 @violin v12 $ d e f4 a2 g f e4 d2
B o4 l1 @pad v10 $ d < a
C o3 l4 @drum v14 $ [c r c c]2
```

- **Vibrato that comes in later.** With `lfo 5.5 delay 400` the short notes of `violin` end before the wavering begins, and only the
  longer ones waver. The `tremolo` runs at the same speed.
- **Two layers on one channel.** With `connect add` the operators of `pad` are two voices of the same sound, and `detune 12` puts one of
  them slightly higher. They drift in and out of step, so a long note sways gently, as if two were playing; the higher the note, the
  faster. On short notes it is hardly heard.
- **A drum.** With `freq` both operators of `drum` keep their frequency, so any note gives the same pitch. A higher note only makes the
  envelope shorter.

## The chip synthesizer

The simple waves of the first sound chips: a square with a duty of 12.5, 25 or 50%, a triangle and noise.

```mml
; a march: the tune, a bass, a drum
#synth chip
@1 = square 25% attack 2 decay 60 sustain 9 release 40
@2 = triangle release 30
@3 = noise decay 40 sustain 0
A t132 o5 l8 @1 v13 $ c e g > c4 < g e c [d f a]2 g4
B @2 o3 l4 $ c g c g d a g2
C @3 o6 l8 v9 $ [c r c c]4
```

An instrument is a wave (`square 25%`, `square` for 50%, `triangle`, `noise`) and its envelope:

| setting | what it does |
|---|---|
| `attack 2` | ms from silence to the top; 0 by default |
| `decay 60` | ms from the top down to the sustain level; 0 by default |
| `sustain 9` | the level held while the note sounds, 0 to 15; 15 by default |
| `release 40` | ms from there to silence after the note; 0 by default |
| `volume 12` | the volume of the instrument, 0 to 15; 15 by default |

The pitch of noise follows the note, so a high note hisses and a low one rumbles.

## The nes synthesizer

It is modelled on the 2A03 of the NES console. Instruments are written as on `chip`, with these differences:

- `square` can also be `75%`. Its frequency comes from the 11-bit timer of the console, so high notes are slightly
  out of tune, as they were there. A note too low for the timer sounds an octave higher, or two.
- `triangle` is a staircase of 32 steps with no volume control: `v` and `volume` do not change it, and it
  sounds at full level until its envelope reaches silence.
- `noise long` (the default) is a hiss, `noise short` repeats every 93 steps and sounds metallic. The console has
  16 noise frequencies, and the nearest one to the note is taken.
- The volume of a channel has 16 steps.

```mml
#synth nes
@1 lead = square 75% decay 120 sustain 7 release 60
@2 bass = triangle release 20
@3 hat = noise short decay 40 sustain 0 volume 8
A t140 o5 l8 @lead $ e g a4 g e d4
B o3 l4 @bass $ c g a g
C o7 l8 @hat $ [c r]4
```

## Sets of instruments

`#set` gives the song ready instruments:

```mml
#synth fm
#set msx-music
A t110 o4 l8 @piano c e g > c < g e c4
B o2 l4 @acoustic-bass c g c g
```

Two sets come with the component, in
[tools/music_sets](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/tools/music_sets):

- `msx-music` for `fm`, with the numbers and names of the built-in instruments of the YM2413, the chip of MSX-MUSIC:
  1 `violin`, 2 `guitar`, 3 `piano`, 4 `flute`, 5 `clarinet`, 6 `oboe`, 7 `trumpet`, 8 `organ`, 9 `horn`,
  10 `synth`, 11 `harpsichord`, 12 `vibraphone`, 13 `synth-bass`, 14 `acoustic-bass`, 15 `electric-guitar`.
  The settings were made for this synthesizer, they are not those of the chip.
- `chip` for `chip` and `nes`: 0 `square`, 1 `lead`, 2 `thin`, 3 `pluck`, 4 `pad`, 5 `bass`, 6 `kick`, 7 `hat`,
  8 `snare`.

A set of your own is a file in the folder `sets` beside the songs, `main/sounds/sets/bells.mml` for `#set bells`. It has a
line `#synth` and instruments, no notes:

```mml
#synth fm
@1 bell = fm mod(mult 4 level 30 decay 900 sustain 0 release 700 percussive) car(attack 2 decay 5000 sustain 6 release 1200 percussive)
@2 glass = fm mod(mult 7 level 34 decay 400 sustain 0 release 300 percussive) car(attack 1 decay 3000 sustain 3 release 900 percussive)
```

A set of your own takes the place of a ready one with the same name. An instrument written in the song takes the place of the one
with the same number in the set. Of a song with `#set`, only the
instruments it uses get into the firmware.

A song without `#set` keeps every number from `@0` to the highest one it defines, the gaps included, at 28 bytes each on
`fm` and 10 on the other two. If any of them uses a setting the OPL2 does not have, all the `fm` instruments of the song take 56 bytes.
Number the instruments from 0 or 1 without gaps: one instrument `@90` makes a song 2.5 KB larger, or 5 KB.

## Echo

Short notes sound flat on their own; an echo gives them depth. There is no command for it, but two more channels will do: they
play the same notes later and quieter.

```mml
; the tune on A, its echo on B a quarter later and on C a half later
#synth fm
@1 = fm mod(mult 5 level 43 velocity 2 attack 12 decay 14000 sustain 0 release 2000 percussive) car(attack 12 decay 14000 sustain 0 release 2100)
A t120 v13
B r4 v7
C r2 v4
ABC @1 o4 l4 q2 $ e g b r a f+ d r
```

The line `ABC` gives the same notes to all three channels, and the rests before it make the delay. The rests stand before `$`, so
they are played once, and the delay stays the same on every round. `q2` keeps the notes short, or the echo
drowns in them.

One instrument serves all three channels. A lower `v` makes each repeat quieter, and `velocity` on the modulator makes it duller as
well. A larger `velocity` takes more of the brightness away from the repeats. If they should also start more softly or die away more
slowly, give `B` and `C` an instrument of their own with a longer `attack` and `release`.

For a simpler echo, leave out `C`. On `chip` and `nes` the same lines work with an instrument of that synthesizer; there is no `velocity`
there, so the repeats are only quieter.

## Loudness

One channel at full volume (`v15`, an instrument with `volume 15`, the envelope at its top) reaches a quarter of
full scale, so four such channels fit without distortion. With `connect add` a channel can be twice as loud. When
there are more, lower `v`: the mixer cuts off what goes over the scale, and that is heard as crackling.

Recorded sounds are added to the same sum, so leave some room for them too, or lower the music while a sound plays:
`fm_synth_output_music_level()` in [the API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md#volumes).

## Errors

The build stops at a mistake and names the file, the line and the column:

```
/home/me/clock/main/sounds/morning.mml: line 4, column 22: 'x' is no command of the notes
```
