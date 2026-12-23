# The component built on a PC with make: include this file from a Makefile.
#
#   FM_SYNTH := path/to/fm-synthesizer
#   include $(FM_SYNTH)/host/fm_synth_host.mk
#   CPPFLAGS += $(FM_SYNTH_HOST_CPPFLAGS) -DFM_SYNTH_FM=1 -DFM_SYNTH_CHIP=1
#   check: main.c $(FM_SYNTH_HOST_SRCS)
#
# The mixer and the music, not the start of a sound on FreeRTOS (src/fm_synth_freertos.c). The synthesizers are the
# FM_SYNTH_<NAME>=1 of the build (none said: FM alone). The music logs with ESP-IDF's esp_log.h, ESP_LOGW alone: the
# build has one on its include path (a stub of ESP-IDF's, or a header of its own).
#
# The paths are absolute, found from where this file lies.

FM_SYNTH_HOST_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
FM_SYNTH_ROOT     := $(patsubst %/,%,$(dir $(FM_SYNTH_HOST_DIR)))

FM_SYNTH_HOST_SRCS     := $(addprefix $(FM_SYNTH_ROOT)/src/, fm_synth_mixer.c fm_synth_music.c)
FM_SYNTH_HOST_CPPFLAGS := -I$(FM_SYNTH_ROOT)/include
