/*
 * Music by notes in the mixer (make_sounds.py): a square's period and duty sample by sample, the envelope's
 * shape, the noise's register, all against references worked out here; the clock at several rates, a tempo
 * changing; going round or ending; the music's own voice (no effect takes it, stopping the sounds leaves it), its
 * volume; the same music asked again goes on; a fade's last sample silent, a fade out from silence over at once, by any size of a fill; the
 * same samples however many are asked for at a time; the program's output playing and stopping it.
 */
#include <string.h>

#include "check.h"
#include "fm_synth_mixer.h"
#include "mu_sounds.h"
#include "read_file.h"

#define TOP (1u << 24)

static int16_t out[500000], other[500000];

/* A wave of +-32767 at the loudest channel (v15, an instrument of 15: a quarter of the scale) and an envelope's level. */
static int32_t sample_of(int32_t w, uint32_t env)
{
    return ((w * 8192) >> 15) * (int32_t)(env >> 8) >> 16;
}

/* How many samples a mixer plays a music before it stops by itself (at most limit). */
static int length_of(fm_synth_sounds_t *sounds, int music, uint32_t rate, int limit)
{
    fm_synth_mixer_t m;
    CHECK(fm_synth_mixer_init(&m, sounds, 1, rate, 1));
    fm_synth_mixer_music(&m, music, 0);
    int n = 0;
    while (n < limit && fm_synth_mixer_music_now(&m) == music) fm_synth_mixer_fill(&m, out + n, 1), ++n;
    fm_synth_mixer_free(&m);
    return n;
}

