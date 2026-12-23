# fm-synthesizer

[По-русски](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/README-ru.md)

fm-synthesizer adds sound to ESP-IDF programs. The main part is an FM synthesizer modelled on the OPL2,
the chip of the AdLib card. It plays music written as notes in a text file. There are also two simpler
synthesizers, `chip` (square, triangle, noise) and `nes` (the sound of the NES console), and a mixer that
plays recorded sounds over the music.

This is a song, three channels on FM:

```mml
; morning.mml: a tune, chords under it and a bass, in a loop
#synth fm
#set msx-music
A t126 o5 l8 @vibraphone v13 $ e g > c4 < b g e4   f a > c4 < a f d4   e g > c4 d c < b g   a4 b4 > c2
B o4 l8 @guitar v8 $ [c e g e]2   [< a > c f c]2   [c e g e]2   < f a > c < a > c e g e
C o2 l4 @acoustic-bass v12 $ c g c g   f > c < f > c <   c g c g   f g > c < c
```

It lies in the folder `main/sounds`. One line in `main/CMakeLists.txt` puts the folder into the firmware
and makes a header with the numbers of what is in it:

```cmake
fm_synth_sounds(sounds PREFIX CLOCK)
```

And this is the whole program that plays it:

```c
#include "boards.h"
#include "clock_sounds.h"
#include "fm_synth_freertos.h"

static fm_synth_mixer_t  mixer; /* it plays as long as the program runs */
static fm_synth_sounds_t sounds;

void app_main(void)
{
    board_sound_t speaker;
    if (!board_sound_init(&speaker)) return; /* a board without sound */
    const uint8_t volume = speaker.mixer_volume ? speaker.mixer_volume * 255 / 100 : 80; /* of 255 */

    const fm_synth_output_t sound = fm_synth_output_open(&mixer, &sounds, clock_sounds, clock_sounds_size, 4,
                                                         speaker.rate, volume, board_sound_start);
    fm_synth_output_music(&sound, CLOCK_MUSIC_MORNING, 0);
}
```

