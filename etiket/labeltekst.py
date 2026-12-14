#!/usr/bin/env python3
"""Labeltekst voor bevroren vis in alle EU-talen (Kees).

Bouwt per taal de verplichte vermeldingen op uit de officiele EU-teksten in deze repo:
  - handelsbenaming per land van verkoop (handelsbenamingen.csv + eigen_toevoegingen.csv, alleen landelijke namen)
  - productiemethode (1379/2013 art 35), vistuigcategorie (bijlage III), vangstgebied (FAO-code + naam)
  - houdbaarheid, invriesdatum en "ontdooid" (1169/2011 bijlage X, III punt 6, VI deel A)
Wat geen vaste EU-tekst heeft (bewaaradvies, bereiding, gebiedsnaam in andere talen dan EN) komt als
[vertaal: ...] in de uitvoer; Kees (Claude) vult dat aan en markeert het als vertaling.

Voorbeelden:
  python3 -I labeltekst.py "Oncorhynchus gorbuscha" --methode gevangen --gebied 67 --vistuig PS \
      --landen NL,BE,DE --thd 31.12.2028 --ingevroren 14.08.2026 --netto "1 kg" --glazuur 10 \
      --exploitant bv --erkenning "CN 3700/02D83" --lot L2612
  python3 -I labeltekst.py "Gadus morhua" --methode gevangen --gebied "27 I" --vistuig OTB --landen EU
  python3 -I labeltekst.py "Penaeus vannamei" --methode gekweekt --herkomst Ecuador --landen NL --json

Exit: 0 goed, 1 geen handelsbenaming gevonden voor een of meer landen, 2 ongeldige invoer.
"""
import argparse, csv, json, os, sys, unicodedata

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, os.path.join(ROOT, "vangst"))
import vangst  # noqa: E402

EU = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
# officiele EU-talen per lidstaat (talen die op het etiket gebruikt mogen worden)
TALEN_LAND = {"AT": ["de"], "BE": ["nl", "fr", "de"], "BG": ["bg"], "CY": ["el"], "CZ": ["cs"], "DE": ["de"],
              "DK": ["da"], "EE": ["et"], "ES": ["es"], "FI": ["fi", "sv"], "FR": ["fr"], "GR": ["el"],
              "HR": ["hr"], "HU": ["hu"], "IE": ["en", "ga"], "IT": ["it"], "LT": ["lt"], "LU": ["fr", "de"],
              "LV": ["lv"], "MT": ["mt", "en"], "NL": ["nl"], "PL": ["pl"], "PT": ["pt"], "RO": ["ro"],
              "SE": ["sv"], "SI": ["sl"], "SK": ["sk"]}
TAALVOLGORDE = "nl fr de en es it pt da sv fi pl cs sk sl hr hu ro bg el et lv lt mt ga".split()
EXPLOITANTEN = {
    "bv": "AnT Seafood B.V., Het Spijk 2-G, 8321 WT Urk, The Netherlands",
    "seabound": "Seabound, Het Spijk 2-G, 8321 WT Urk, The Netherlands",
    "toto": "Tales of the Ocean, Het Spijk 2-G, 8321 WT Urk, The Netherlands",
    "ltd": "AnT Seafood Ltd., 164a Kenton Road, Middlesex, United Kingdom",
}
METHODE = {"gevangen": "gevangen", "zoetwater": "gevangen_zoet_water", "gekweekt": "gekweekt"}
# "ontdooid" (1169/2011 bijlage VI deel A punt 2); talen zonder geverifieerde tekst staan op None
ONTDOOID = {"bg": "размразена", "cs": "rozmrazeno", "da": "optøet", "de": "aufgetaut", "el": "αποψυγμένο",
            "en": "defrosted", "es": "descongelado", "et": None, "fi": "sulatettu", "fr": "décongelé",
            "ga": "dí-reoite", "hr": None, "hu": None, "it": "decongelato", "lt": None, "lv": None,
            "mt": "iddifrostjat", "nl": "ontdooid", "pl": "rozmrożone", "pt": "descongelado", "ro": "decongelat",
            "sk": "rozmrazené", "sl": "odmrznjeno", "sv": "upptinat"}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower().strip()


