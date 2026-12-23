#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/*
 * The output of sounds: what a program plays through. A sound is a number (of a blob SOUNDS, fm_synth_mixer.h), played
 * or stopped by the output the program has; with none, nothing. Mostly the output is the mixer's
 * (fm_synth_mixer_output, or fm_synth_output_open of fm_synth_freertos.h), whose samples a board sends to its speaker;
 * a program with hardware of its own for sound (a buzzer) gives its own play and stop.
 *
 * A music plays one at a time, apart from the sounds. An output without it (NULL) plays no music, and none plays.
 */
typedef struct {
    void (*play)(void *ctx, int sound); /* from its start (playing already: again) */
    void (*stop)(void *ctx, int sound); /* -1: all of them */
    void *ctx;
    void (*music)(void *ctx, int music, uint32_t fade_ms); /* from its start (playing already: it goes on); a number of none (-1, 255): stop */
    int (*music_now)(void *ctx);                           /* the music playing, -1 none */
    void (*music_level)(void *ctx, int percent, uint32_t ms); /* the music's level by design, 0..100, over a time */
} fm_synth_output_t;

static inline void fm_synth_output_play(const fm_synth_output_t *out, int sound)
{
    if (out && out->play && sound >= 0) out->play(out->ctx, sound);
}

static inline void fm_synth_output_stop(const fm_synth_output_t *out, int sound)
{
    if (out && out->stop) out->stop(out->ctx, sound);
}

/* A music played, or stopped by a number of none (-1; 255, where the number is a byte); at once, or by a fade of fade_ms. */
static inline void fm_synth_output_music(const fm_synth_output_t *out, int music, uint32_t fade_ms)
{
    if (out && out->music) out->music(out->ctx, music, fade_ms);
}

/* The music's level by design, 0..100 percent of its volume, reached over ms. */
static inline void fm_synth_output_music_level(const fm_synth_output_t *out, int percent, uint32_t ms)
{
    if (out && out->music_level) out->music_level(out->ctx, percent, ms);
}

/* The music playing, -1 none (no output, or one without music). */
static inline int fm_synth_output_music_now(const fm_synth_output_t *out)
{
    return out && out->music_now ? out->music_now(out->ctx) : -1;
}

#ifdef __cplusplus
}
#endif
