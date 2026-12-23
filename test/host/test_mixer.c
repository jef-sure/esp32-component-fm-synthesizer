/*
 * A blob of sounds and the mixer: 8 bits as given, IMA ADPCM as decoded apart from the component's C (make_sounds.py),
 * stereo as the middle and the side, a rate of its own (each sample held), a sound going round, voices summed and
 * kept within 16 bits, stop, the oldest voice giving way, the volume of all, pan, the program's output; the platform's
 * lock taken by every call, a task filling while the program plays and stops.
 */
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <string.h>

#include "check.h"
#include "fm_synth_mixer.h"
#include "read_file.h"
#include "test_given.h"
#include "test_sounds.h"

/* A lock that counts: taken once a call, never twice, always given back. */
static int  takes;
static bool taken;

static void count_lock(bool take)
{
    CHECK(taken != take);
    taken = take, takes += take;
}

/* The board's way: a task of its own filling, the program playing and stopping meanwhile; a real lock between them. */
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static atomic_bool     filled;

static void mutex_lock(bool take)
{
    if (take) pthread_mutex_lock(&mutex);
    else pthread_mutex_unlock(&mutex);
}

static void *sound_task(void *mixer)
{
    int16_t out[32];
    while (!filled) fm_synth_mixer_fill(mixer, out, 32), sched_yield(); /* the board's write waits, its lock free */
    return NULL;
}

