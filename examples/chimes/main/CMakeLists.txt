idf_component_register(SRCS "main.c")
# the folder sounds/ into the firmware, and chimes_sounds.h, the numbers of what is in it
fm_synth_sounds(sounds PREFIX CHIMES)
