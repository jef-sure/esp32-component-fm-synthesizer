# The component's part of a project's configuration: ESP-IDF includes this before the CMakeLists of any component.

# Where the component is, for the Python tools a build runs: the copy whose C the firmware is made of.
set(ENV{FM_SYNTHESIZER_DIR} "${CMAKE_CURRENT_LIST_DIR}")

# fm_synth_use(<name>...): the synthesizers of music by notes the build carries: chip, nes, fm (one or more; those
# left out are not in the firmware). A song of one left out plays nothing, and the mixer says so once in the log. Not
# said: FM alone, the synthesizer a song has when it names none (fm_synth.h). The whole build gets FM_SYNTH_<NAME>=1
# for each; a channel's state is as large as the largest of them needs (with fm: 64 bytes, 36 without). From the
# program's main/CMakeLists.txt, after its idf_component_register:
#     fm_synth_use(chip fm)
function(fm_synth_use)
    if(NOT ARGN)
        message(FATAL_ERROR "fm_synth_use(): one synthesizer at least: chip, nes, fm")
    endif()
    idf_build_get_property(defined COMPILE_DEFINITIONS)
    if(defined MATCHES "FM_SYNTH_(CHIP|NES|FM)=")
        message(FATAL_ERROR "fm_synth_use(${ARGN}): said already; one set for the whole build")
    endif()
    set(seen "")
    foreach(name IN LISTS ARGN)
        if(NOT name MATCHES "^(chip|nes|fm)$" OR name IN_LIST seen)
            message(FATAL_ERROR "fm_synth_use(${ARGN}): chip, nes or fm, each once, not ${name}")
        endif()
        list(APPEND seen ${name})
        string(TOUPPER "${name}" upper)
        idf_build_set_property(COMPILE_DEFINITIONS "FM_SYNTH_${upper}=1" APPEND)
    endforeach()
endfunction()
