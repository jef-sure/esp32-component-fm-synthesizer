"""
fm_synth_use of project_include.cmake, run by cmake alone: FM_SYNTH_<NAME>=1 for each, said once, chip|nes|fm each
once; including the file says where the component is (FM_SYNTHESIZER_DIR).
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
            fh.write("function(idf_build_get_property var prop)\n    get_property(v GLOBAL PROPERTY IDF_BUILD_${prop})\n"
                     "    set(${var} \"${v}\" PARENT_SCOPE)\nendfunction()\n"
                     "function(idf_build_set_property prop value)\n    set_property(GLOBAL APPEND PROPERTY IDF_BUILD_${prop} \"${value}\")\n"
                     f"endfunction()\ninclude(\"{ROOT}/project_include.cmake\")\n" + "".join(f"{c}\n" for c in calls) +
                     "get_property(v GLOBAL PROPERTY IDF_BUILD_COMPILE_DEFINITIONS)\nmessage(\"DEFS=${v}\")\nmessage(\"DIR=$ENV{FM_SYNTHESIZER_DIR}\")\n")
        r = subprocess.run(["cmake", "-P", script], capture_output=True, text=True)
        said = dict(line.split("=", 1) for line in r.stderr.splitlines() if line.startswith(("DEFS=", "DIR=")))
        return r.returncode, said["DEFS"].split(";") if said.get("DEFS") else [], said.get("DIR"), r.stderr


if not shutil.which("cmake"):
    print("test_use.py: skipped (no cmake)")
    sys.exit(0)

rc, defs, where, said = configure("fm_synth_use(chip fm)")
check(rc == 0 and defs == ["FM_SYNTH_CHIP=1", "FM_SYNTH_FM=1"], f"fm_synth_use(chip fm): {rc} {defs} {said[-300:]}")
check(where == ROOT, f"FM_SYNTHESIZER_DIR: {where}")
rc, defs, where, said = configure("fm_synth_use(nes)")
check(rc == 0 and defs == ["FM_SYNTH_NES=1"], f"fm_synth_use(nes): {defs}")
for bad in ("", "opl", "chip chip", "FM"):
    rc, defs, where, said = configure(f"fm_synth_use({bad})")
    check(rc != 0 and not defs, f"fm_synth_use({bad}): {rc} {defs}")
rc, defs, where, said = configure("fm_synth_use(chip)", "fm_synth_use(fm)")
check(rc != 0 and "said already" in said, f"said twice: {said[-300:]}")

if failed:
    print("\n".join(failed))
    sys.exit(1)
print("test_use.py: ok")
