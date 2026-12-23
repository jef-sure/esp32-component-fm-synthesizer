#pragma once

/*
 * Music by notes inside the mixer: its state, made by fm_synth_mixer_init when the sounds have music, and the samples
 * the mixer adds of it to its stream. Inside the component only.
 */
#include <stdint.h>

#include "fm_synth_mixer.h"

/* The state of the music of a mixer, for as many channels as the most a music of its sounds has (NULL: they have none); false when there is no room. */
bool fm_synth_music_new(const fm_synth_sounds_t *sounds, uint32_t rate, struct fm_synth_music **music);

/* Samples of the music made at once: a caller's buffer of them is on its stack, as are the synthesizer's own. */
#define FM_SYNTH_MUSIC_AT_ONCE 32

/* The next n samples of the music (its volume in them), on from it by as many; 0 where none plays. How many until it ended (n: it goes on).
 * Under the mixer's lock. */
int fm_synth_music_run(struct fm_synth_music *music, int32_t *out, int n);

/* Whether a blob of sounds holds together as music: its musics' entries and their songs' heads (fm_synth_sounds_open). */
bool fm_synth_music_check(const uint8_t *blob, size_t size, size_t at, uint16_t musics);
