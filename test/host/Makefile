# Host tests of the component, plain C and CMake: no ESP-IDF, stubs/ stands for the little of it the C calls.
#   make -C test/host

ROOT    := ../..
CC      ?= gcc
CFLAGS  ?= -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -fno-omit-frame-pointer
CFLAGS  += -std=gnu11 -Wall -Wextra -Wno-unused-parameter
PYTHON  ?= python3
BUILD   := build

FM_SYNTH := $(ROOT)
include $(FM_SYNTH)/host/fm_synth_host.mk

CPPFLAGS += -Istubs $(FM_SYNTH_HOST_CPPFLAGS)
# the synthesizers, as a program's build says them (fm_synth_use): all three; test_synth_default has none said
SYNTHS := -DFM_SYNTH_CHIP=1 -DFM_SYNTH_NES=1 -DFM_SYNTH_FM=1
HEADERS := $(wildcard $(ROOT)/include/*.h) $(wildcard $(ROOT)/src/*.h) check.h stubs/esp_log.h $(wildcard stubs/freertos/*.h)

TESTS := test_output test_freertos test_freertos_mute test_synth_default

all: $(addprefix run-, $(TESTS)) run-use

run-%: $(BUILD)/%
	./$<

run-use:
	$(PYTHON) -I test_use.py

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

clean:
	rm -rf $(BUILD)

.PHONY: all clean run-use
