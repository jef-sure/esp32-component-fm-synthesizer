/* With no synthesizer said (no fm_synth_use), the build carries FM alone: the synthesizer of a song that names none. */
#include <stdio.h>

#include "fm_synth.h"

_Static_assert(FM_SYNTH_FM == 1 && FM_SYNTH_CHIP == 0 && FM_SYNTH_NES == 0, "none said: FM alone");

int main(void)
{
    printf("test_synth_default.c: ok\n");
    return 0;
}
