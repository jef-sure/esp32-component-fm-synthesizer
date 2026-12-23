#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "fm_synth_output.h"

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Sounds and a mixer of them.
 *
 * The sounds are in one blob, SOUNDS: their samples at their own rate, mono or stereo, as IMA ADPCM of 4 bits or as 8
 * bits unsigned, some going round until stopped; read where they lie (flash), not copied. A stereo sound is left and
 * right, or (smaller) the middle at its rate and the side at a 2^n-th of it: left = middle + side, right = middle -
 * side. A sound with no samples plays nothing.
 *
 * The mixer plays them on voices, as many as the program says: each voice a place in a sound, its step (the sound's
 * rate to the output's), its volume and pan. It sums them into a stream of signed 16-bit samples, mono or stereo
 * (interleaved, left first) as the platform asks, at the platform's rate: a mono sound on stereo stands by its pan, a
 * stereo one on mono is made one. Play takes a free voice; the same sound playing starts anew; no voice free: the
 * oldest one gives way. The program may know sounds only by number, through fm_synth_output_t (fm_synth_mixer_output).
 *
 * The program plays and stops; the platform fills its output, often from a task of its own. Such a platform gives the
 * mixer its lock (lock, before its task starts), and every call of the mixer takes it: the program calls the mixer as
 * it likes, its output too, with no lock of its own (a second take of a lock that is not recursive would never return).
 * RAM: 28 bytes on a 32-bit chip, and the voices, 60 bytes each.
 *
 * Music by notes lies in the same blob, after the sounds (SOUNDS version 2; a blob without music keeps version 1):
 * each music a song of channels, instruments and their notes. The mixer plays one at a time beside the voices, never
 * on one: it synthesizes its channels on the song's synthesizer (FM's two operators; the chip's square, triangle and
 * noise; the NES's: fm_synth.h) in whole numbers, at the output's rate, and adds them to the stream;
 * no sound takes its place and stopping the sounds (fm_synth_mixer_stop, -1 too) leaves it. A music goes round from
 * its loop point, or ends. One music gives way to another at once or by a fade (the one out, then the other in, each
 * as long as said).
 *
 * Two buses, each with a volume of its own (a user's settings): the effects (the voices) and the music, both under the
 * volume of all. The music also has a level the program wants of it by design (a quiet scene, the music lower under
 * speech), under its bus, going to another over a time.
 *
 * RAM: when the sounds have music, 68 bytes and 36 a channel of the most a music of them has (4 channels: 212), made
 * by fm_synth_mixer_init; none without. With FM in the build, 84 bytes and 76 a channel (4: 388). The time: some 40
 * instructions a channel a sample on the chip and the NES, some 130 on FM (270 with vibrato and tremolo).
 */

typedef struct {
    const uint8_t *blob;
    size_t         size;
    uint16_t       count;
    uint16_t       musics; /* the musics after the sounds */
} fm_synth_sounds_t;

/* The sounds of a blob SOUNDS; false when it is no such blob or does not hold together. */
bool fm_synth_sounds_open(fm_synth_sounds_t *sounds, const void *blob, size_t size);

/* How many samples (a channel) a sound has, and its rate; 0 when it has none or there is no such sound. */
uint32_t fm_synth_sounds_length(const fm_synth_sounds_t *sounds, int sound, uint16_t *rate);

/*
 * The names of the sounds and the musics, the names of their files, as fm_synth_sounds() and fm_synth_sounds.py write
 * them into a blob: for a program that knows them only by name, a script for one. A blob made before 0.1.1 has none.
 * The number of the sound (music false) or of the music (true) of the name, -1 when there is none of it or the blob has
 * no names; the name of a number, NULL then, in the blob, ended by its 0.
 */
int         fm_synth_sounds_find(const fm_synth_sounds_t *sounds, const char *name, bool music);
const char *fm_synth_sounds_name(const fm_synth_sounds_t *sounds, int number, bool music);

typedef struct {
    const uint8_t *data;      /* the sound's data; NULL: the voice is free */
    const uint8_t *stream[2]; /* the samples of each stream (a channel, or the middle and the side) */
    uint32_t       frames;    /* samples of the sound */
    uint32_t       frame;     /* the one sounding now */
    uint32_t       taken[2];  /* samples of each stream taken so far */
    uint32_t       frac;      /* how far past the frame, of 65536 */
    uint32_t       step;      /* the sound's rate to the output's, 16.16 */
    uint32_t       age;       /* when it began: the oldest gives way */
    int16_t        now[2];    /* the sample of each stream now */
    int16_t        pred[2];   /* ADPCM: the predictor and step index of each stream */
    uint8_t        index[2];
    int16_t        sound;
    uint8_t        codec;     /* 1 8 bits unsigned, 2 IMA ADPCM */
    uint8_t        channels;  /* 1 or 2 */
    bool           mid_side;  /* stereo as the middle and the side */
    uint8_t        shift;     /* the side: a sample every 2^shift frames */
    bool           loop;
    uint8_t        volume;    /* 0..255 (255: as recorded) */
    int8_t         pan;       /* -127 left .. 0 the middle .. 127 right (on a stereo output) */
} fm_synth_voice_t;

typedef struct fm_synth_mixer {
    const fm_synth_sounds_t *sounds;
    fm_synth_voice_t        *voices;
    uint8_t                  voice_count;
    uint8_t                  channels; /* of the output: 1 or 2 */
    uint8_t                  volume;   /* of all: 0..255 */
    uint8_t                  effects;  /* the bus of the effects (the voices): 0..255 */
    uint32_t                 rate;     /* of the output, samples a second */
    uint32_t                 ages;
    void (*lock)(bool take); /* NULL, or the platform's lock: taken (true) and given back (false) by every call */
    struct fm_synth_music *music; /* the music's state: NULL when the sounds have none */
} fm_synth_mixer_t;

/* A mixer of so many voices (1..255) for an output of rate and channels (1 or 2), no lock; false when there is no room. */
bool fm_synth_mixer_init(fm_synth_mixer_t *mixer, const fm_synth_sounds_t *sounds, int voices, uint32_t rate, int channels);
/* Its voices given back; its lock and channels kept: a task still filling gets silence. */
void fm_synth_mixer_free(fm_synth_mixer_t *mixer);

/* A sound from its start at a volume (0..255) and pan (-127..127); its voice, -1 when it has no samples. */
int fm_synth_mixer_play(fm_synth_mixer_t *mixer, int sound, uint8_t volume, int8_t pan);

/* A sound stopped (every voice of it); -1: all of them. */
void fm_synth_mixer_stop(fm_synth_mixer_t *mixer, int sound);

/* The volume of all (0: silent, 255: as the sounds are): the user's setting of sound. */
void fm_synth_mixer_volume(fm_synth_mixer_t *mixer, uint8_t volume);

/* The volume of the bus of the effects, the sounds on the voices (0: silent, 255: as they are; 255 at first), under the volume of all. */
void fm_synth_mixer_effects_volume(fm_synth_mixer_t *mixer, uint8_t volume);

/* Whether any voice sounds. */
bool fm_synth_mixer_busy(const fm_synth_mixer_t *mixer);

/*
 * A music of the blob (by its number) from its start in place of the one playing: at once (fade_ms 0), or the one
 * playing fades out over fade_ms and then this one comes in over as long (from silence: it comes in). The same one
 * playing goes on (stopped first, it starts anew); asked back while it fades out, it comes in again. A number of none
 * (-1; 255, where the number is a byte): silence, at once or after the fade out. Whether a music plays once the fade is
 * over. Up to 65535 ms.
 */
bool fm_synth_mixer_music(fm_synth_mixer_t *mixer, int music, uint32_t fade_ms);

/* The music sounding, -1 none: it ended (no loop point, its last note's release over) or was stopped; while one fades out for another, the one fading. */
int fm_synth_mixer_music_now(const fm_synth_mixer_t *mixer);

/* The volume of the bus of the music (0: silent, 255: as written; 255 at first), apart from the effects'; under the volume of all. */
void fm_synth_mixer_music_volume(fm_synth_mixer_t *mixer, uint8_t volume);

/*
 * The level of the music by design, 0..100 percent of its bus's volume (100 at first), reached over ms (0: at once;
 * up to 65535): lower for a quiet scene or under speech, back to 100 the same way; the bus's volume (the user's
 * setting) stays as it is. It holds for the musics after too.
 */
void fm_synth_mixer_music_level(fm_synth_mixer_t *mixer, int percent, uint32_t ms);

/* The next frames of the stream: frames × channels samples into out (silence when nothing sounds). */
void fm_synth_mixer_fill(fm_synth_mixer_t *mixer, int16_t *out, int frames);

/* The mixer as the program's output of sounds: play at full volume in the middle, stop; the music, which plays now. */
fm_synth_output_t fm_synth_mixer_output(fm_synth_mixer_t *mixer);

#ifdef __cplusplus
}
#endif