The speaker here is started by [jef-sure/boards](https://components.espressif.com/components/jef-sure/boards),
which describes how sound is wired on the board you choose. It is optional: [an amplifier on I2S](#an-amplifier-on-i2s-without-boards)
takes one more page of C.

## Why notes

This song takes 280 bytes of flash, and its loop is 7.6 seconds long. The same 7.6 seconds recorded at
22050 Hz would take 336 KB in 16 bits, or 84 KB in the 4-bit ADPCM this component uses for recordings. A
melody several minutes long still takes a few kilobytes, so notes suit music and recordings suit short
sounds: a tick, a bell, a word.

In exchange, the samples have to be computed while the music plays. FM synthesis does it with little
memory. A channel has two operators, each a wave with an envelope. One of them, the modulator, shifts the
phase of the other, and the timbre depends on the ratio of their frequencies and on how deep the shift
is. A dozen numbers in one line of text describe a bell, a piano or a trumpet. `chip` and `nes` take about
a third of the instructions, but their waves have a fixed shape and only the loudness changes along a note.

The synthesizers `fm`, `chip` and `nes` use only integer arithmetic, so they also run on chips without an FPU,
such as the ESP32-C3. A song also sounds the same everywhere: at the same sample rate every chip and a computer
get the same samples, so you can [listen to it on the computer](#listening-on-the-computer) before it goes to a
board.

I wrote the synthesizers and the mixer for my game engine [DGX-GE](https://github.com/jef-sure/esp32-component-dgx-ge).
But games are not the only programs that need music and signals, and a clock or a measuring device would have had to
take the whole engine to get them. So now they are a component of their own, which depends on ESP-IDF alone.

## Quick start

From an empty folder to a melody on a board. You need ESP-IDF 6 activated in the terminal; the component itself
works from 5.3.

```sh
idf.py create-project clock
cd clock
idf.py add-dependency "jef-sure/fm-synthesizer^0.1.0"
idf.py add-dependency "jef-sure/boards^0.2.10"
mkdir main/sounds
```

1. Save the song above as `main/sounds/morning.mml`.
2. Replace `main/clock.c` with the program above.
3. Replace `main/CMakeLists.txt` with these two lines. The order matters, `fm_synth_sounds()` goes after
   `idf_component_register()`:

   ```cmake
   idf_component_register(SRCS "clock.c")
   fm_synth_sounds(sounds PREFIX CLOCK)
   ```

4. Download the dependencies and choose the board. My example is the Cheap Yellow Display (CYD, ESP32-2432S028R). It has
   an amplifier and a speaker connector, so all you add is a speaker. In boards it is called `cyd_s028r`. If you have
   another board with sound, put its name from the [table of boards](https://github.com/jef-sure/esp32-component-boards#the-boards) there instead:

   ```sh
   idf.py reconfigure
   python3 managed_components/jef-sure__boards/tools/board_select.py cyd_s028r .
   ```

   The command writes the settings of the board's chip, memory and flash into the project.

5. Connect a speaker and the board, then:

   ```sh
   idf.py build flash monitor
   ```

The board can be changed later too: run `board_select.py` again with another name, and the program stays as it is. If
your board is not in the table, describe it in the project itself, as
[A board of your own, outside the component](https://github.com/jef-sure/esp32-component-boards/blob/main/docs/en/adding-a-board.md#a-board-of-your-own-outside-the-component)
tells. A project for several boards at once is described in
[Several boards](https://github.com/jef-sure/esp32-component-boards/blob/main/docs/en/choosing-a-board.md#several-boards).

## Recorded sounds

Put WAV files into the same folder: PCM, 8 or 16 bits, any rate up to 65535 Hz. The next build puts
`main/sounds/tick.wav` into the firmware as mono ADPCM, 11 KB for each second at 22050 Hz, and the program
plays it over the music by its number:

```c
fm_synth_output_play(&sound, CLOCK_SOUND_TICK);
```

The names of the files become names in C, so they consist of Latin letters, digits and `_` and do not
start with a digit: `my beep.wav` stops the build with a message that names the file.

The number 4 in `fm_synth_output_open()` is how many sounds can play at once. When there is no free place,
the oldest sound stops. The music has a separate place, and a sound never stops it.

A sound recorded at another rate is played at the right pitch, but the mixer only repeats or skips
samples to fit the rate and does not smooth between them. The cleanest result comes from a file at the rate of the output, 22050 Hz
on the CYD.

The example [chimes](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/examples/chimes)
has all of it together: a melody loops, a clock ticks every second, and the BOOT button of the CYD
strikes a bell. It builds for the CYD and for a Linux computer.

## An amplifier on I2S, without boards

This program needs nothing but ESP-IDF and this component. It plays through an I2S amplifier such as the
MAX98357A, on the pins named in its first `enum`. A task takes samples from the mixer and writes them to
I2S; `fm_synth_output_open()` gets the function that starts this task.

The project is made as in the [quick start](#quick-start), without the dependency on `jef-sure/boards` and without
step 4, the choice of the board. The song goes to `main/sounds/morning.mml`, and this program to `main/clock.c`. The pins here are for an
ESP32; set them to those your amplifier is wired to. For another chip, run for example `idf.py set-target esp32s3` before the
build.

```c
#include "clock_sounds.h"
#include "driver/i2s_std.h"
#include "fm_synth_freertos.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

enum { PIN_BCLK = 26, PIN_WS = 25, PIN_DATA = 22, RATE = 22050, FRAMES = 256 };

static i2s_chan_handle_t speaker;
static fm_synth_source_t source; /* gives the next samples: fm_synth_mixer_fill() inside */
static void             *source_ctx;

static void speaker_task(void *arg)
{
    static int16_t mono[FRAMES], both[2 * FRAMES];
    for (;;) {
        source(source_ctx, mono, FRAMES);
        for (int i = 0; i < FRAMES; ++i) both[2 * i] = both[2 * i + 1] = mono[i];
        size_t written;
        i2s_channel_write(speaker, both, sizeof(both), &written, portMAX_DELAY); /* waits for room: this sets the pace */
    }
}

static bool speaker_start(fm_synth_source_t from, void *ctx, uint32_t *rate_out)
{
    const i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    const i2s_std_config_t  std     = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED, .bclk = PIN_BCLK, .ws = PIN_WS, .dout = PIN_DATA, .din = I2S_GPIO_UNUSED},
    };
    if (i2s_new_channel(&channel, &speaker, NULL) != ESP_OK) return false;
    if (i2s_channel_init_std_mode(speaker, &std) != ESP_OK || i2s_channel_enable(speaker) != ESP_OK) return false;
    source = from, source_ctx = ctx;
    if (rate_out) *rate_out = RATE;
    return xTaskCreate(speaker_task, "speaker", 4096, NULL, 5, NULL) == pdPASS;
}

void app_main(void)
{
    static fm_synth_mixer_t  mixer; /* it plays as long as the program runs */
    static fm_synth_sounds_t sounds;

    const fm_synth_output_t sound = fm_synth_output_open(&mixer, &sounds, clock_sounds, clock_sounds_size, 4,
                                                         RATE, 80, speaker_start);
    fm_synth_output_music(&sound, CLOCK_MUSIC_MORNING, 0);
}
```

In `main/CMakeLists.txt` the lines of the quick start get the I2S driver, `esp_driver_i2s`:

```cmake
idf_component_register(SRCS "clock.c" PRIV_REQUIRES esp_driver_i2s)
fm_synth_sounds(sounds PREFIX CLOCK)
```

The samples are mono and are written to both channels: the ESP32 swaps neighbouring samples in 16-bit mono,
and in stereo it does not. [The API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md#stereo-and-a-task-of-your-own)
has a program with real stereo, where the task calls `fm_synth_mixer_fill()` directly.

## Listening on the computer

A song can be turned into a WAV file with the same C code that runs on the chip. It needs `make`, a C
compiler and Python. From the folder of the project, after its first build:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
make -C $T/synth BUILD=$PWD/build/synth
python3 -B $T/fm_synth_music.py main/sounds/morning.mml build/morning.dgmu
build/synth/fm_synth_wav build/morning.dgmu build/morning.wav 22050 30
```

The last two numbers are the sample rate and the length in seconds; a looping song is cut there.

If `make` stops with `ld: unrecognised emulation mode: elf_x86_64`, run these commands in a new terminal, without ESP-IDF
activated: the activated one finds the linker of the chip before that of the computer.

## What it costs

Code and tables in flash, for the ESP32, built by ESP-IDF 6.0.1 with its default optimization and measured by
`idf.py size-components`. The size depends on which synthesizers the firmware has: FM alone, unless
`main/CMakeLists.txt` says otherwise after `idf_component_register()`, for example `fm_synth_use(chip fm)`.

| synthesizers | the whole component, bytes |
|---|---|
| `fm` | 11129 |
| `chip` | 6939 |
| `nes` | 7437 |
| `chip nes fm` | 12870 |

2.5 KB of each is the mixer. The firmware of chimes takes 204 KB, most of it ESP-IDF; 10.5 KB are its two
recorded sounds and the melody, and the melody of 24 seconds is 518 bytes of that.

RAM: 28 bytes for the mixer, 60 for each sound that can play at once, and for the music 84 bytes and 76 more for
each channel of the largest song. For the program above that is 580 bytes, plus a FreeRTOS mutex and
the stack and buffers of the task that sends the samples. Without `fm` in the firmware the music takes 68
bytes and 36 for each channel.

Processor time is an estimate from the number of instructions, not a measurement on a chip: about 130
instructions for each sample of an `fm` channel, up to 270 with vibrato and tremolo, and about 40 for `chip` and `nes`.
Four `fm` channels at 22050 Hz are 11 million instructions a second, 5% of one core at 240 MHz if every instruction took one
cycle. Waiting for the flash adds to this.

## Limits

- One mixer in a program. It is opened once and works until the program ends; there is no function that
  closes the sound. A board has one speaker, and to close the mixer safely the task that takes samples from it would have
  to be stopped first. Silence is `fm_synth_output_stop(&sound, -1)` for the sounds and
  `fm_synth_output_music(&sound, -1, 0)` for the music.
- `fm_synth_output_open()` gives mono. Stereo needs a few more lines and
  [a task of your own](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md#stereo-and-a-task-of-your-own);
  the music is in the middle there.
- One song plays at a time, with up to eight channels. Songs change at once or with a fade.
- No MIDI: neither files nor input. A song is written as text and is assembled during the build.
- No recording from a microphone, and no MP3 or other compressed formats except its ADPCM.
- FM follows the structure of the OPL2, but it is not an emulator: it does not take register dumps of
  the chip or its instrument files.

## When something is wrong

- **`Unknown CMake command "fm_synth_sounds"`**: the line comes before `idf_component_register()`, or
  `jef-sure/fm-synthesizer` is missing from the dependencies in `main/idf_component.yml`.
- **A replaced file sounds as before**: the build compares the times of files. If the new `tick.wav` is
  older than the last build, for example after `mv` or `cp -p`, it is not noticed. Run `touch main/sounds/tick.wav`
  and build again. A file added, removed or renamed is noticed without this.
- **`fm-synth: music 0: its synthesizer chip is not in this build`** in the log, and no music: the song has
  `#synth chip`, and the firmware has only `fm`. Add `fm_synth_use(chip fm)` after `idf_component_register()`.
- **An error in the notes** stops the build with the file, the line and the column.

## Documentation

- [Music by notes](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/music-en.md): the
  language, the instruments, the three synthesizers, the ready sets of instruments.
- [The API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md): the output, the
  mixer, the lock, volumes, sounds that repeat or are stereo, the command line, a song without the mixer, the
  browser, a build on the computer with make.
- [CHANGES.md](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/CHANGES.md)

License: MIT.
