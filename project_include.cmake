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

# the same for fm_synth_sounds(), which is called from other files
set_property(GLOBAL PROPERTY FM_SYNTH_TOOLS "${CMAKE_CURRENT_LIST_DIR}/tools")

# A file written only when its text differs: what is built from it stays.
function(_fm_synth_write path text)
    set(was "")
    if(EXISTS "${path}")
        file(READ "${path}" was)
    endif()
    if(NOT "${was}" STREQUAL "${text}")
        file(WRITE "${path}" "${text}")
    endif()
endfunction()

# fm_synth_sounds(<folder> PREFIX <P> [SYNTH chip|nes|fm]): a folder of sounds in the program: its *.wav, its music by
# notes *.mml and its sets of instruments sets/*.mml, made by tools/fm_synth_sounds.py (which tells the rest) into one
# file in flash, at an address divisible by 4, and the header of their numbers. From the CMakeLists.txt of any component,
# after its idf_component_register; the path from that file, or a whole one:
#     fm_synth_sounds(sounds PREFIX CLOCK)
# and in its C, or in that of a component that requires it:
#     #include "clock_sounds.h"    /* CLOCK_SOUND_TICK, CLOCK_MUSIC_MORNING, clock_sounds, clock_sounds_size */
# SYNTH: the synthesizer of the songs that name none, fm unless said. Once for each folder, each with a prefix of its
# own.
# The build makes the file again when a file of the folder is changed, put in, taken out or given another name. It knows
# a change by the file's time, as with any source: one replaced by a file of the same name that is older than the last
# build (moved there, or copied with its time) is not seen. Touch it, and it is.
function(fm_synth_sounds folder)
    list(JOIN ARGV " " call)
    set(call "fm_synth_sounds(${call})")
    cmake_parse_arguments(PARSE_ARGV 1 arg "" "PREFIX;SYNTH" "")
    if(arg_UNPARSED_ARGUMENTS)
        message(FATAL_ERROR "${call}: a folder, PREFIX and SYNTH, not ${arg_UNPARSED_ARGUMENTS}")
    endif()
    if("${arg_PREFIX}" STREQUAL "")
        message(FATAL_ERROR "${call}: no PREFIX, what the names of the header begin with: PREFIX CLOCK for CLOCK_SOUND_TICK")
    endif()
    if(NOT arg_PREFIX MATCHES "^[A-Z][A-Z0-9_]*$")
        message(FATAL_ERROR "${call}: PREFIX of capitals, digits and _, from a capital, not ${arg_PREFIX}")
    endif()
    if(NOT DEFINED arg_SYNTH AND NOT "SYNTH" IN_LIST arg_KEYWORDS_MISSING_VALUES)
        set(arg_SYNTH fm)
    endif()
    if(NOT arg_SYNTH MATCHES "^(chip|nes|fm)$")
        message(FATAL_ERROR "${call}: SYNTH chip, nes or fm")
    endif()
    get_filename_component(path "${folder}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_LIST_DIR}")
    if(NOT IS_DIRECTORY "${path}")
        message(FATAL_ERROR "${call}: no folder ${path}")
    endif()
    # a list of CMake is cut at each ; and is not cut within brackets, a [ or ] without its pair holding the rest together
    string(REGEX REPLACE "\\[[^][]*\\]" "" rest "${path}")
    if(rest MATCHES "[];[]")
        message(FATAL_ERROR "${call}: CMake cannot work with ; or a bracket without its pair in the path ${path}")
    endif()
    if(NOT COMPONENT_LIB)
        message(FATAL_ERROR "${call}: call it from the CMakeLists.txt of a component, after its idf_component_register()")
    endif()
    get_target_property(type ${COMPONENT_LIB} TYPE)
    if(type STREQUAL "INTERFACE_LIBRARY")
        message(FATAL_ERROR "${call}: a component with no SRCS has no place for the sounds; call it from one that has")
    endif()
    string(TOLOWER "${arg_PREFIX}_sounds" name)
    get_property(told GLOBAL PROPERTY FM_SYNTH_SOUNDS_${name})
    if(told)
        message(FATAL_ERROR "${call}: PREFIX ${arg_PREFIX} is taken by ${told}; give each folder its own")
    endif()
    set_property(GLOBAL PROPERTY FM_SYNTH_SOUNDS_${name} "${path}")

    # The files, looked for again by every build. Hidden ones (.name) are left out, as the tool leaves them. The signs of
    # a pattern in the paths themselves stand for themselves in brackets.
    get_property(from GLOBAL PROPERTY FM_SYNTH_TOOLS)
    string(REGEX REPLACE "([[*?])" "[\\1]" in_path "${path}")
    string(REGEX REPLACE "([[*?])" "[\\1]" in_from "${from}")
    set(wav ".[wW][aA][vV]")
    set(mml ".[mM][mM][lL]")
    file(GLOB sounds LIST_DIRECTORIES false CONFIGURE_DEPENDS "${in_path}/[!.]*${wav}" "${in_path}/[!.]*${mml}" "${in_path}/sets/[!.]*${mml}")
    file(GLOB tools LIST_DIRECTORIES false CONFIGURE_DEPENDS "${in_from}/*.py" "${in_from}/music_sets/*.mml")
    foreach(odd "[];[]" "[!.]*[];[]")
        file(GLOB wrong LIST_DIRECTORIES false "${in_path}/${odd}*${wav}" "${in_path}/${odd}*${mml}" "${in_path}/sets/${odd}*${mml}")
        if(wrong)
            message(FATAL_ERROR "${call}: no ; [ or ] in the name of a file: ${wrong}")
        endif()
    endforeach()

    # The time of a file does not tell all: one taken out has none, one put in, or the tools of another version of the
    # component, may be older than what was made. So a list of them, written when it differs, is among the sources.
    set(made "${CMAKE_CURRENT_BINARY_DIR}/fm_synth")
    set(list "${arg_PREFIX} ${arg_SYNTH}\n")
    foreach(file IN LISTS sounds)
        string(APPEND list "${file}\n")
    endforeach()
    foreach(file IN LISTS tools)
        file(SHA256 "${file}" hash)
        string(APPEND list "${file} ${hash}\n")
    endforeach()
    _fm_synth_write("${made}/${name}.txt" "${list}")

    # The tool leaves a file that comes out the same as it was, with its time, so the build goes by the stamp: were the
    # file or the header its OUTPUT, one older than its sources would be made again by every build.
    idf_build_get_property(python PYTHON)
    set(blob "${made}/${name}.bin")
    set(stamp "${made}/${name}.stamp")
    add_custom_command(OUTPUT "${stamp}" BYPRODUCTS "${blob}" "${made}/${name}.h"
        COMMAND ${python} -I -B "${from}/fm_synth_sounds.py" "${path}" -o "${blob}" -H "${made}/${name}.h"
                --prefix ${arg_PREFIX} --synth ${arg_SYNTH}
        COMMAND ${CMAKE_COMMAND} -E touch "${stamp}"
        DEPENDS ${sounds} ${tools} "${made}/${name}.txt"
        COMMENT "Sounds and music of ${path}"
        VERBATIM)

    # by the names EMBED_FILES would give the file, but at an address divisible by 4, which EMBED_FILES does not promise
    set(text [=[
/* made by fm_synth_sounds() */
#if defined(__APPLE__)
    .const_data
#else
    .section .rodata.embedded,"a"
#endif
    .balign 4
    .global _binary_@name@_bin_start
_binary_@name@_bin_start:
    .incbin "@blob@"
    .global _binary_@name@_bin_end
_binary_@name@_bin_end:
#if defined(__linux__) && defined(__ELF__)
    .section .note.GNU-stack,"",%progbits
#endif
]=])
    string(REGEX REPLACE "([\\\"])" "\\\\\\1" quoted "${blob}") # a string of the assembler: \ and " after a \
    string(REPLACE "@name@" "${name}" text "${text}")
    string(REPLACE "@blob@" "${quoted}" text "${text}")
    _fm_synth_write("${made}/${name}.S" "${text}")
    set_source_files_properties("${made}/${name}.S" PROPERTIES OBJECT_DEPENDS "${stamp}")
    # the stamp among the sources: the header is made before any C is compiled
    target_sources(${COMPONENT_LIB} PRIVATE "${made}/${name}.S" "${stamp}")
    target_include_directories(${COMPONENT_LIB} PUBLIC "${made}")
endfunction()
