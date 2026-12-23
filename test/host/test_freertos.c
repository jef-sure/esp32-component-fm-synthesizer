/*
 * A program's sound started on FreeRTOS (fm_synth_freertos.h), over a board of its own here: from a blob SOUNDS
 * (fm_synth_output_open: the mixer at the board's rate and volume, under a lock, the source of the board's task; none
 * when the board has no sound, the blob is none or not SOUNDS, the voices do not fit, its task does not start). Built
 * twice: a board with sound, and one without (BOARD_MUTE). The mutex of FreeRTOS is the stub's,
 * stubs/freertos/semphr.h.
 */
#include <string.h>

#include "check.h"
#include "fm_synth_freertos.h"

#ifdef BOARD_MUTE
static const uint32_t board_sound_rate = 0;
#else
static const uint32_t board_sound_rate = 22050;
#endif
static const uint8_t board_sound_volume = 77;

/* SOUNDS, version 1: one sound of 4 samples, 8 bits unsigned at 8000 Hz */
static const uint8_t blob[] = {
    'D', 'G', 'S', 'N', 1, 0, 1, 0,             /* the version, the count */
    20, 0, 0, 0, 4, 0, 0, 0, 0x40, 0x1F, 1, 0,  /* where its data is, its samples, its rate, pcm8 */
    192, 64, 255, 1,
};
enum { TONE = 0 };

/* the board's task: started or not, where it takes its samples */
static bool              starts = true;
static int               started;
static fm_synth_source_t source;
static void             *given;

static bool board_sound_start(fm_synth_source_t from, void *ctx, uint32_t *rate_out)
{
    ++started, source = from, given = ctx;
    CHECK(!rate_out); /* the component was told the rate */
    return starts;
}

static fm_synth_output_t open_sound(fm_synth_mixer_t *mixer, fm_synth_sounds_t *sounds, const void *from, size_t size, int voices)
{
    return fm_synth_output_open(mixer, sounds, from, size, voices, board_sound_rate, board_sound_volume, board_sound_start);
}

int main(void)
{
    fm_synth_mixer_t  mixer;
    fm_synth_sounds_t sounds;
    memset(&mixer, 0, sizeof mixer);
    fm_synth_output_t sound = open_sound(&mixer, &sounds, blob, sizeof blob, 3);
#ifdef BOARD_MUTE
    /* no sound on the board: nothing opened, nothing started, nothing kept */
    CHECK(!sound.play && !sound.stop && !started && !mixer.voices);
#else
    CHECK(sound.play && sound.ctx == &mixer && started == 1 && given == &mixer);
    CHECK(sounds.count == 1 && mixer.sounds == &sounds && mixer.voice_count == 3 && mixer.rate == 22050 && mixer.channels == 1);
    CHECK(mixer.volume == board_sound_volume && mixer.lock);
    /* it plays through the mixer: a voice taken */
    fm_synth_output_play(&sound, TONE);
    int busy = 0;
    for (int i = 0; i < mixer.voice_count; ++i) busy += mixer.voices[i].data != NULL;
    CHECK(busy == 1);
    /* the board's task takes the mixer's samples through the source: the tone sounds */
    int16_t samples[64];
    memset(samples, 0, sizeof samples);
    CHECK(source);
    source(given, samples, 64);
    int loud = 0;
    for (int i = 0; i < 64; ++i) loud += samples[i] != 0;
    CHECK(loud > 0);
    fm_synth_mixer_free(&mixer);

    /* its task does not start: the mixer given back, no output */
    starts = false, started = 0;
    memset(&mixer, 0, sizeof mixer);
    sound = open_sound(&mixer, &sounds, blob, sizeof blob, 3);
    CHECK(!sound.play && started == 1 && !mixer.voices && !mixer.lock);
    starts = true, started = 0;
#endif
    /* no blob, one that is not SOUNDS, one cut short, no voices: none, the board's task never started */
    memset(&mixer, 0, sizeof mixer);
    CHECK(!open_sound(&mixer, &sounds, NULL, 0, 3).play && !started);
    static const uint8_t other[sizeof blob] = {'D', 'G', 'M', 'U', 1, 0};
    CHECK(!open_sound(&mixer, &sounds, other, sizeof other, 3).play && !started);
    CHECK(!open_sound(&mixer, &sounds, blob, 1, 3).play && !started);
    CHECK(!open_sound(&mixer, &sounds, blob, sizeof blob, 0).play && !started && !mixer.voices);
    CHECK_DONE();
}
