#!/usr/bin/env python3
"""Zbiorcza tabela v1 → v2 (zamrożone) → v2.1 z plików ocen eval_v2.py (--json).

Każdy plik oceny zawiera v1 (zamrożony kod holdoutu 2) i jedną wersję v2; tu łączymy je w jedną tabelę na zbiór.
Szkodliwe z 95 % CI Wilsona (cel z rekomendacji #7: < 2 %), tryb „auto tylko HIGH” i podział KRRiT / zagraniczne.

Użycie: compare_v2.py --set "holdout 3 (ślepy)" v2=ocena_h3.json "v2.1 A=…json" v2.1=…json [--set …] --md wynik.md
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eval_holdout2 import wilson  # noqa: E402


def pct(k, n):
    return "%d/%d (%.1f %%)" % (k, n, 100.0 * k / n) if n else "–"


def ci(k, n):
    _, lo, hi = wilson(k, n)
    return "%.1f–%.1f %%" % (100 * lo, 100 * hi)


def lic_split(progs, v):
    out = {}
    for p in progs:
        r = p[v]
        x = out.setdefault(p["lic"], [0, 0, 0])
        x[0] += 1
        x[1] += bool(r["strict"])
        x[2] += bool(r["harm"])
    return out


def auto_high(progs, v):
    """Tryb „auto tylko HIGH” (LOW = bez przewijania), pola auto_ok / auto_harm z eval_v2.py."""
    return sum(bool(p[v]["auto_ok"]) for p in progs), sum(bool(p[v]["auto_harm"]) for p in progs)


def rows_for(name, files):
    """files: [(etykieta, plik)] → wiersze tabeli (v1 z pierwszego pliku)."""
    out = []
    d0 = json.load(open(files[0][1]))
    vers = [("v1", d0, "v1")] + [(lab, json.load(open(f)), "v2") for lab, f in files]
    for par in (6, 4, 8):
        for lab, d, pre in vers:
            v = "%s_%d" % (pre, par)
            s = d["summary"][v]
            n = s["n"]
            ah = auto_high(d["programs"], v) if pre == "v2" and par == 6 else None
            out.append([name, lab, par, pct(s["strict"], n), ci(s["strict"], n), pct(s["harm"], n), ci(s["harm"], n),
                        "%.2f s" % s["mean_t"], "%d/%d" % (s["le5"], n), "%.2f" % s["full_mean"],
                        ("%s / %s" % (pct(ah[0], n), pct(ah[1], n))) if ah else ""])
    lic = []
    for lab, d, pre in vers:
        sp = lic_split(d["programs"], pre + "_6")
        lic.append([name, lab] + ["%d/%d ok, %d szk." % (sp[k][1], sp[k][0], sp[k][2]) if k in sp else "–"
                                  for k in ("KRRiT", "zagraniczna")])
    return out, lic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", nargs="+", action="append", required=True,
                    help="nazwa zbioru, potem etykieta=plik.json … (v1 z pierwszego pliku)")
    ap.add_argument("--md", required=True)
    a = ap.parse_args()
    L = ["| Zbiór | Wersja | naraz | ścisła | 95 % CI | szkodliwe | 95 % CI szk. | czas śr. | ≤ 5 s | pełne fragm. | auto tylko HIGH: ok / szk. |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    LL = ["| Zbiór | Wersja | KRRiT (par 6) | zagraniczne (par 6) |", "|---|---|---|---|"]
    for st in a.set:
        name, files = st[0], [tuple(x.split("=", 1)) for x in st[1:]]
        rows, lic = rows_for(name, files)
        L += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
        LL += ["| " + " | ".join(r) + " |" for r in lic]
    txt = "\n".join(["## v1 → v2 → v2.1", "", *L, "", "### Licencja", "", *LL, ""])
    open(a.md, "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
