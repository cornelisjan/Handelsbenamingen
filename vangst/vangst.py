#!/usr/bin/env python3
"""Vangstgebieden en vistuigcategorieen voor etiketten (Kees).

  python3 -I vangst.py vistuig PS --taal nl,de,it      # code of (deel van) naam, in gekozen talen
  python3 -I vangst.py vistuig "purse seine" --taal all
  python3 -I vangst.py gebied 67                         # FAO-hoofdgebied (Engelse FAO-naam)
  python3 -I vangst.py gebied "VII d"                    # deelgebied/sector van FAO 27 of 37

Vistuig: officiele teksten van bijlage III van Verordening (EU) 1379/2013 in alle 24 EU-talen (EUR-Lex,
geconsolideerde versie 27-11-2024). Op het etiket is de CATEGORIE verplicht; het type mag erbij.
Bekende fouten in de officiele tekst: NL noemt de categorie dreggen (DRB/DRH/HMD) "Sleeplijnen"; gebruik
"Dreggen". PT geeft code RJA i.p.v. SPR.
Gebieden: Engelse namen uit de lijst van de Europese Commissie (FAO 27/37) en de FAO-hoofdgebieden.
"""
import argparse, csv, os, sys

HIER = os.path.dirname(os.path.abspath(__file__))
CORRECTIES = {("nl", "Sleeplijnen", "DRB"): "Dreggen", ("nl", "Sleeplijnen", "DRH"): "Dreggen",
              ("nl", "Sleeplijnen", "HMD"): "Dreggen"}


def lees(n):
    with open(os.path.join(HIER, n), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def vistuig(q, talen):
    rows = lees("vistuig-categorieen.csv")
    for r in rows:
        r["categorie"] = CORRECTIES.get((r["taal"], r["categorie"], r["code"]), r["categorie"])
    ql = q.lower()
    codes = sorted({r["code"] for r in rows if r["code"].lower() == ql}) or \
        sorted({r["code"] for r in rows if ql in r["categorie"].lower() or ql in r["vistuig"].lower()})
    if not codes:
        print("Niet gevonden."); return 1
    for c in codes:
        print(f"== {c}")
        for r in rows:
            if r["code"] == c and (talen == ["all"] or r["taal"] in talen):
                print(f"  {r['taal']}: categorie \"{r['categorie']}\"  (type: {r['vistuig']})")
    return 0


def gebied(q):
    qn = q.replace(".", "").replace(" ", "").lower()
    hits = [r for r in lees("fao-hoofdgebieden.csv") if r["fao"] == q.strip().zfill(2)]
    for r in hits:
        print(f"FAO {r['fao']}: {r['naam_en']}")
        if r["fao"] in ("27", "37"):
            print("  Let op: bij FAO 27 en 37 is het deelgebied of de sector verplicht, plus een begrijpelijke naam.")
    sub = [r for r in lees("fao27-37-deelgebieden.csv")
           if r["code"].replace(".", "").replace(" ", "").lower() == qn or q.lower() in r["naam_en"].lower()]
    for r in sub:
        print(f"FAO {r['fao']} {r['niveau']} {r['code']}: {r['naam_en']}")
    if not hits and not sub:
        print("Niet gevonden."); return 1
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("soort", choices=["vistuig", "gebied"])
    p.add_argument("zoek")
    p.add_argument("--taal", default="nl,en,de,fr,it", help="komma-gescheiden taalcodes of 'all'")
    a = p.parse_args()
    talen = [t.strip().lower() for t in a.taal.split(",")]
    sys.exit(vistuig(a.zoek, talen) if a.soort == "vistuig" else gebied(a.zoek))


if __name__ == "__main__":
    main()
