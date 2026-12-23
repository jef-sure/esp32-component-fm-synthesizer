/*
 * The streams of the sounds and songs of make_sounds.py, as their CRC-32s in golden.txt: every blob, every song by its
 * player at 8000, 22050 and 44100 Hz (20 s at most), the mixer's streams, mono and stereo. A change of a sample or of
 * a byte of a blob is seen here, whatever the other tests think of it. A blob is two lines: what it was before it had
 * names, and its names, with the offset and the mark after them.
 *
 *     test_golden <dir of the blobs> golden.txt     compares, telling each line that differs
 *     test_golden <dir of the blobs>                prints the lines: a change that is meant goes into golden.txt so
 */
#include <string.h>

#include "check.h"
#include "fm_synth.h"
#include "fm_synth_mixer.h"
#include "read_file.h"

static const uint32_t RATES[] = {8000, 22050, 44100};

/* CRC-32 (zlib's) of what comes in parts, from 0. */
static uint32_t crc32(uint32_t crc, const void *data, size_t size)
{
    const uint8_t *p = data;
    crc              = ~crc;
    while (size--) {
        crc ^= *p++;
        for (int i = 0; i < 8; ++i) crc = crc >> 1 ^ (crc & 1 ? 0xEDB88320u : 0);
    }
    return ~crc;
}

/* The lines of golden.txt to compare with; NULL: the lines are printed. */
static char *golden;

static void said(uint32_t crc, size_t size, const char *name)
{
    char line[128];
    snprintf(line, sizeof line, "%08x %8zu %s\n", (unsigned)crc, size, name);
    if (!golden) {
        fputs(line, stdout);
        return;
    }
    if (strncmp(golden, line, strlen(line)) == 0) {
        golden += strlen(line);
        return;
    }
    const char *end = strchr(golden, '\n');
    fprintf(stderr, "golden.txt: %.*s\n      now: %s", end ? (int)(end - golden) : 0, golden, line);
    ++check_failures;
    if (end) golden = (char *)end + 1;
}

/* The mixer's stream as it is filled: its CRC and size. */
typedef struct {
    fm_synth_mixer_t m;
    uint32_t         crc;
    size_t           size;
} stream_t;

static void fill(stream_t *s, int frames)
{
    static int16_t buf[2 * 512];
    while (frames > 0) {
        const int n = frames < 512 ? frames : 512;
        fm_synth_mixer_fill(&s->m, buf, n);
        const size_t bytes = (size_t)n * s->m.channels * sizeof(buf[0]);
        s->crc             = crc32(s->crc, buf, bytes);
        s->size += bytes;
        frames -= n;
    }
}

static void mix(const fm_synth_sounds_t *sounds, const char *name, int rate, int channels)
{
    stream_t          s = {0};
    fm_synth_mixer_t *m = &s.m;
    CHECK(fm_synth_mixer_init(m, sounds, sounds->count, (uint32_t)rate, channels));
    /* each sound in turn on a voice, to its end, a second of it at most */
    for (int i = 0; i < sounds->count; ++i) {
        fm_synth_mixer_play(m, i, 255, 0);
        for (int f = 0; f < rate && fm_synth_mixer_busy(m); f += 64) fill(&s, 64);
        fm_synth_mixer_stop(m, -1);
    }
    /* all together, at several volumes and pans, with the music; then its level, its bus, the volume of all, a fade */
    for (int i = 0; i < sounds->count; ++i) fm_synth_mixer_play(m, i, (uint8_t)(255 - 30 * (i % 6)), (int8_t)(127 - 50 * (i % 6)));
    if (sounds->musics) fm_synth_mixer_music(m, 0, 0);
    fill(&s, rate);
    fm_synth_mixer_music_level(m, 40, 200);
    fill(&s, rate / 2);
    fm_synth_mixer_music_volume(m, 180);
    fm_synth_mixer_effects_volume(m, 150);
    fm_synth_mixer_volume(m, 200);
    for (int i = 0; i < sounds->count; ++i) fm_synth_mixer_play(m, i, 255, 0);
    fill(&s, rate / 2);
    fm_synth_mixer_music(m, -1, 300);
    fill(&s, rate / 2);
    fm_synth_mixer_free(m);
    char line[96];
    snprintf(line, sizeof line, "%s mixer %d %s", name, rate, channels == 2 ? "stereo" : "mono");
    said(s.crc, s.size, line);
}

static uint32_t u32(const uint8_t *p)
{
    return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
}

int main(int argc, char **argv)
{
    static const struct {
        const char *name;
        bool        mixed; /* its mixer's stream too */
    } blobs[] = {{"test_sounds", true}, {"mu_sounds", false}, {"sy_sounds", false},
                 {"test_chip_sounds", true}, {"test_fm_sounds", true}, {"test_nes_sounds", true}};
    char     *lines = NULL;
    char      path[512], name[96];
    size_t    size;
    if (argc > 2) {
        uint8_t *text = read_file(argv[2], &size);
        CHECK(text);
        if (!text) return 1;
        golden = lines = calloc(size + 1, 1);
        memcpy(lines, text, size), free(text);
    }
    for (size_t b = 0; b < sizeof(blobs) / sizeof(blobs[0]); ++b) {
        snprintf(path, sizeof path, "%s/%s.bin", argc > 1 ? argv[1] : ".", blobs[b].name);
        uint8_t          *blob = read_file(path, &size);
        fm_synth_sounds_t sounds;
        const bool        opened = blob && fm_synth_sounds_open(&sounds, blob, size);
        CHECK(opened);
        if (!opened) return 1;
        /* the names follow the rest (fm_synth_mixer.c): the offset of the first, then the mark */
        const size_t data = size >= 8 && u32(blob + size - 4) == 0x4D4E4744u ? u32(blob + size - 8) : size;
        CHECK(data < size);
        said(crc32(0, blob, data), data, blobs[b].name);
        snprintf(name, sizeof name, "%s names", blobs[b].name);
        said(crc32(0, blob + data, size - data), size - data, name);
        for (int i = 0; !blobs[b].mixed && i < sounds.musics; ++i) {
            const uint8_t *e = blob + 12 + 12 * sounds.count + 8 * i;
            for (int r = 0; r < 3; ++r) {
                const size_t frames = 20 * RATES[r];
                int16_t     *out    = malloc(frames * sizeof(*out));
                const size_t n      = fm_synth_music_render(blob + u32(e), u32(e + 4), RATES[r], out, frames);
                snprintf(name, sizeof name, "%s music %d %u", blobs[b].name, i, (unsigned)RATES[r]);
                said(crc32(0, out, n * sizeof(*out)), n * sizeof(*out), name);
                free(out);
            }
        }
        for (int r = 0; blobs[b].mixed && r < 3; ++r)
            for (int channels = 1; channels <= 2; ++channels) mix(&sounds, blobs[b].name, (int)RATES[r], channels);
        free(blob);
    }
    if (!golden) return 0;
    CHECK(!*golden); /* every line of golden.txt met */
    free(lines);
    CHECK_DONE();
}
