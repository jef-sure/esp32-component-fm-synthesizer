"""
project_include.cmake, run by cmake alone: fm_synth_use, FM_SYNTH_<NAME>=1 for each, said once, chip|nes|fm each once;
including the file says where the component is (FM_SYNTHESIZER_DIR); the calls of fm_synth_sounds that are refused, each
with the call in the message (test_build.py builds the good ones).
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
failed = []


def check(ok, what):
    if not ok:
        failed.append(what)


def configure(*calls):
    with tempfile.TemporaryDirectory() as tmp:
        script = os.path.join(tmp, "t.cmake")
        with open(script, "w") as fh:
            # the least CMake of ESP-IDF 5.3, whose rules the file is read by there
            fh.write("cmake_minimum_required(VERSION 3.16)\n"
                     "function(idf_build_get_property var prop)\n    get_property(v GLOBAL PROPERTY IDF_BUILD_${prop})\n"
                     "    set(${var} \"${v}\" PARENT_SCOPE)\nendfunction()\n"
                     "function(idf_build_set_property prop value)\n    set_property(GLOBAL APPEND PROPERTY IDF_BUILD_${prop} \"${value}\")\n"
                     f"endfunction()\ninclude(\"{ROOT}/project_include.cmake\")\n" + "".join(f"{c}\n" for c in calls) +
                     "get_property(v GLOBAL PROPERTY IDF_BUILD_COMPILE_DEFINITIONS)\nmessage(\"DEFS=${v}\")\nmessage(\"DIR=$ENV{FM_SYNTHESIZER_DIR}\")\n")
        r = subprocess.run(["cmake", "-P", script], capture_output=True, text=True)
        said = dict(line.split("=", 1) for line in r.stderr.splitlines() if line.startswith(("DEFS=", "DIR=")))
        # cmake folds a long message into lines: its words with one space between them
        return r.returncode, said["DEFS"].split(";") if said.get("DEFS") else [], said.get("DIR"), " ".join(r.stderr.split())


if not shutil.which("cmake"):
    print("test_use.py: skipped (no cmake)")
    sys.exit(0)

rc, defs, where, said = configure("fm_synth_use(chip fm)")
check(rc == 0 and defs == ["FM_SYNTH_CHIP=1", "FM_SYNTH_FM=1"], f"fm_synth_use(chip fm): {rc} {defs} {said[-300:]}")
check(where == ROOT, f"FM_SYNTHESIZER_DIR: {where}")
rc, defs, where, said = configure("fm_synth_use(nes)")
check(rc == 0 and defs == ["FM_SYNTH_NES=1"], f"fm_synth_use(nes): {defs}")
for bad, why in (("", "fm_synth_use(): one synthesizer at least: chip, nes, fm"),
                 ("opl", "fm_synth_use(opl): chip, nes or fm, each once, not opl"),
                 ("chip chip", "fm_synth_use(chip;chip): chip, nes or fm, each once, not chip"),
                 ("chip opl", "fm_synth_use(chip;opl): chip, nes or fm, each once, not opl"),
                 ("FM", "fm_synth_use(FM): chip, nes or fm, each once, not FM")):
    rc, defs, where, said = configure(f"fm_synth_use({bad})")
    check(rc != 0 and not defs and why in said, f"fm_synth_use({bad}) refused saying {why!r}: {rc} {said[-300:]}")
rc, defs, where, said = configure("fm_synth_use(chip)", "fm_synth_use(fm)")
check(rc != 0 and "fm_synth_use(fm): said already; one set for the whole build" in said, f"said twice: {said[-300:]}")
# the file included again (two parts of a build may): the function as it was, what was said kept, saying it again refused
again = f'include("{ROOT}/project_include.cmake")'
rc, defs, where, said = configure(again, "fm_synth_use(nes)", again)
check(rc == 0 and defs == ["FM_SYNTH_NES=1"] and where == ROOT, f"included twice: {rc} {defs} {where} {said[-300:]}")
rc, defs, where, said = configure("fm_synth_use(nes)", again, "fm_synth_use(fm)")
check(rc != 0 and "fm_synth_use(fm): said already" in said, f"included twice, said twice: {said[-300:]}")

here = os.path.dirname(os.path.abspath(__file__))
for call, why in ((f'"{here}"', "PREFIX"), (f'"{here}" PREFIX', "PREFIX"), (f'"{here}" PREFIX clock', "capitals"), (f'"{here}" PREFIX 1UP', "capitals"),
                  ("nowhere PREFIX CLOCK", "no folder"), ("nowhere PREFIX NO", "no folder"), ("Makefile PREFIX CLOCK", "Makefile"), (f'"{here}" PREFIX CLOCK SYNTH opl', "chip, nes or fm"),
                  (f'"{here}" PREFIX CLOCK SYNTH', "chip, nes or fm"), (f'"{here}" PREFIX CLOCK fm', "fm")):
    rc, defs, where, said = configure("set(COMPONENT_LIB main)", f"fm_synth_sounds({call})")
    told = f"fm_synth_sounds({call}): ".replace('"', "")
    check(rc != 0 and told in said and why in said.split(told, 1)[-1], f"fm_synth_sounds({call}) refused, its call and {why!r} in the message: {rc} {said[-400:]}")

if failed:
    print("\n".join(failed))
    sys.exit(1)
print("test_use.py: ok")