int main(int argc, char **argv)
{
    char   path[512];
    size_t size;
    snprintf(path, sizeof path, "%s/test_sounds.bin", argc > 1 ? argv[1] : ".");
    uint8_t *blob = read_file(path, &size);
    CHECK(blob);
    if (!blob) return 1;
    fm_synth_sounds_t sounds;
    CHECK(size == test_sounds_size && fm_synth_sounds_open(&sounds, blob, size) && sounds.count == TEST_SOUND_COUNT);

    /* the names of the files, by their numbers and back; a blob without names has none */
    CHECK(fm_synth_sounds_find(&sounds, "tone", false) == TEST_SOUND_TONE && fm_synth_sounds_find(&sounds, "step", false) == TEST_SOUND_STEP);
    CHECK(fm_synth_sounds_find(&sounds, "hush", false) == TEST_SOUND_HUSH && fm_synth_sounds_find(&sounds, "hus", false) == -1);
    CHECK(fm_synth_sounds_find(&sounds, "tone", true) == -1 && fm_synth_sounds_find(&sounds, NULL, false) == -1);
    CHECK(!strcmp(fm_synth_sounds_name(&sounds, TEST_SOUND_WIDE, false), "wide") && !fm_synth_sounds_name(&sounds, TEST_SOUND_COUNT, false));
    CHECK(!fm_synth_sounds_name(&sounds, -1, false) && !fm_synth_sounds_name(&sounds, 0, true));
    {
        /* the blob of its entries and data alone, as before 0.1.1: it opens and plays, with no names */
        const size_t bare = blob[size - 8] | blob[size - 7] << 8 | blob[size - 6] << 16 | (size_t)blob[size - 5] << 24;
        fm_synth_sounds_t old;
        CHECK(bare < size && fm_synth_sounds_open(&old, blob, bare) && old.count == TEST_SOUND_COUNT);
        CHECK(fm_synth_sounds_find(&old, "tone", false) == -1 && !fm_synth_sounds_name(&old, 0, false));
        /* names that do not fill their room are none */
        uint8_t *cut = malloc(size);
        memcpy(cut, blob, size);
        cut[bare] = 0;
        fm_synth_sounds_t broken;
        CHECK(fm_synth_sounds_open(&broken, cut, size) && fm_synth_sounds_find(&broken, "tone", false) == -1);
        free(cut);
    }

    /* lengths and rates; a name only has none */
    uint16_t rate;
    CHECK(fm_synth_sounds_length(&sounds, TEST_SOUND_STEP, &rate) == 0 && rate == 0);
    CHECK(fm_synth_sounds_length(&sounds, TEST_SOUND_TONE, &rate) == 6 && rate == 8000);
    CHECK(fm_synth_sounds_length(&sounds, TEST_SOUND_WIDE, &rate) == 64 && rate == 22050);
    CHECK(fm_synth_sounds_length(&sounds, 99, NULL) == 0);

    /* 8 bits at the output's rate: the samples themselves, then silence and the voice free */
    fm_synth_mixer_t m;
    int16_t        out[512];
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 8000, 1));
    CHECK(fm_synth_mixer_play(&m, TEST_SOUND_STEP, 255, 0) == -1); /* no samples: no voice */
    CHECK(fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0) >= 0 && fm_synth_mixer_busy(&m));
    fm_synth_mixer_fill(&m, out, 8);
    CHECK(memcmp(out, tone_given, sizeof(tone_given)) == 0 && out[6] == 0 && out[7] == 0 && !fm_synth_mixer_busy(&m));

    /* the output twice the sound's rate: each sample held for two */
    fm_synth_mixer_free(&m);
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 16000, 1));
    fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0);
    fm_synth_mixer_fill(&m, out, 12);
    bool held = true;
    for (int i = 0; i < 12; ++i) held &= out[i] == tone_given[i / 2];
    CHECK(held);
    fm_synth_mixer_free(&m);

    /* ADPCM: as decoded apart from the component's C, and near what was given */
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 8000, 1));
    fm_synth_mixer_play(&m, TEST_SOUND_BEEP, 255, 0);
    fm_synth_mixer_fill(&m, out, 200);
    CHECK(memcmp(out, beep_decoded, sizeof(beep_decoded)) == 0);
    int worst = 0;
    for (int i = 0; i < 200; ++i) worst = abs(out[i] - beep_given[i]) > worst ? abs(out[i] - beep_given[i]) : worst;
    CHECK(worst < 600); /* a tone of 9000: within a few percent */

    /* going round: the four samples again and again, until stopped */
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 10);
    bool round = true;
    for (int i = 0; i < 10; ++i) round &= out[i] == hum_given[i % 4];
    CHECK(round && fm_synth_mixer_busy(&m));
    fm_synth_mixer_stop(&m, TEST_SOUND_HUM);
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(out[0] == 0 && !fm_synth_mixer_busy(&m));

    /* two voices summed; past 16 bits kept at its end */
    fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0);
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 5);
    CHECK(out[0] == 256 && out[1] == 512 + 256 && out[2] == 768 - 256 && out[3] == 32767 && out[4] == -32768 + 256);
    /* the same sound again: from its start, on its own voice */
    fm_synth_mixer_stop(&m, -1);
    fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0);
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0) == 0);
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(out[0] == 0 && out[1] == 256);
    /* the volume of all: silent, then half */
    fm_synth_mixer_volume(&m, 0);
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(out[0] == 0 && out[1] == 0);
    fm_synth_mixer_volume(&m, 128);
    fm_synth_mixer_stop(&m, -1);
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 1);
    CHECK(out[0] == 129); /* 255 is the sample itself: 128 a hair over half */
    fm_synth_mixer_free(&m);

    /* no voice free: the oldest gives way */
    CHECK(fm_synth_mixer_init(&m, &sounds, 2, 8000, 1));
    CHECK(fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0) == 0 && fm_synth_mixer_play(&m, TEST_SOUND_BEEP, 255, 0) == 1);
    CHECK(fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0) == 0 && m.voices[0].sound == TEST_SOUND_TONE && m.voices[1].sound == TEST_SOUND_BEEP);
    fm_synth_mixer_free(&m);

    /* stereo as the middle and the side: left and right as decoded apart; on a mono output made one */
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 22050, 2));
    fm_synth_mixer_play(&m, TEST_SOUND_WIDE, 255, 0);
    fm_synth_mixer_fill(&m, out, 64);
    bool wide = true;
    for (int i = 0; i < 64; ++i) wide &= out[2 * i] == wide_decoded[i][0] && out[2 * i + 1] == wide_decoded[i][1];
    CHECK(wide);
    /* a mono sound on stereo by its pan: the middle both alike, the left side the right almost silent */
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(out[0] == 256 && out[1] == 256);
    fm_synth_mixer_stop(&m, -1);
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, -127);
    fm_synth_mixer_fill(&m, out, 1);
    CHECK(out[0] == 256 && out[1] == 1);
    fm_synth_mixer_free(&m);
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 22050, 1));
    fm_synth_mixer_play(&m, TEST_SOUND_WIDE, 255, 0);
    fm_synth_mixer_fill(&m, out, 64);
    bool one = true;
    for (int i = 0; i < 64; ++i) one &= out[i] == (int16_t)((wide_decoded[i][0] + wide_decoded[i][1]) / 2);
    CHECK(one);

    /* a sound made quieter in the blob (its gain): its samples so, nothing at play */
    fm_synth_mixer_free(&m);
    CHECK(fm_synth_mixer_init(&m, &sounds, 4, 8000, 1));
    fm_synth_mixer_play(&m, TEST_SOUND_HUSH, 255, 0);
    fm_synth_mixer_fill(&m, out, 4);
    CHECK(out[0] == 0 && out[1] == 256 && out[2] == 256 && out[3] == 512);

    /* the program's output: play and stop by number */
    const fm_synth_output_t program = fm_synth_mixer_output(&m);
    fm_synth_output_stop(&program, -1);
    fm_synth_output_play(&program, TEST_SOUND_HUM);
    CHECK(fm_synth_mixer_busy(&m));
    fm_synth_output_stop(&program, TEST_SOUND_HUM);
    CHECK(!fm_synth_mixer_busy(&m));

    /* the platform's lock: taken by every call, the output's too, once; a freed mixer keeps it and gives silence */
    m.lock = count_lock;
    fm_synth_output_play(&program, TEST_SOUND_HUM);
    CHECK(takes == 1 && !taken);
    fm_synth_output_stop(&program, TEST_SOUND_HUM);
    CHECK(takes == 2);
    fm_synth_mixer_play(&m, TEST_SOUND_TONE, 255, 0), fm_synth_mixer_stop(&m, -1), fm_synth_mixer_volume(&m, 255);
    CHECK(!fm_synth_mixer_busy(&m) && takes == 6);
    fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0);
    fm_synth_mixer_fill(&m, out, 4);
    CHECK(takes == 8 && out[0] != 0);
    fm_synth_mixer_free(&m);
    CHECK(takes == 9 && !taken && m.lock == count_lock && !m.voices);
    out[0] = out[1] = 1;
    fm_synth_mixer_fill(&m, out, 2);
    CHECK(takes == 10 && out[0] == 0 && out[1] == 0 && fm_synth_mixer_play(&m, TEST_SOUND_HUM, 255, 0) == -1);

    /* a task filling while the program plays and stops through its output: every voice whole whenever it is read */
    CHECK(fm_synth_mixer_init(&m, &sounds, 2, 8000, 1) && !m.lock);
    m.lock = mutex_lock;
    pthread_t task;
    CHECK(pthread_create(&task, NULL, sound_task, &m) == 0);
    for (int i = 0; i < 20000; ++i) {
        fm_synth_output_play(&program, i & 1 ? TEST_SOUND_HUM : TEST_SOUND_WIDE);
        if (!(i & 7)) fm_synth_output_stop(&program, -1);
    }
    filled = true;
    pthread_join(task, NULL);
    fm_synth_mixer_free(&m);

    /* not a blob of sounds, or one cut short: refused */
    uint8_t bad[64];
    memcpy(bad, blob, sizeof(bad));
    CHECK(!fm_synth_sounds_open(&sounds, bad, 8 + 12 * 2));
    bad[0] ^= 1;
    CHECK(!fm_synth_sounds_open(&sounds, bad, sizeof(bad)));
    /* cut short in its data; cut in its names, it opens without them */
    const size_t data_end = blob[size - 8] | blob[size - 7] << 8 | blob[size - 6] << 16 | (size_t)blob[size - 5] << 24;
    CHECK(!fm_synth_sounds_open(&sounds, blob, data_end - 1));
    CHECK(fm_synth_sounds_open(&sounds, blob, size - 1) && fm_synth_sounds_find(&sounds, "tone", false) == -1);
    {
        /* as many sounds as their number has room for: one past 32767 goes round too; no more than 32767 musics */
        enum { MANY = 40000, HEAD = 12 };
        uint8_t *many = calloc(1, HEAD + 12 * MANY + 4);
        memcpy(many, blob, 4);
        many[4] = 2, many[6] = MANY & 255, many[7] = MANY >> 8;
        uint8_t *last = many + HEAD + 12 * (MANY - 1);
        const uint32_t at = HEAD + 12 * MANY;
        last[0] = at & 255, last[1] = at >> 8 & 255, last[2] = at >> 16, last[4] = 4;
        last[8] = 8000 & 255, last[9] = 8000 >> 8, last[10] = 0x81;
        memcpy(many + at, "\xC0\xC0\xC0\xC0", 4);
        fm_synth_sounds_t most;
        fm_synth_mixer_t round;
        CHECK(fm_synth_sounds_open(&most, many, at + 4) && most.count == MANY && fm_synth_mixer_init(&round, &most, 1, 8000, 1));
        CHECK(fm_synth_mixer_play(&round, MANY - 1, 255, 0) == 0);
        int16_t out[16];
        fm_synth_mixer_fill(&round, out, 16);
        CHECK(out[15] == 64 * 256 && fm_synth_mixer_busy(&round));
        fm_synth_mixer_stop(&round, MANY - 1);
        CHECK(!fm_synth_mixer_busy(&round));
        fm_synth_mixer_free(&round);
        memset(many + 6, 0, at - 6);
        many[8] = MANY & 255, many[9] = MANY >> 8;
        CHECK(!fm_synth_sounds_open(&most, many, at + 4));
        free(many);
    }
    free(blob);
    CHECK_DONE();
}
