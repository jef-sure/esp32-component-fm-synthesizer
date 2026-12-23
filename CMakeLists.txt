idf_component_register(
	SRCS "src/fm_synth_mixer.c" "src/fm_synth_music.c" "src/fm_synth_freertos.c"
	INCLUDE_DIRS "include"
	# log: a song of a synthesizer the build left out says so; freertos: the lock of the sound
	PRIV_REQUIRES log freertos
)
