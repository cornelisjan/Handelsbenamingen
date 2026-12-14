"""Tests voor labeltekst.py: python3 -I test_labeltekst.py"""
import csv, json, os, subprocess, sys
HIER = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(HIER, "labeltekst.py")


def run(*a):
    p = subprocess.run([sys.executable, "-I", S, *a], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def regels(res, taal):
    b = next(b for b in res["talen"] if b["taal"] == taal)
    return {r["veld"]: r for r in b["regels"]}, b


# vaste zinnen: 24 talen x 7 sleutels, geen lege teksten
z = list(csv.DictReader(open(os.path.join(HIER, "vaste-zinnen.csv"), encoding="utf-8")))
assert len(z) == 168 and all(r["tekst"].strip() for r in z)
assert len({r["taal"] for r in z}) == 24

c, out, _ = run("Oncorhynchus gorbuscha", "--methode", "gevangen", "--gebied", "67", "--vistuig", "PS",
                "--landen", "NL,BE,DE,FR", "--thd", "31.12.2028", "--ingevroren", "14.08.2026",
                "--exploitant", "bv", "--erkenning", "CN 3700/02D83", "--lot", "L1", "--json")
assert c == 0, (c, out)
res = json.loads(out)
r, b = regels(res, "nl")
assert b["landen"] == ["NL", "BE"]
namen = {x["tekst"]: x["geldig_in"] for x in b["regels"] if x["veld"] == "handelsbenaming"}
assert namen == {"Roze zalm": ["NL"], "Roze Pacific zalm": ["BE"]}, namen
assert r["vistuigcategorie"]["tekst"] == "Ringnetten en kruisnetten"
assert r["tht"]["tekst"] == "Ten minste houdbaar tot 31.12.2028"
assert r["ingevroren_op"]["tekst"] == "ingevroren op 14.08.2026"
assert r["productiemethode"]["tekst"].startswith("gevangen: FAO 67")
r, b = regels(res, "fr")
assert r["handelsbenaming"]["tekst"].lower() == "saumon rose du pacifique"  # gemeenschappelijk BE+FR
assert r["tht"]["tekst"] == "à consommer de préférence avant le 31.12.2028"
r, _ = regels(res, "de")
assert r["tht"]["tekst"] == "mindestens haltbar bis 31.12.2028"
assert res["algemeen"]["exploitant"].startswith("AnT Seafood B.V., Het Spijk 2-G")

# einde-maand THT, ontdooid, gekweekt
c, out, _ = run("Salmo salar", "--methode", "gekweekt", "--herkomst", "Norway", "--landen", "NL,DE",
                "--thd", "12.2028", "--ontdooid", "--json")
res = json.loads(out)
r, _ = regels(res, "nl")
assert r["tht"]["tekst"] == "Ten minste houdbaar tot einde 12.2028", r["tht"]
assert r["ontdooid"]["tekst"] == "ontdooid"
assert r["productiemethode"]["tekst"] == "gekweekt: Norway"
r, _ = regels(res, "de")
assert r["productiemethode"]["tekst"] == "in Aquakultur gewonnen: Norway"
assert any("invriesdatum" in w.lower() for w in res["waarschuwingen"])

# FAO 27 deelgebied
c, out, _ = run("Gadus morhua", "--methode", "gevangen", "--gebied", "27 I", "--vistuig", "OTB", "--landen", "NL", "--json")
assert "Barents Sea" in json.loads(out)["algemeen"]["vangstgebied"]

# ongeldige invoer
assert run("Gadus morhua", "--methode", "gevangen", "--landen", "NL")[0] == 2      # geen gebied
assert run("Gadus morhua", "--methode", "gevangen", "--gebied", "67", "--landen", "NL")[0] == 2  # geen vistuig
assert run("Gadus morhua", "--methode", "gekweekt", "--landen", "XX")[0] == 2
assert run("Gadus morhua", "--methode", "gevangen", "--gebied", "999", "--vistuig", "OTB")[0] == 2

# heel de EU: alle 24 talen
c, out, _ = run("Gadus morhua", "--methode", "gevangen", "--gebied", "27 IV", "--vistuig", "OTB", "--landen", "EU", "--json")
res = json.loads(out)
assert len(res["talen"]) == 24, len(res["talen"])
print("alle tests geslaagd")
