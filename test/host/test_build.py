"""
fm_synth_sounds of project_include.cmake in a program of ESP-IDF, built for the computer (the linux target) and run:
the component alone in the project, three folders of sounds in two of its components; what an unchanged build does not
do, what a file put in, taken out or changed does; an error in the notes stops the build and names its place.

It takes ESP-IDF in the environment (IDF_PATH, as its shell has it); without, it is skipped.
"""
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
IDF = os.environ.get("IDF_PATH")
failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print(f"FAILED: {what}", flush=True)


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


def put_wav(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", 9000 if i & 8 else -9000) for i in range(400)))


def read(path):
    with open(path) as fh:
        return fh.read()


def old(path):
    """A file as one copied with its time, older than anything built."""
    os.utime(path, (1_000_000_000, 1_000_000_000))


if not IDF or not os.path.exists(os.path.join(IDF, "tools", "idf.py")):
    print("test_build.py: skipped (no ESP-IDF in the environment: IDF_PATH)")
    sys.exit(0)

MAIN = """
#include <stdio.h>
#include <stdlib.h>
#include "alarm_sounds.h"
#include "beep_sounds.h" /* of the component beeps, which main requires */
#include "clock_sounds.h"
#include "fm_synth_mixer.h"

void beeps(void);

void app_main(void)
{
    fm_synth_sounds_t s;
    bool ok = fm_synth_sounds_open(&s, clock_sounds, clock_sounds_size) && (uintptr_t)clock_sounds % 4 == 0;
    printf("clock %d: %d sounds, %d musics\\n", ok, s.count, s.musics);
    ok = fm_synth_sounds_open(&s, alarm_sounds, alarm_sounds_size) && (uintptr_t)alarm_sounds % 4 == 0;
    printf("alarm %d: %d sounds, %d musics\\n", ok, s.count, s.musics);
    printf("beep is number %d of %d\\n", BEEP_SOUND_BEEP, BEEP_SOUND_COUNT);
    beeps();
    fflush(stdout);
    exit(0);
}
"""
BEEPS = """
#include <stdio.h>
#include "beep_sounds.h"
#include "fm_synth_mixer.h"

void beeps(void)
{
    fm_synth_sounds_t s;
    bool ok = fm_synth_sounds_open(&s, beep_sounds, beep_sounds_size) && (uintptr_t)beep_sounds % 4 == 0;
    printf("beep %d: %d sounds, %d musics\\n", ok, s.count, s.musics);
}
"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    # names that CMake and its patterns of files could take for something of theirs
    project, far = os.path.join(tmp, "pro@name@ject"), os.path.join(tmp, "far away [1*]", "beeps?")
    component = os.path.join(project, "components", "jef-sure__fm-synthesizer")
    # a copy, so that its own files can change here
    for part in ("CMakeLists.txt", "project_include.cmake", "idf_component.yml"):
        os.makedirs(component, exist_ok=True)
        shutil.copy(os.path.join(ROOT, part), component)
    for part in ("include", "src", "tools"):
        shutil.copytree(os.path.join(ROOT, part), os.path.join(component, part), ignore=shutil.ignore_patterns("__pycache__", "build"))
    put(f"{project}/CMakeLists.txt", """cmake_minimum_required(VERSION 3.16)
set(COMPONENTS main)
set(CMAKE_EXE_LINKER_FLAGS "-B/usr/bin/")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(sounds)
""")
    put(f"{project}/main/CMakeLists.txt", """idf_component_register(SRCS "main.c" REQUIRES jef-sure__fm-synthesizer beeps)
fm_synth_sounds("my sounds" PREFIX CLOCK)
fm_synth_sounds(../alarms PREFIX ALARM SYNTH nes)
""")
    put(f"{project}/main/main.c", MAIN)
    # a component read before main, its folder far from the project
    put(f"{project}/components/beeps/CMakeLists.txt", f"""idf_component_register(SRCS "beeps.c" REQUIRES jef-sure__fm-synthesizer)
fm_synth_sounds("{far}" PREFIX BEEP)
""")
    put(f"{project}/components/beeps/beeps.c", BEEPS)
    sounds = f"{project}/main/my sounds"
    put_wav(f"{sounds}/tick.wav")
    put_wav(f"{sounds}/BELL.WAV")
    put(f"{sounds}/theme.mml", "#set soft\nA @soft o4 c d e f\n")
    put(f"{sounds}/sets/soft.mml", "#synth fm\n@1 soft = fm car(attack 20)\n")
    put(f"{project}/alarms/wake.mml", "A o5 c r c r\n")
    put_wav(f"{far}/beep.wav")

    python = os.path.join(os.environ["IDF_PYTHON_ENV_PATH"], "bin", "python") if os.environ.get("IDF_PYTHON_ENV_PATH") else shutil.which("python3")

    def build(*args):
        r = subprocess.run([python, os.path.join(IDF, "tools", "idf.py"), *args], cwd=project, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        return r.returncode, r.stdout

    def made(name):
        found = glob.glob(f"{glob.escape(project)}/build/**/{name}", recursive=True)
        return found[0] if len(found) == 1 else f"{project}/build/{name} (found: {found})"

    def run():
        r = subprocess.run([f"{project}/build/sounds.elf"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        return r.stdout

    def built(what):
        """Builds, and is good: else everything after would tell of the same."""
        rc, said = build("build")
        if rc:
            print(f"{what}: the build failed\n{said[-4000:]}")
            sys.exit(1)
        return said

    rc, said = build("--preview", "set-target", "linux")
    if rc:
        print(f"set-target linux failed\n{said[-4000:]}")
        sys.exit(1)
    built("the first build")
    said = run()
    for line in ("clock 1: 2 sounds, 1 musics", "alarm 1: 0 sounds, 1 musics", "beep 1: 1 sounds, 0 musics", "beep is number 0 of 1"):
        check(line in said, f"the program says {line!r}: {said[-600:]}")
    header = made("clock_sounds.h")
    check(re.search(r"CLOCK_SOUND_BELL 0\n#define CLOCK_SOUND_TICK 1\n", read(header)), f"the numbers of the sounds: {read(header)}")
    lock = read(f"{project}/dependencies.lock") if os.path.exists(f"{project}/dependencies.lock") else ""
    check(lock and "jef-sure/dgx" not in lock and "jef-sure/boards" not in lock, f"nothing of DGX in the lock of the components: {lock}")
    check(not os.path.exists(f"{project}/managed_components"), "no component downloaded")

    # nothing changed: the sounds are not made again, nor is the program
    products = [made(n) for n in ("clock_sounds.h", "clock_sounds.bin", "clock_sounds.stamp", "alarm_sounds.stamp", "beep_sounds.stamp", "sounds.elf")]

    def times():
        return [os.stat(p).st_mtime_ns for p in products]

    before = times()
    built("the second build")
    check(times() == before, f"an unchanged build makes nothing: {products} {before} {times()}")

    # a file put in, with a time of long ago; taken out
    put_wav(f"{sounds}/new.wav")
    old(f"{sounds}/new.wav")
    built("new.wav put in")
    check("#define CLOCK_SOUND_NEW 1\n" in read(header), f"new.wav in the header: {read(header)}")
    check("clock 1: 3 sounds" in run(), "new.wav in the program")
    check(times()[3:5] == before[3:5], "the other folders are left as they were")
    os.remove(f"{sounds}/new.wav")
    built("new.wav taken out")
    check("_SOUND_NEW" not in read(header), f"new.wav not in the header: {read(header)}")
    check("clock 1: 2 sounds" in run(), "new.wav not in the program")

    # a hidden file is none of the folder's: a link of Emacs to nowhere, while a file is open there
    os.symlink("nobody@nowhere.1", f"{sounds}/.#theme.mml")
    before = times()
    built("a hidden link put in")
    check(times() == before, "a hidden file makes nothing again")
    os.remove(f"{sounds}/.#theme.mml")

    # a folder whose path has the signs of a pattern is looked through too
    put_wav(f"{far}/more.wav")
    built("more.wav put in the far folder")
    check("beep 1: 2 sounds" in run(), "more.wav of the far folder in the program")

    # names no list of CMake can keep
    for name in ("my;beep.wav", ";.mml", "a[b.WAV", "sets/x].mml"):
        put(f"{sounds}/{name}", "")
        rc, said = build("build")
        check(rc != 0 and "fm_synth_sounds(my sounds PREFIX CLOCK): " in " ".join(said.split()) and f"my sounds/{name}" in said,
              f"{name} is refused by its name: {rc} {said[-1500:]}")
        os.remove(f"{sounds}/{name}")
        built(f"{name} taken out")

    # a set of the folder, changed; a ready set of the component; a tool of another version of it, older than the build
    before = times()
    put(f"{sounds}/sets/soft.mml", "#synth fm\n@1 soft = fm car(attack 90)\n")
    built("a set of the folder changed")
    now = times()
    check(now[1] != before[1] and now[5] != before[5], "a set of the folder is in the file and the program")
    with open(f"{component}/tools/music_sets/chip.mml", "a") as fh:
        fh.write("; more\n")
    before = times()
    built("a ready set changed")
    now = times()
    check(all(a != b for a, b in zip(now[2:5], before[2:5])), "a ready set of the component changed: every file made again")
    check(now[:2] == before[:2], "and those that came out the same keep their time")
    with open(f"{component}/tools/fm_synth_music.py", "a") as fh:
        fh.write("# of another version\n")
    old(f"{component}/tools/fm_synth_music.py")
    before = times()
    rc, said = build("reconfigure")
    built("a tool replaced")
    check(all(a != b for a, b in zip(times()[2:5], before[2:5])), "a tool replaced by an older file: every file made again")

    # an error in the notes stops the build, at every try, and names its place
    put(f"{sounds}/bad.mml", "; a tune\nA o4 c d x\n")
    for _ in range(2):
        rc, said = build("build")
        check(rc != 0 and f"{sounds}/bad.mml: line 2, column 10" in said, f"bad.mml stops the build, its line and column told: {rc} {said[-1500:]}")
    put(f"{sounds}/bad.mml", "; a tune\nA o4 c d e\n")
    built("bad.mml mended")
    check("CLOCK_MUSIC_BAD 0" in read(header), f"bad.mml mended is in: {read(header)}")

    # one prefix for two folders: two files of one name in the program
    cmake = read(f"{project}/main/CMakeLists.txt")
    put(f"{project}/main/CMakeLists.txt", cmake.replace("PREFIX ALARM", "PREFIX BEEP"))
    rc, said = build("build")
    check(rc != 0 and "PREFIX BEEP is taken by" in " ".join(said.split()), f"a prefix twice is refused: {rc} {said[-800:]}")
    put(f"{project}/main/CMakeLists.txt", cmake)
    # called from the CMakeLists of the project, which is no component
    top = read(f"{project}/CMakeLists.txt")
    put(f"{project}/CMakeLists.txt", top + "fm_synth_sounds(alarms PREFIX TOP)\n")
    rc, said = build("build")
    check(rc != 0 and "fm_synth_sounds(alarms PREFIX TOP): call it from the CMakeLists.txt of a component" in " ".join(said.split()),
          f"a call outside a component is refused: {rc} {said[-800:]}")
    put(f"{project}/CMakeLists.txt", top)
    # a component of headers alone
    put(f"{project}/components/beeps/CMakeLists.txt", f'idf_component_register(INCLUDE_DIRS ".")\nfm_synth_sounds("{far}" PREFIX BEEP)\n')
    rc, said = build("build")
    check(rc != 0 and "a component with no SRCS" in " ".join(said.split()), f"a component with no SRCS is refused: {rc} {said[-800:]}")
    check(not glob.glob(f"{glob.escape(component)}/**/__pycache__", recursive=True), "no __pycache__ left in the component")

if failed:
    print(f"test_build.py: {len(failed)} failed")
    sys.exit(1)
print("test_build.py: ok")
