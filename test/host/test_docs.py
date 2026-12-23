"""
The samples of README and docs/: the same in English and in Russian; each piece of C compiles with the component's
headers (stubs/ stands for ESP-IDF and jef-sure/boards); each song and set of instruments goes through the assembler, and
the channels of a song go round together; the script, the commands and the Makefile run in a project laid out as the
documents say; the links into the repository lead to a file and a heading that are there.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "tools"))
from fm_synth_music import MusicError, assemble, read_set  # noqa: E402

PAIRS = [("README.md", "README-ru.md"), ("docs/music-en.md", "docs/music-ru.md"), ("docs/api-en.md", "docs/api-ru.md")]
REPOSITORY = "https://github.com/jef-sure/esp32-component-fm-synthesizer/"
CC = os.environ.get("CC") or "cc"
failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print(f"FAILED: {what}", flush=True)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def put_wav(path, channels=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", (i * 977) % 20000 - 10000) for i in range(2000 * channels)))


def samples(text):
    """The samples of a document: (language, text), those inside a list without its indent."""
    found = re.findall(r"^( *)```(\S*)\n(.*?)^\1```$", text, re.M | re.S)
    return [(language, re.sub(rf"^{indent}", "", body, flags=re.M)) for indent, language, body in found]


def run(args, cwd, what):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    check(r.returncode == 0, f"{what}:\n{r.stdout[-1500:]}{r.stderr[-3000:]}")
    return r.returncode == 0


def rounds(song):
    """The ticks of the loop of each channel of a song that goes round."""
    version, = struct.unpack_from("<H", song, 4)
    head, kind = (10, 0) if version == 1 else (14, song[10])
    record = {0: 10, 1: 10, 2: 56 if version == 3 else 28}
    out = []
    for c in range(song[6]):
        at, loop = struct.unpack_from("<II", song, head + record[kind] * song[7] + 8 * c)
        ticks, start = 0, None
        while song[at] != 0xFF:
            start = ticks if at == loop else start
            command = song[at]
            at += 1
            if command <= 0x80:
                n = song[at]
                at += 1
                if n & 0x80:
                    n = (n & 0x7F) << 8 | song[at]
                    at += 1
                ticks += n
            elif command != 0x81:
                at += 2 if command == 0x84 else 1
        if start is not None:
            out.append(ticks - start)
    return out


def anchors(text):
    """The anchors GitHub gives the headings of a document."""
    text = re.sub(r"^ *```.*?^ *```$", "", text, flags=re.M | re.S)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.*)$", text, re.M)}


documents = {path: read(path) for pair in PAIRS for path in pair}

for english, russian in PAIRS:
    one, two = samples(documents[english]), samples(documents[russian])
    check(len(one) == len(two), f"{english} has {len(one)} samples, {russian} {len(two)}")
    for i, (a, b) in enumerate(zip(one, two)):
        check(a == b, f"sample {i + 1} differs in {english} and {russian}:\n{a[1]}---\n{b[1]}")

for path, text in documents.items():
    for target in re.findall(r"\]\(([^)]+)\)", text):
        page, _, anchor = target.partition("#")
        if page.startswith(REPOSITORY):
            name = re.sub(r"^(blob|tree)/main/", "", page[len(REPOSITORY):])
            check(os.path.exists(os.path.join(ROOT, name)), f"{path}: a link to {name}, which is not there")
        elif page:
            check(page.startswith("https://"), f"{path}: a link that is not a whole address: {target}")
            continue
        else:
            name = path
        if anchor and os.path.isfile(os.path.join(ROOT, name)):
            check(anchor in anchors(read(name)), f"{path}: no heading #{anchor} in {name}")

english = [(path, language, body) for path, _ in PAIRS for language, body in samples(documents[path])]
of = {language: [(path, body) for path, l, body in english if l == language] for _, language, _ in english}
commands = set(re.findall(r"^function\((\w+)", read("project_include.cmake"), re.M)) | {"idf_component_register"}
for path, body in of["cmake"]:
    for name in re.findall(r"^(\w+)\(", body, re.M):
        check(name in commands, f"{path}: {name}() is no function of the component")

for path, body in of["mml"]:
    try:
        if not re.search(r"^[A-H]+\s", body, re.M):
            read_set(body)
            continue
        loops = rounds(assemble(body))
        check(len(set(loops)) <= 1, f"{path}: the channels go round apart, in {loops} ticks:\n{body}")
    except MusicError as e:
        check(False, f"{path}: {e}\n{body}")

# a project as the documents have it: the song of README and what else they name
BEFORE = """
#include "clock_sounds.h"
#include "fm_synth.h"
#include "fm_synth_freertos.h"
extern fm_synth_mixer_t mixer;
extern fm_synth_sounds_t sounds;
void sample(fm_synth_output_t sound);
void sample(fm_synth_output_t sound)
{
"""
with tempfile.TemporaryDirectory() as tmp:
    clock, main = os.path.join(tmp, "clock"), os.path.join(tmp, "clock", "main")
    song = next(body for path, body in of["mml"] if path == "README.md")
    put(os.path.join(main, "sounds", "morning.mml"), song)
    put(os.path.join(main, "sounds", "night.mml"), "A c")
    put(os.path.join(main, "morning.mml"), song)
    for name, channels in (("sounds/tick", 1), ("tick", 1), ("hum", 1), ("rain", 2)):
        put_wav(os.path.join(main, f"{name}.wav"), channels)
    # what the build takes of the component, not its tests
    component = os.path.join(clock, "managed_components", "jef-sure__fm-synthesizer")
    os.makedirs(component)
    for part in ("host", "include", "src", "tools"):
        shutil.copytree(os.path.join(ROOT, part), os.path.join(component, part), ignore=shutil.ignore_patterns("build", "__pycache__"))

    header = os.path.join(tmp, "header")
    os.makedirs(header)
    run([sys.executable, "-I", "-B", os.path.join(ROOT, "tools", "fm_synth_sounds.py"), os.path.join(main, "sounds"),
         "-o", os.path.join(header, "clock_sounds.bin"), "-H", os.path.join(header, "clock_sounds.h"), "--prefix", "CLOCK"], tmp, "the header")
    for n, (path, body) in enumerate(of["c"]):
        if "#pragma once" in body:  # a header: the Makefile below builds with it
            continue
        whole = "#include" in body
        source = os.path.join(tmp, f"sample{n}.c")
        put(source, body if whole else BEFORE + body + "}\n")
        run([CC, "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter", "-fsyntax-only", f"-I{header}", f"-I{ROOT}/include",
             f"-I{HERE}/stubs", source], tmp, f"{path}: this C does not compile\n{body}")

    script, = [body for _, body in of["python"]]
    put(os.path.join(main, "sounds.py"), script)
    lacks = [tool for tool in ("bash", "make", "ld") if not shutil.which(tool)]
    if lacks:
        print(f"test_docs.py: the commands and the Makefile of the documents skipped (no {', '.join(lacks)})")
    else:
        for path, body in of["sh"]:
            if "idf.py" not in body:
                run(["bash", "-ec", body], clock, f"{path}: these commands fail\n{body}")
        for made in ("main/clock_sounds.bin", "main/clock_sounds.h", "clock_sounds.bin", "build/morning.wav", "morning.wav"):
            check(os.path.exists(os.path.join(clock, made)), f"the commands made no {made}")

    makefile, = [body for _, body in of["makefile"]]
    put(os.path.join(clock, "host", "Makefile"), makefile)
    put(os.path.join(clock, "host", "listen.c"), next(body for _, body in of["c"] if "int main" in body))
    put(os.path.join(clock, "host", "esp_log.h"), next(body for _, body in of["c"] if "define ESP_LOGW" in body))
    if not lacks and run(["make", "build/listen"], os.path.join(clock, "host"), "the Makefile"):
        heard = subprocess.run([os.path.join(clock, "host", "build", "listen")], capture_output=True).stdout
        check(len(heard) == 10 * 22050 * 2 and any(heard), f"listen gave {len(heard)} bytes")

print("test_docs.py:", "FAILED" if failed else "ok")
sys.exit(1 if failed else 0)
