#!/usr/bin/env python3
"""Zoek erkende visbedrijven buiten de EU (EU-lijst TRACES NT, sectie Fishery products).

  python3 -I erkenning.py "CN 3700/02D83"       # op erkenningsnummer (landcode mag erbij)
  python3 -I erkenning.py 3700/02d83 --land CN
  python3 -I erkenning.py "Allied Kinpacific" --naam
  python3 -I erkenning.py ... --json

Activiteit: PP verwerkingsbedrijf, ZV vriesschip, FV fabrieksschip, CS koelhuis, RW verpakkingsbedrijf,
AH visafslag, WM groothandelsmarkt, PC aquacultuur/zuiveringscentrum.
Exitcode 0 = gevonden, 1 = niet gevonden.
"""
import argparse, csv, json, os, re, sys

HIER = os.path.dirname(os.path.abspath(__file__))
CODES = {"PP": "verwerkingsbedrijf", "ZV": "vriesschip", "FV": "fabrieksschip", "CS": "koelhuis",
         "RW": "verpakkingsbedrijf", "AH": "visafslag", "WM": "groothandelsmarkt", "PC": "zuiverings-/verzendcentrum"}


def norm(s):
    return re.sub(r"[^0-9A-Z]", "", s.upper())


def laad(pad):
    with open(pad, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("zoek")
    p.add_argument("--land", help="landcode, bijv. CN")
    p.add_argument("--naam", action="store_true", help="zoek op bedrijfsnaam")
    p.add_argument("--csv", default=os.path.join(HIER, "erkende-visbedrijven.csv"))
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    rows = laad(a.csv)
    land = (a.land or "").upper()
    q = a.zoek.strip()
    if not a.naam and not land:
        m = re.match(r"^([A-Za-z]{2})[\s\-]+(.+)$", q)
        if m and m.group(1).upper() in {r["land"] for r in rows}:
            land, q = m.group(1).upper(), m.group(2)
    if land:
        rows = [r for r in rows if r["land"] == land]
    if a.naam:
        woorden = q.lower().split()
        hits = [r for r in rows if all(w in r["naam"].lower() for w in woorden)]
    else:
        nq = norm(q)
        hits = [r for r in rows if norm(r["erkenningsnummer"]) == nq]
        if not hits and len(nq) >= 4:
            hits = [r for r in rows if nq in norm(r["erkenningsnummer"])]
    for r in hits:
        r["activiteit_uitleg"] = ", ".join(CODES.get(c, c) for c in r["activiteit"].split("/") if c)
    if a.json:
        print(json.dumps({"gevonden": bool(hits), "aantal": len(hits), "resultaten": hits[:50]}, ensure_ascii=False))
    else:
        if not hits:
            print("Niet gevonden op de EU-lijst" + (f" voor {land}" if land else "") + ".")
        for r in hits[:50]:
            print(f"{r['land']} {r['erkenningsnummer']} | {r['naam']} | {r['plaats']}, {r['regio']} | "
                  f"{r['activiteit_uitleg']}{' | ' + r['opmerking'] if r['opmerking'] else ''} | bijgewerkt {r['laatst_gewijzigd']}")
        if len(hits) > 50:
            print(f"... en nog {len(hits) - 50}")
    sys.exit(0 if hits else 1)


if __name__ == "__main__":
    main()