def lees(pad):
    with open(pad, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def zinnen():
    z = {}
    for r in lees(os.path.join(HIER, "vaste-zinnen.csv")):
        z.setdefault(r["taal"], {})[r["sleutel"]] = r["tekst"]
    for t, w in ONTDOOID.items():
        if w:
            z.setdefault(t, {})["ontdooid"] = w
    return z


def kaal(s):
    """'… gevangen …' -> 'gevangen'"""
    return s.replace("…", " ").replace("...", " ").strip(" .:")


def met_datum(zin, datum):
    if "…" in zin:
        zin = zin.replace("…", f" {datum} ", 1).replace("…", "")
    else:
        zin = f"{zin} {datum}"
    return " ".join(zin.split())


def namen(latijn, landen):
    rows = lees(os.path.join(ROOT, "handelsbenamingen.csv"))
    e = os.path.join(ROOT, "eigen_toevoegingen.csv")
    if os.path.exists(e):
        rows += lees(e)
    q = norm(latijn)
    hits = [r for r in rows if norm(r["latijnse_naam"]) == q and not r["regio"]]
    if not hits:
        hits = [r for r in rows if q in norm(r["latijnse_naam"]) and not r["regio"]]
    lat = sorted({r["latijnse_naam"] for r in hits})
    out = {}  # (land, taal) -> [namen], soortnamen eerst
    for r in sorted(hits, key=lambda r: (r["via_groep"] != "", r["handelsbenaming"].lower())):
        if r["land"] in landen:
            key = (r["land"], r["taal"].lower())
            l = out.setdefault(key, [])
            n = r["handelsbenaming"] + (" (eigen toevoeging)" if r.get("toelichting") else "")
            if n not in l:
                l.append(n)
    return lat, out


def gebiedsnaam(g):
    if not g:
        return None, None
    qn = g.replace(".", "").replace(" ", "").lower()
    hoofd = {r["fao"]: r["naam_en"] for r in vangst.lees("fao-hoofdgebieden.csv")}
    if qn.isdigit() and qn.zfill(2) in hoofd:
        return f"FAO {qn.zfill(2)}", hoofd[qn.zfill(2)]
    for r in vangst.lees("fao27-37-deelgebieden.csv"):
        if qn in (r["code"].replace(".", "").replace(" ", "").lower(),
                  (r["fao"] + r["code"]).replace(".", "").replace(" ", "").lower()):
            return f"FAO {r['fao']} {r['code']}", r["naam_en"]
    return None, None


def tuig(code):
    if not code:
        return {}
    rows = vangst.lees("vistuig-categorieen.csv")
    res = {}
    for r in rows:
        if r["code"].lower() == code.lower():
            cat = vangst.CORRECTIES.get((r["taal"], r["categorie"], r["code"]), r["categorie"])
            res[r["taal"]] = (cat, r["vistuig"])
    return res


def bouw(a):
    landen = EU if a.landen.upper() == "EU" else [x.strip().upper() for x in a.landen.split(",") if x.strip()]
    fout = [x for x in landen if x not in TALEN_LAND]
    if fout:
        raise ValueError(f"onbekend land: {', '.join(fout)} (gebruik EU-landcodes, GR voor Griekenland)")
    if a.methode != "gekweekt" and not a.gebied:
        raise ValueError("--gebied is verplicht bij gevangen vis")
    if a.methode == "gevangen" and not a.vistuig:
        raise ValueError("--vistuig is verplicht bij zeevisserij (1379/2013 art 35 lid 1 c)")
    talen_wens = [t.strip().lower() for t in a.talen.split(",")] if a.talen else None
    z = zinnen()
    lat, nm = namen(a.latijn, set(landen))
    gcode, gnaam = gebiedsnaam(a.gebied) if a.methode == "gevangen" else (None, None)
    if a.methode == "gevangen" and not gcode:
        raise ValueError(f"vangstgebied '{a.gebied}' niet gevonden (gebruik bv. 67, '27 IV b', '37.1.1')")
    tg = tuig(a.vistuig)
    if a.vistuig and not tg:
        raise ValueError(f"vistuigcode '{a.vistuig}' niet gevonden (zie vangst.py vistuig)")
    taal_landen = {}
    for l in landen:
        for t in TALEN_LAND[l]:
            taal_landen.setdefault(t, []).append(l)
    talen = [t for t in TAALVOLGORDE if t in taal_landen and (not talen_wens or t in talen_wens)]
    res = {"latijnse_naam": lat[0] if len(lat) == 1 else (lat or [a.latijn]), "landen": landen, "talen": [],
           "algemeen": {}, "waarschuwingen": [], "ontbrekende_namen": []}
    alg = res["algemeen"]
    alg["wetenschappelijke_naam"] = lat[0] if len(lat) == 1 else a.latijn
    if gcode:
        alg["vangstgebied"] = f"{gcode} ({gnaam})"
    if a.herkomst:
        alg["land_van_herkomst"] = a.herkomst
    if a.netto:
        alg["netto"] = a.netto
    if a.glazuur is not None:
        alg["glazuur_pct"] = a.glazuur
    if a.exploitant:
        alg["exploitant"] = EXPLOITANTEN.get(a.exploitant.lower(), a.exploitant)
    if a.erkenning:
        alg["identificatiemerk"] = a.erkenning
    if a.lot:
        alg["lot"] = a.lot
    if len(lat) > 1:
        res["waarschuwingen"].append(f"Meerdere Latijnse namen gevonden: {', '.join(lat)}. Geef de exacte naam.")
    for t in talen:
        zt = z.get(t, {})
        blok = {"taal": t, "landen": taal_landen[t], "regels": []}
        R = blok["regels"]
        # handelsbenaming
        per_land = {l: nm.get((l, t), []) for l in taal_landen[t]}
        leeg = [l for l, v in per_land.items() if not v]
        gevuld = [{n.lower() for n in v} for v in per_land.values() if v]
        gemeen = set.intersection(*gevuld) if gevuld else set()
        if gemeen:
            eerste = next(v for v in per_land.values() if v)
            keuze = [n for n in eerste if n.lower() in gemeen]
            R.append({"veld": "handelsbenaming", "tekst": keuze[0], "alternatieven": keuze[1:],
                      "geldig_in": [l for l in taal_landen[t] if l not in leeg]})
        else:
            for l, v in per_land.items():
                if v:
                    R.append({"veld": "handelsbenaming", "tekst": v[0], "alternatieven": v[1:], "geldig_in": [l]})
        for l in leeg:
            R.append({"veld": "handelsbenaming", "tekst": f"[geen naam op de EU-lijst voor {l} in deze taal]",
                      "geldig_in": [l]})
        R.append({"veld": "wetenschappelijke_naam", "tekst": alg["wetenschappelijke_naam"]})
        if a.water is not None and a.water > 5:
            R.append({"veld": "toegevoegd_water", "tekst": f"[vertaal: met toegevoegd water ({a.water:g}%)]",
                      "officieel": False})
        if a.ontdooid:
            o = zt.get("ontdooid")
            R.append({"veld": "ontdooid", "tekst": o or "[vertaal: ontdooid]", "officieel": bool(o)})
        # productiemethode + gebied + vistuig
        pm = zt.get(METHODE[a.methode])
        pm_k = kaal(pm) if pm else f"[vertaal: {a.methode}]"
        if a.methode == "gekweekt":
            herk = a.herkomst or "[land van kweek]"
            R.append({"veld": "productiemethode", "tekst": f"{pm_k}: {herk}", "officieel_deel": pm_k})
        else:
            if a.methode == "zoetwater":
                gtxt = a.gebied  # zoetwater: naam van het water + land
            else:
                gtxt = gcode + (f" – {gnaam}" if t == "en" else f" – [vertaal: {gnaam}]")
            R.append({"veld": "productiemethode", "tekst": f"{pm_k}: {gtxt}", "officieel_deel": pm_k})
        if tg:
            cat, typ = tg.get(t, (None, None))
            R.append({"veld": "vistuigcategorie", "tekst": cat or "[vertaal vistuigcategorie]",
                      "type_optioneel": typ})
        # data
        if a.thd:
            sleutel = "tenminste_houdbaar_tot" if a.thd.count(".") == 2 or a.thd.count("-") == 2 \
                else "tenminste_houdbaar_tot_einde"
            zz = zt.get(sleutel)
            R.append({"veld": "tht", "tekst": met_datum(zz, a.thd) if zz else f"[vertaal: THT {a.thd}]"})
        if a.ingevroren:
            zz = zt.get("ingevroren_op")
            R.append({"veld": "ingevroren_op", "tekst": met_datum(zz, a.ingevroren) if zz
                      else f"[vertaal: ingevroren op {a.ingevroren}]"})
        R.append({"veld": "bewaren", "tekst": "[vertaal: Bewaren bij -18 °C of kouder. Na ontdooien niet opnieuw invriezen.]"})
        res["talen"].append(blok)
    for l in landen:
        if not any(nm.get((l, t)) for t in TALEN_LAND[l]):
            res["ontbrekende_namen"].append(l)
        elif not all(nm.get((l, t)) for t in TALEN_LAND[l]):
            mist = [t for t in TALEN_LAND[l] if not nm.get((l, t))]
            res["waarschuwingen"].append(f"{l}: geen naam in taal {', '.join(mist)} op de lijst; gebruik de andere taal/talen van {l}.")
    if a.ingevroren and len([x for x in a.ingevroren.replace("-", ".").replace("/", ".").split(".") if x]) < 3:
        res["waarschuwingen"].append("Invriesdatum moet dag, maand en jaar hebben (1169/2011 bijlage X punt 3 c).")
    if a.water is not None and a.water > 5:
        res["waarschuwingen"].append("Meer dan 5% toegevoegd water: vermelding in de benaming verplicht "
                                     "(1169/2011 bijlage VI deel A punt 6) en water in de ingredientenlijst.")
    # algemene controles
    if a.methode == "gekweekt" and not a.herkomst:
        res["waarschuwingen"].append("Kweek: land van kweek (herkomst) is verplicht (art 38 lid 2).")
    if gcode and gcode.split()[1] in ("27", "37") and len(gcode.split()) == 2:
        res["waarschuwingen"].append("FAO 27/37: deelgebied of sector is verplicht (art 38 lid 1 a).")
    if not a.ingevroren:
        res["waarschuwingen"].append("Bevroren onverwerkte vis: invriesdatum is verplicht (1169/2011 bijlage III punt 6).")
    if not a.thd:
        res["waarschuwingen"].append("THT/houdbaarheidsdatum ontbreekt.")
    if a.glazuur and a.glazuur > 0 and a.netto:
        res["waarschuwingen"].append("Glazuur: het nettogewicht moet zonder glazuur zijn (1169/2011 bijlage IX punt 5).")
    if not a.lot:
        res["waarschuwingen"].append("Partij/lotnummer ontbreekt (Richtlijn 2011/91).")
    if not a.erkenning:
        res["waarschuwingen"].append("Identificatiemerk (erkenningsnummer) ontbreekt (853/2004 bijlage II sectie I).")
    if not a.exploitant:
        res["waarschuwingen"].append("Naam en adres exploitant ontbreekt (1169/2011 art 9 lid 1 h).")
    return res


def tekst(res):
    o = []
    alg = res["algemeen"]
    o.append(f"# Labeltekst {alg['wetenschappelijke_naam']}  (landen: {', '.join(res['landen'])})")
    for b in res["talen"]:
        o.append(f"\n## {b['taal'].upper()}  ({', '.join(b['landen'])})")
        for r in b["regels"]:
            x = r["tekst"]
            if r["veld"] == "handelsbenaming":
                x = f"{x}" + (f"   [alternatief: {', '.join(r['alternatieven'])}]" if r.get("alternatieven") else "") \
                    + (f"   [alleen {', '.join(r['geldig_in'])}]" if len(r["geldig_in"]) < len(b["landen"]) else "")
            if r["veld"] == "vistuigcategorie" and r.get("type_optioneel"):
                x += f"   [type mag erbij: {r['type_optioneel']}]"
            o.append(f"- {r['veld']}: {x}")
    o.append("\n## Taalonafhankelijk")
    for k, v in alg.items():
        if k == "wetenschappelijke_naam":
            continue
        o.append(f"- {k}: {v}")
    if res["ontbrekende_namen"]:
        o.append(f"\nGeen handelsbenaming op de EU-lijst voor: {', '.join(res['ontbrekende_namen'])}. "
                 "Vraag de lidstaat om een naam (of zoek een eigen toevoeging) voordat je daar verkoopt.")
    if res["waarschuwingen"]:
        o.append("\nLet op:")
        o += [f"- {w}" for w in res["waarschuwingen"]]
    o.append("\nVaste zinnen: officiele teksten 1169/2011 en 1379/2013 (EUR-Lex). [vertaal: ...] = geen vaste EU-tekst, "
             "laten vertalen en als vertaling controleren.")
    return "\n".join(o)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("latijn")
    p.add_argument("--methode", choices=list(METHODE), required=True)
    p.add_argument("--gebied", help="FAO-gebied, bv. 67, '27 IV b'; bij zoetwater: naam van het water + land")
    p.add_argument("--vistuig", help="code uit bijlage III, bv. PS, OTB, LLD")
    p.add_argument("--herkomst", help="land van kweek (verplicht bij gekweekt)")
    p.add_argument("--landen", default="NL", help="landen van verkoop, bv. NL,BE,DE of EU")
    p.add_argument("--talen", help="alleen deze talen tonen, bv. nl,de,fr")
    p.add_argument("--thd", help="houdbaarheidsdatum: dd.mm.jjjj (met dag) of mm.jjjj (einde maand)")
    p.add_argument("--ingevroren", help="invriesdatum dd.mm.jjjj, bv. 14.08.2026")
    p.add_argument("--ontdooid", action="store_true", help="product is ontdooid verkocht")
    p.add_argument("--netto", help="nettogewicht zonder glazuur, bv. '1 kg'")
    p.add_argument("--glazuur", type=float, help="glazuur in procent")
    p.add_argument("--exploitant", help="bv, seabound, toto, ltd of eigen tekst")
    p.add_argument("--erkenning", help="erkenningsnummer van de producent, bv. 'CN 3700/02D83'")
    p.add_argument("--lot")
    p.add_argument("--water", type=float, help="toegevoegd water in procent van het eindproduct")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        res = bouw(a)
    except ValueError as e:
        print(f"Fout: {e}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else tekst(res))
    sys.exit(1 if res["ontbrekende_namen"] else 0)


if __name__ == "__main__":
    main()