int main(int argc, char **argv)
{
    char   path[512];
    size_t ssize;
    snprintf(path, sizeof path, "%s/mu_sounds.bin", argc > 1 ? argv[1] : ".");
    uint8_t *blob = read_file(path, &ssize);
    CHECK(blob && ssize == mu_sounds_size);
    if (!blob) return 1;
    fm_synth_sounds_t sounds;
    CHECK(fm_synth_sounds_open(&sounds, blob, ssize) && sounds.count == MU_SOUND_COUNT && sounds.musics == MU_MUSIC_COUNT);
    CHECK(blob[4] == 2); /* version 2: with music */
    uint16_t rate;
    CHECK(fm_synth_sounds_length(&sounds, MU_SOUND_CLICK, &rate) == 200 && rate == 8000); /* the sounds where they were */

    /* a square of 25%, 440 Hz at 8000: high while the phase (440 * 2^32 / 8000 a sample) is under a quarter */
    fm_synth_mixer_t m;
    CHECK(fm_synth_mixer_init(&m, &sounds, 1, 8000, 1) && m.music);
    CHECK(fm_synth_mixer_music_now(&m) == -1);
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0) && fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE);
    fm_synth_mixer_fill(&m, out, 16002);
    const uint32_t step = (uint32_t)(((uint64_t)440 << 32) / 8000);
    bool exact = true;
    int  rises = 0, high = 0;
    for (int i = 0; i < 16000; ++i) {
        const int32_t want = (uint32_t)(i * step) < (1u << 30) ? 8191 : -8192;
        exact &= out[i] == want;
        high += out[i] > 0, rises += i && out[i] > 0 && out[i - 1] < 0;
    }
    CHECK(exact);
    CHECK(rises >= 879 && rises <= 880 && high >= 3990 && high <= 4010); /* 880 periods in 2 s, a quarter of each high */
    CHECK(out[16000] == 0 && out[16001] == 0 && fm_synth_mixer_music_now(&m) == -1); /* a whole note at 120: 2 s, then over */
    fm_synth_mixer_free(&m);

    /* the envelope: attack 80 samples, decay 160 to 5/15, held, at the gate (half the note) release 240; the wave a square of 50% of o0 c */
    CHECK(fm_synth_mixer_init(&m, &sounds, 1, 8000, 1));
    fm_synth_mixer_music(&m, MU_MUSIC_ENVELOPE, 0);
    fm_synth_mixer_fill(&m, out, 8001);
    {
        const uint32_t s = (uint32_t)((5ull << 24) / 15), wstep = (uint32_t)(((uint64_t)(535809u << 1) << 16) / 8000);
        uint32_t env = 0, d = 0, phase = 0;
        int      stage = 1;
        bool     same = true;
        for (int i = 0; i < 8001; ++i) {
            if (i == 4000) stage = 4, d = env / 240;
            if (stage == 1) {
                if (TOP - env <= TOP / 80) env = TOP, stage = 2, d = (TOP - s) / 160;
                else env += TOP / 80;
            } else if (stage == 2) {
                if (env - s <= d) env = s, stage = 3;
                else env -= d;
            } else if (stage == 4) {
                if (env <= d) env = 0, stage = 0;
                else env -= d;
            }
            const int32_t want = stage || env ? sample_of(phase < (1u << 31) ? 32767 : -32767, env) : 0;
            same &= out[i] == want;
            phase += wstep;
        }
        CHECK(same);
    }
    /* the top a sample late: the steps of TOP / 80 fall short by their rounding */
    CHECK(abs(out[79]) < 8191 && abs(out[80]) == 8191 && abs(out[239]) > 2730 && abs(out[240]) == 2730 && abs(out[3999]) == 2730); /* the top, the sustain held */
    CHECK(abs(out[4119]) > 1300 && abs(out[4119]) < 1400 && out[4239] == 0 && out[7999] == 0); /* half way down, silent */
    CHECK(fm_synth_mixer_music_now(&m) == -1);
    fm_synth_mixer_free(&m);

    /* noise: the register of 15 bits (bit 0 out, bits 0 ^ 1 in at the top), shifted 16 times o4 c a second; the same every time */
    for (int round = 0; round < 2; ++round) {
        CHECK(fm_synth_mixer_init(&m, &sounds, 1, 8000, 1));
        fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 0);
        fm_synth_mixer_fill(&m, round ? other : out, 4000);
        fm_synth_mixer_free(&m);
    }
    {
        const uint32_t shifts = (uint32_t)((uint64_t)(535809u << 5) * 16 / 8000);
        uint32_t lfsr = 1, phase = 0;
        bool     same = true;
        int      ups  = 0;
        for (int i = 0; i < 4000; ++i) {
            same &= out[i] == (lfsr & 1 ? 8191 : -8192);
            ups += out[i] > 0;
            phase += shifts;
            for (uint32_t n = phase >> 16; n; --n) lfsr = lfsr >> 1 | ((lfsr ^ lfsr >> 1) & 1) << 14;
            phase &= 0xFFFF;
        }
        CHECK(same && memcmp(out, other, 4000 * sizeof(out[0])) == 0 && ups > 1600 && ups < 2400); /* about as many up as down */
    }

    /* the clock: a quarter at 150 is 0.4 s at every rate, then a rest as long, then over; at 144 and 22050 9187.5: 9188 */
    static const uint32_t rates[] = {8000, 11025, 22050, 44100, 48000};
    for (int k = 0; k < 5; ++k) {
        const int n = (int)(rates[k] * 2 / 5);
        CHECK(length_of(&sounds, MU_MUSIC_CLOCK, rates[k], 100000) == 2 * n + 1);
        bool rest = true;
        for (int i = n; i < 2 * n; ++i) rest &= out[i] == 0;
        CHECK(out[n - 1] != 0 && out[0] != 0 && rest);
    }
    CHECK(length_of(&sounds, MU_MUSIC_ODD, 22050, 100000) == 9190 && out[9187] != 0 && out[9188] == 0); /* the release, then over */
    /* a tempo changing: c4 at 120 (4000), r4, then at 240 c4 (2000), r4, c4&c4 (4000), r4 (2000) */
    CHECK(length_of(&sounds, MU_MUSIC_TEMPO, 8000, 100000) == 18001);
    CHECK(out[3999] && !out[4000] && !out[7999] && out[8000] && out[9999] && !out[10000] && !out[11999] && out[12000] && out[15999] && !out[16000]);

    /* going round from its loop point: playing still after a minute; one channel of it ends, the other goes on */
    CHECK(length_of(&sounds, MU_MUSIC_ROUND, 8000, 60 * 8000) == 60 * 8000);
    bool sounding = false;
    for (int i = 59 * 8000; i < 60 * 8000; ++i) sounding |= out[i] != 0;
    CHECK(sounding);

    /* the music's own voice: effects on the only voice, the oldest giving way, then stop(-1): the music the same throughout */
    fm_synth_mixer_t alone, click;
    CHECK(fm_synth_mixer_init(&m, &sounds, 1, 8000, 1) && fm_synth_mixer_init(&alone, &sounds, 1, 8000, 1) && fm_synth_mixer_init(&click, &sounds, 1, 8000, 1));
    fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0), fm_synth_mixer_music(&alone, MU_MUSIC_SQUARE, 0);
    fm_synth_mixer_fill(&m, out, 100), fm_synth_mixer_fill(&alone, other, 100);
    CHECK(memcmp(out, other, 100 * sizeof(out[0])) == 0);
    for (int i = 0; i < 3; ++i) CHECK(fm_synth_mixer_play(&m, MU_SOUND_CLICK, 255, 0) == 0);
    fm_synth_mixer_play(&click, MU_SOUND_CLICK, 255, 0);
    fm_synth_mixer_fill(&m, out, 50), fm_synth_mixer_fill(&alone, other, 50), fm_synth_mixer_fill(&click, other + 50, 50);
    bool summed = true;
    for (int i = 0; i < 50; ++i) summed &= out[i] == other[i] + other[50 + i];
    CHECK(summed && fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE);
    fm_synth_mixer_stop(&m, -1);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE && !fm_synth_mixer_busy(&m));
    fm_synth_mixer_fill(&m, out, 100), fm_synth_mixer_fill(&alone, other, 100);
    CHECK(memcmp(out, other, 100 * sizeof(out[0])) == 0);
    /* its volume, apart from the sounds' and under the volume of all */
    fm_synth_mixer_music_volume(&m, 128);
    fm_synth_mixer_fill(&m, out, 100), fm_synth_mixer_fill(&alone, other, 100);
    bool half = true;
    for (int i = 0; i < 100; ++i) half &= out[i] == (other[i] * 129 >> 8);
    CHECK(half);
    fm_synth_mixer_music_volume(&m, 255), fm_synth_mixer_volume(&m, 0);
    fm_synth_mixer_fill(&m, out, 10), fm_synth_mixer_fill(&alone, other, 10);
    CHECK(out[0] == 0 && out[9] == 0);
    fm_synth_mixer_volume(&m, 255);
    /* the two buses: the effects' at 0 leaves the music alone; the music's at 0 the click alone, both at their volume */
    fm_synth_mixer_play(&m, MU_SOUND_CLICK, 255, 0), fm_synth_mixer_play(&click, MU_SOUND_CLICK, 255, 0);
    fm_synth_mixer_effects_volume(&m, 0);
    fm_synth_mixer_fill(&m, out, 20), fm_synth_mixer_fill(&alone, other, 20), fm_synth_mixer_fill(&click, other + 20, 20);
    CHECK(memcmp(out, other, 20 * sizeof(out[0])) == 0 && other[20] != 0);
    fm_synth_mixer_effects_volume(&m, 128), fm_synth_mixer_music_volume(&m, 0);
    fm_synth_mixer_fill(&m, out, 20), fm_synth_mixer_fill(&alone, other, 20), fm_synth_mixer_fill(&click, other + 20, 20);
    bool bus = true;
    for (int i = 0; i < 20; ++i) bus &= out[i] == (other[20 + i] * 129 >> 8);
    CHECK(bus);
    fm_synth_mixer_effects_volume(&m, 255), fm_synth_mixer_music_volume(&m, 255), fm_synth_mixer_stop(&m, -1);
    /* the same music asked again goes on; stopped, then asked, from its start */
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0));
    fm_synth_mixer_fill(&m, out, 100), fm_synth_mixer_fill(&alone, other, 100);
    CHECK(memcmp(out, other, 100 * sizeof(out[0])) == 0);
    CHECK(!fm_synth_mixer_music(&m, -1, 0) && fm_synth_mixer_music_now(&m) == -1);
    fm_synth_mixer_fill(&m, out, 10);
    CHECK(out[0] == 0 && out[9] == 0);
    fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0);
    fm_synth_mixer_fill(&m, out, 10);
    CHECK(out[0] == 8191 && out[4] == 8191 && out[5] == -8192);
    CHECK(!fm_synth_mixer_music(&m, 255, 0) && !fm_synth_mixer_music(&m, MU_MUSIC_COUNT, 0) && fm_synth_mixer_music_now(&m) == -1); /* none such: stopped */
    /* asked with no fade while one fades out for another: at once, silence or a music */
    fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0), fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 100);
    CHECK(!fm_synth_mixer_music(&m, -1, 0) && fm_synth_mixer_music_now(&m) == -1);
    fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 0), fm_synth_mixer_music(&m, -1, 100);
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0) && fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE);
    fm_synth_mixer_fill(&m, out, 10);
    CHECK(out[0] == 8191 && out[4] == 8191 && out[5] == -8192);
    fm_synth_mixer_music(&m, -1, 0);
    /* a change by a fade of 100 ms (800 samples): the square out, down by a straight line, then the noise in from silence */
    fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 0);
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 100));
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE && abs(out[0]) > 8000 && abs(out[399]) > 3950 && abs(out[399]) < 4150);
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(abs(out[399]) < 60 && fm_synth_mixer_music_now(&m) == MU_MUSIC_NOISE);
    fm_synth_mixer_fill(&m, out, 800);
    CHECK(abs(out[0]) < 60 && abs(out[399]) > 3950 && abs(out[399]) < 4150 && abs(out[799]) > 8100);
    /* asked back while it fades out: it comes in again, and goes on */
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 100));
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_NOISE && abs(out[399]) < 4150);
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 100));
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_NOISE && abs(out[399]) > 8100);
    /* silence by a fade: the one playing until it is out; from silence a music comes in */
    CHECK(!fm_synth_mixer_music(&m, -1, 100));
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_NOISE);
    fm_synth_mixer_fill(&m, out, 401);
    CHECK(fm_synth_mixer_music_now(&m) == -1 && abs(out[390]) > 0 && abs(out[390]) < 120 && out[399] == 0 && out[400] == 0); /* its last sample silent as well */
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 100) && fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE);
    fm_synth_mixer_fill(&m, out, 800);
    CHECK(abs(out[0]) < 60 && abs(out[399]) > 3950 && abs(out[399]) < 4150 && abs(out[799]) > 8100);
    fm_synth_mixer_t wait[2];
    /* another asked for as a music is about to come in, still silent: it comes in all the same */
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 100));
    fm_synth_mixer_fill(&m, out, 800);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_NOISE);
    CHECK(fm_synth_mixer_music(&m, MU_MUSIC_SQUARE, 100));
    fm_synth_mixer_fill(&m, out, 1000);
    CHECK(fm_synth_mixer_music_now(&m) == MU_MUSIC_SQUARE && abs(out[999]) > 8100);
    CHECK(fm_synth_mixer_init(&wait[0], &sounds, 1, 8000, 1) && fm_synth_mixer_init(&wait[1], &sounds, 1, 8000, 1));
    for (int i = 0; i < 2; ++i) {
        fm_synth_mixer_music(&wait[i], MU_MUSIC_NOISE, 100), fm_synth_mixer_music(&wait[i], MU_MUSIC_SQUARE, 100);
        for (int at = 0, n = i ? 1 : 2000; at < 2000; at += n) fm_synth_mixer_fill(&wait[i], (i ? other : out) + at, n);
        CHECK(fm_synth_mixer_music_now(&wait[i]) == MU_MUSIC_SQUARE);
        fm_synth_mixer_free(&wait[i]);
    }
    CHECK(memcmp(out, other, 2000 * sizeof(out[0])) == 0 && abs(out[1999]) > 8100);
    /* the level by design: half over 100 ms, held, for the next music too; back the same way; the bus untouched */
    fm_synth_mixer_music_level(&m, 50, 100);
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(abs(out[399]) > 6050 && abs(out[399]) < 6250);
    fm_synth_mixer_fill(&m, out, 800);
    CHECK(abs(out[399]) > 4050 && abs(out[399]) < 4150 && abs(out[799]) > 4050 && abs(out[799]) < 4150);
    fm_synth_mixer_music(&m, MU_MUSIC_NOISE, 0);
    fm_synth_mixer_fill(&m, out, 10);
    CHECK(abs(out[9]) > 4050 && abs(out[9]) < 4150);
    fm_synth_mixer_music_level(&m, 100, 0);
    fm_synth_mixer_fill(&m, out, 10);
    CHECK(abs(out[9]) > 8100);
    /* a stereo output: the music in the middle */
    fm_synth_mixer_t wide;
    CHECK(fm_synth_mixer_init(&wide, &sounds, 1, 8000, 2));
    fm_synth_mixer_music(&wide, MU_MUSIC_SQUARE, 0);
    fm_synth_mixer_fill(&wide, out, 20);
    CHECK(out[0] == 8191 && out[1] == 8191 && out[38] == out[39] && out[38] != 0);
    fm_synth_mixer_free(&wide), fm_synth_mixer_free(&alone), fm_synth_mixer_free(&click);

    /* every music, a fade to the next one and one to silence: the same samples at once and by one, 2, 3 .. 70 of them */
    for (int i = 0; i < MU_MUSIC_COUNT; ++i) {
        fm_synth_mixer_t whole, parts;
        CHECK(fm_synth_mixer_init(&whole, &sounds, 1, 8000, 1) && fm_synth_mixer_init(&parts, &sounds, 1, 8000, 1));
        for (int stage = 0; stage < 3; ++stage) {
            const int music = stage == 0 ? i : stage == 1 ? (i + 1) % MU_MUSIC_COUNT : -1;
            fm_synth_mixer_music(&whole, music, stage ? 130 : 0), fm_synth_mixer_music(&parts, music, stage ? 130 : 0);
            fm_synth_mixer_fill(&whole, out, 9000);
            for (int at = 0, n = 1; at < 9000; at += n, n = n % 70 + 1) fm_synth_mixer_fill(&parts, other + at, n < 9000 - at ? n : 9000 - at);
            CHECK(memcmp(out, other, 9000 * sizeof(out[0])) == 0);
            CHECK(fm_synth_mixer_music_now(&whole) == fm_synth_mixer_music_now(&parts));
        }
        fm_synth_mixer_free(&whole), fm_synth_mixer_free(&parts);
    }

    /* the program's output: the music and which plays, its fade, its level */
    const fm_synth_output_t output = fm_synth_mixer_output(&m);
    fm_synth_output_music(&output, MU_MUSIC_THEME, 0);
    CHECK(fm_synth_output_music_now(&output) == MU_MUSIC_THEME);
    fm_synth_output_music(&output, 255, 0);
    CHECK(fm_synth_output_music_now(&output) == -1 && fm_synth_output_music_now(NULL) == -1 && fm_synth_output_music_now(&(fm_synth_output_t){0}) == -1);
    fm_synth_output_music(&(fm_synth_output_t){0}, 1, 0); /* an output without music: nothing */
    fm_synth_output_music(&output, MU_MUSIC_SQUARE, 0);
    fm_synth_output_music(&output, MU_MUSIC_NOISE, 100); /* the square out over 800 samples, then the noise in over as many */
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(fm_synth_output_music_now(&output) == MU_MUSIC_SQUARE && abs(out[399]) > 3950 && abs(out[399]) < 4150);
    fm_synth_mixer_fill(&m, out, 1200);
    CHECK(fm_synth_output_music_now(&output) == MU_MUSIC_NOISE && abs(out[1199]) > 8100);
    fm_synth_output_music_level(&output, 50, 100);
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(abs(out[399]) > 6050 && abs(out[399]) < 6250);
    fm_synth_mixer_fill(&m, out, 400);
    CHECK(abs(out[399]) > 4050 && abs(out[399]) < 4150);

    fm_synth_mixer_free(&m);
    CHECK(!m.music);

    /* sounds with no music need no state; a song that does not hold together: the blob refused */
    uint8_t *bad = malloc(ssize);
    memcpy(bad, blob, ssize);
    const uint32_t song = bad[12 + 12 + 0] | bad[12 + 12 + 1] << 8 | bad[12 + 12 + 2] << 16 | (uint32_t)bad[12 + 12 + 3] << 24;
    bad[song] ^= 1;
    CHECK(!fm_synth_sounds_open(&sounds, bad, ssize));
    bad[song] ^= 1;
    bad[song + 6] = 9; /* nine channels */
    CHECK(!fm_synth_sounds_open(&sounds, bad, ssize));
    CHECK(!fm_synth_sounds_open(&sounds, blob, 12 + 12 + 8 * MU_MUSIC_COUNT - 1));
    free(bad), free(blob);
    CHECK_DONE();
}
