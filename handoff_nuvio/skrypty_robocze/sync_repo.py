#!/usr/bin/env python3
"""Kopiuje zmiany v2 z /home/user/catchup-test do /home/user/nuvio-tv-fork (bieżąca gałąź).
Użycie: sync_repo.py base|klatki   (klatki = dodatkowo arkusze JPG holdoutu 3)
Nigdy: segments.json, *_frames/, *.ts, *.npy, playlisty, __pycache__, .pytest_cache.
"""
import glob, os, shutil, sys

SRC, DST = "/home/user/catchup-test", "/home/user/nuvio-tv-fork"
mode = sys.argv[1]
assert mode in ("base", "klatki")
files = []

files += ["ADSKIP_V2_2026-12-06.md", "README.md", "HANDOFF.md", "PROMPT.md", "adskip_detect.py",
          "docs/analiza_zewnetrzna_v2/rekomendacje_v2_2026-12-06.txt"]
P = "prototype/"
files += [P + f for f in ("adprobe_v2.py", "run_v2.py", "bumper_ocr.py", "bumper_memory.py", "eval_v2.py",
                          "compare_v2.py", "mechanisms_v2.py", "roznice_v1_v2.py", "exp_npes1.py", "holdout3_select.py",
                          "prefetch.py", "gemini_v2.py", "gemini_pack.py", "gemini_pack_full.py", "test_adskip.py",
                          "pamiec_kanalow.json", "ground_truth_holdout3.json", "ground_truth_holdout3.sha256",
                          "holdout3_selection.json", "holdout3_selection.sha256", "frozen_v2.sha256")]
for f in glob.glob(os.path.join(SRC, P, "frozen_v2", "**", "*"), recursive=True):
    if os.path.isfile(f) and "__pycache__" not in f:
        files.append(os.path.relpath(f, SRC))
for d in ("out_v2_h2", "out_v2_h2_nomem", "out_v21a_h2", "out_v21_h2", "out_v2_h3", "out_v21a_h3", "out_v21_h3"):
    files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, d, "*", "wyniki_v2.json"))]
    files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, d, "logs", "*.log"))]
files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, "out_holdout3", "*", "wyniki.json"))]
files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, "out_holdout3", "*", "maska_kanalu.png"))]
files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, "out_holdout3", "logs", "*.log"))]
files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, "results", "v2_2026-12-06", "*"))]
if mode == "klatki":
    for n in ("arkusz.jpg", "granica.jpg"):
        files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, "out_holdout3", "*", n))]
    files += [os.path.relpath(f, SRC) for f in glob.glob(os.path.join(SRC, P, "out_holdout3", "gt", "*.jpg"))]

# paczka wdrożeniowa Nuvio: wszystko z handoff_nuvio/ (próbki obrazowe PNG tylko w trybie klatki)
files += [P + "export_fixtures.py", P + "export_model_samples.py"]
for f in glob.glob(os.path.join(SRC, "handoff_nuvio", "**", "*"), recursive=True):
    if os.path.isfile(f) and "__pycache__" not in f and (mode == "klatki" or "/model_samples/" not in f):
        files.append(os.path.relpath(f, SRC))

# pliki Gemini: gemini/ = lekka paczka (10 plików), gemini_pelna/ = tylko tekst pełnej paczki (PDF-y 05–07 jak dotąd poza repo)
pairs = [(os.path.join(SRC, f), os.path.join(DST, f)) for f in files]
for f in glob.glob(os.path.join(SRC, "handoff", "gemini_2026-12-06", "*")):
    pairs.append((f, os.path.join(DST, "gemini", os.path.basename(f))))
for f in glob.glob(os.path.join(SRC, "handoff", "gemini_pelna_2026-12-06", "*.txt")):
    pairs.append((f, os.path.join(DST, "gemini_pelna", os.path.basename(f))))

bad = [s for s, _ in pairs if s.endswith(("segments.json", ".ts", ".npy", ".m3u8", ".m3u")) or "_frames" in s
       or "__pycache__" in s or ".pytest_cache" in s]
assert not bad, bad
n = 0
for s, d in pairs:
    assert os.path.isfile(s), s
    os.makedirs(os.path.dirname(d), exist_ok=True)
    shutil.copy2(s, d)
    n += 1
print("skopiowano", n, "plików")
