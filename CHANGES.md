# Changes

## Unreleased

The first version. The code comes from the game engine
[DGX-GE](https://github.com/jef-sure/esp32-component-dgx-ge), where it is the
sound of games; here it depends on ESP-IDF alone. The files of sounds and the
songs keep the formats they had there (`DGSN` 1 and 2, `DGMU` 1 and 2), and
the same song gives the same samples, made in blocks: `fm` takes a quarter fewer
instructions than it did there. Two faults of its fades are gone: the last sample
of a music faded out to silence sounded at full volume, a click; and a music asked
for just as another was about to fade in, still silent, never began.

- Music by notes on three synthesizers: `fm`, after the OPL2, the default one;
  `chip`, a square, a triangle and noise; `nes`, after the 2A03. A song is a
  text in MML of up to eight channels; two sets of instruments come with the
  component. `fm_synth_use()` in CMake chooses which synthesizers the firmware
  carries.
- A mixer of recorded sounds: WAV files kept as IMA ADPCM or 8 bits, mono or
  stereo, played on voices beside the music, with separate volumes, and fades
  from one song to another.
- `fm_synth_sounds(<folder> PREFIX <P>)`: a folder of WAV files and songs built
  into the firmware by one line of CMake, with a header of their numbers. The
  same from the command line and from Python, `tools/fm_synth_sounds.py`.
- `fm_synth_output_open()`: the mixer under a FreeRTOS lock as the source of a
  task that feeds the speaker, that of jef-sure/boards or the program's own.
- A song without the mixer (`fm_synth.h`), written to a WAV file or compiled to
  WebAssembly: `tools/synth/`. The mixer and the synthesizers built on a
  computer with make: `host/fm_synth_host.mk`.
- The example `chimes`: a melody, a tick every second and a bell on the button,
  for the CYD (ESP32-2432S028R) and for a computer.
