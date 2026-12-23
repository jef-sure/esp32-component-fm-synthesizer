# Host tests of the component, plain C, Python and CMake: no ESP-IDF, stubs/ stands for the little of it the C calls.
#   make -C test/host
#   make -C test/host idf       a program of ESP-IDF built with it, for the computer; in a shell of ESP-IDF

ROOT    := ../..
CC      ?= gcc
CFLAGS  ?= -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -fno-omit-frame-pointer
CFLAGS  += -std=gnu11 -Wall -Wextra -Wno-unused-parameter
PYTHON  ?= python3
BUILD   := build

FM_SYNTH := $(ROOT)
include $(FM_SYNTH)/host/fm_synth_host.mk

CPPFLAGS += -Istubs $(FM_SYNTH_HOST_CPPFLAGS)
# the synthesizers, as a program's build says them (fm_synth_use): all three; test_music_chip and test_synth_chip are
# built with the chip alone, test_synth_default with none said (FM alone)
SYNTHS := -DFM_SYNTH_CHIP=1 -DFM_SYNTH_NES=1 -DFM_SYNTH_FM=1
CHIP   := -DFM_SYNTH_CHIP=1
HEADERS := $(wildcard $(ROOT)/include/*.h) $(wildcard $(ROOT)/src/*.h) check.h read_file.h stubs/esp_log.h $(wildcard stubs/freertos/*.h)

TESTS := test_output test_freertos test_freertos_mute test_synth_default test_mixer test_music test_music_chip test_synth test_synth_chip
RULES := test_music.py test_synths.py test_sounds.py test_use.py test_docs.py

all: $(addprefix run-, $(TESTS)) run-golden $(addprefix run-, $(RULES))

# a test of C is told where the data of make_sounds.py is
run-%: $(BUILD)/%
	./$< $(BUILD)

run-golden: $(BUILD)/test_golden
	./$< $(BUILD) golden.txt

$(addprefix run-, $(RULES)): run-%.py:
	CC="$(CC)" CXX="$(CXX)" $(PYTHON) -I $*.py

idf:
	$(PYTHON) -I test_build.py

$(BUILD):
	mkdir -p $@

$(BUILD)/test_output: test_output.c $(HEADERS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) test_output.c -o $@

FREERTOS_TEST_SRCS := test_freertos.c $(ROOT)/src/fm_synth_freertos.c $(FM_SYNTH_HOST_SRCS)

$(BUILD)/test_freertos: $(FREERTOS_TEST_SRCS) $(HEADERS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(SYNTHS) $(CFLAGS) $(FREERTOS_TEST_SRCS) -o $@ -pthread

$(BUILD)/test_freertos_mute: $(FREERTOS_TEST_SRCS) $(HEADERS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(SYNTHS) -DBOARD_MUTE $(CFLAGS) $(FREERTOS_TEST_SRCS) -o $@ -pthread

$(BUILD)/test_synth_default: test_synth_default.c $(HEADERS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) test_synth_default.c -o $@

# sounds and music for the tests of C: one run makes them all, test_sounds.h stands for them (touched: the tools leave
# a file that has not changed as it was)
DATA := $(BUILD)/test_sounds.h
$(DATA): make_sounds.py $(wildcard $(ROOT)/tools/*.py) $(wildcard $(ROOT)/tools/music_sets/*.mml) | $(BUILD)
	$(PYTHON) -I make_sounds.py $(BUILD)
	touch $@

DATA_DEPS := $(FM_SYNTH_HOST_SRCS) $(DATA) $(HEADERS)

$(BUILD)/test_mixer: test_mixer.c $(DATA_DEPS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(SYNTHS) -I$(BUILD) $(CFLAGS) $< $(FM_SYNTH_HOST_SRCS) -o $@ -pthread

$(BUILD)/test_music $(BUILD)/test_synth $(BUILD)/test_golden: $(BUILD)/%: %.c $(DATA_DEPS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(SYNTHS) -I$(BUILD) $(CFLAGS) $< $(FM_SYNTH_HOST_SRCS) -lm -o $@

$(BUILD)/test_music_chip $(BUILD)/test_synth_chip: $(BUILD)/%_chip: %.c $(DATA_DEPS) | $(BUILD)
	$(CC) $(CPPFLAGS) $(CHIP) -I$(BUILD) $(CFLAGS) $< $(FM_SYNTH_HOST_SRCS) -lm -o $@

clean:
	rm -rf $(BUILD)

.PHONY: all clean idf run-golden $(addprefix run-, $(RULES))
