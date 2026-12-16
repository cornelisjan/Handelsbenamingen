#!/usr/bin/env python3
"""Weijert: stapelplan voor een pallet met een of meer doosmaten, met plaatje.

Gebaseerd op de pallet-planner van een collega van Cornelis. Wat Weijert doet:
- per doosmaat het beste legpatroon (beide richtingen, blokken binnen blokken);
- de buitenste dozen tegen de rand van de pallet (rechte kanten), ruimte zit binnenin;
- meerdere doosmaten boven elkaar (de eerste --doos ligt onderop);
- per blok lagen spiegelen voor stevigheid (patroon A / B);
- optioneel een staande doos in een opening aan de voorkant.

Voorbeelden (maten in mm):
  python3 -I weijert.py --doos 390x290x110,kg=5.6 --uit /tmp/w.png
  python3 -I weijert.py --doos 71.025,lagen=6,kg=10.8 --doos 390x290x110,kg=5.6 --json --uit /tmp/w.png
  python3 -I weijert.py --doos "390x290x110,staand,spiegel=lr" --json
  python3 -I weijert.py --catalogus

Doos-spec: "LxBxH" in mm of een code/naam uit dozen-catalogus.csv, daarna komma-opties:
  lagen=N   aantal lagen (weglaten mag alleen bij de bovenste doos: vult tot max hoogte/gewicht)
  kg=X      bruto kg per doos       naam=TEKST   kopje voor deze doosmaat
  staand    staande doos voorin     spiegel=vb|lr|rot|geen   per=N  (spiegelen per N lagen, standaard 3)
Standaard: europallet 1200 x 800 x 144 mm (voorkant = 1200), 25 kg, max 2150 mm, max 1000 kg bruto.
Exitcodes: 0 = gelukt, 2 = ongeldige invoer, 3 = past niet.
"""
import argparse, csv, json, math, os, sys

VERSIE = "1.0"
E = 1e-6
HIER = os.path.dirname(os.path.abspath(__file__))
PALLETS = {"euro": (1200, 800, 144), "blok": (1200, 800, 130)}
KLEUREN = [("#37abe6", "#1e6fa8"), ("#5cc98c", "#25814d"), ("#b49cf2", "#6a50c8"),
           ("#f2c14e", "#a87908"), ("#f08fb2", "#b2416c"), ("#7fd3d0", "#2a8a87")]
STAAND_KLEUR = "#ff4f00"
SPIEGEL = {"vb": "voor-achter", "lr": "links-rechts", "rot": "180 graden", "none": "niet"}


class Fout(Exception):
    def __init__(self, code, msg):
        super().__init__(msg); self.code = code


# ---------------------------------------------------------------- catalogus
def catalogus():
    pad = os.path.join(HIER, "dozen-catalogus.csv")
    if not os.path.exists(pad):
        return []
    with open(pad, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def zoek_doos(term):
    t = term.strip().lower()
    rijen = catalogus()
    hits = [r for r in rijen if r["code"] and r["code"].lower() == t]
    if not hits:
        hits = [r for r in rijen if r["naam"].lower() == t or f"{r['leverancier']} {r['naam']}".lower() == t]
    if not hits:
        hits = [r for r in rijen if t in f"{r['leverancier']} {r['naam']}".lower()]
    if len(hits) != 1:
        opties = "; ".join(f"{r['leverancier']} {r['naam']}" for r in hits[:8]) or "geen"
        raise Fout(2, f"doos '{term}' niet eenduidig gevonden in de catalogus (treffers: {opties})")
    r = hits[0]
    return float(r["lengte_mm"]), float(r["breedte_mm"]), float(r["hoogte_mm"]), f"{r['naam']} ({r['leverancier']})"


def lees_spec(spec):
    delen = [d.strip() for d in spec.split(",") if d.strip()]
    if not delen:
        raise Fout(2, "lege --doos")
    kop = delen[0]
    b = {"lagen": None, "kg": 0.0, "naam": "", "staand": False, "spiegel": "vb", "per": 3}
    try:
        maten = [float(v.replace(" ", "")) for v in kop.lower().replace("×", "x").split("x")]
        if len(maten) != 3:
            raise ValueError
        b["l"], b["w"], b["h"] = maten
    except ValueError:
        b["l"], b["w"], b["h"], b["naam"] = zoek_doos(kop)
    for d in delen[1:]:
        k, _, v = d.partition("=")
        k = k.strip().lower(); v = v.strip()
        try:
            if k == "lagen": b["lagen"] = int(v)
            elif k in ("kg", "bruto"): b["kg"] = float(v.replace(",", "."))
            elif k == "naam": b["naam"] = v
            elif k == "staand": b["staand"] = v.lower() not in ("0", "nee", "uit", "false")
            elif k == "spiegel":
                v = {"geen": "none", "niet": "none"}.get(v.lower(), v.lower())
                if v not in SPIEGEL: raise ValueError
                b["spiegel"] = v
            elif k == "per": b["per"] = int(v)
            else: raise Fout(2, f"onbekende optie '{k}' in --doos {spec}")
        except ValueError:
            raise Fout(2, f"ongeldige waarde '{d}' in --doos {spec}")
    if min(b["l"], b["w"], b["h"]) <= 0:
        raise Fout(2, "doosmaten moeten groter dan 0 zijn")
    if max(b["l"], b["w"], b["h"]) < 100:
        raise Fout(2, f"doos {kop} mm is erg klein; maten gaan in mm (bv. 390x290x110)")
    if b["lagen"] is not None and not 1 <= b["lagen"] <= 60:
        raise Fout(2, "lagen moet tussen 1 en 60 liggen")
    if b["per"] < 1:
        raise Fout(2, "per moet minstens 1 zijn")
    return b


# ---------------------------------------------------------------- legpatroon
class Pakker:
    """Blokken-in-blokken patroon: raster linksvoor, rest rechts en achter recursief."""

    def __init__(self, a, b):
        self.OR = [(a, b)] if a == b else [(a, b), (b, a)]
        self.M = {}

    def pack(self, w, d, l):
        if w <= E or d <= E:
            return []
        key = (round(w, 2), round(d, 2), l)
        if key in self.M:
            return self.M[key]
        best = []
        for a, b in self.OR:
            NX, NY = int(math.floor(w / a + E)), int(math.floor(d / b + E))
            if not NX or not NY:
                continue
            cand = [(NX, j) for j in range(1, NY + 1)] + [(i, NY) for i in range(1, NX)]
            for nx, ny in cand:
                base = [(i * a, j * b, a, b) for i in range(nx) for j in range(ny)]
                bw, bd = nx * a, ny * b
                alles = base
                if l > 0:
                    r1, t1 = self.pack(w - bw, d, l - 1), self.pack(bw, d - bd, l - 1)
                    r2, t2 = self.pack(w - bw, bd, l - 1), self.pack(w, d - bd, l - 1)
                    R, T = (r1, t1) if len(r1) + len(t1) >= len(r2) + len(t2) else (r2, t2)
                    alles = base + [(x + bw, y, p, q) for x, y, p, q in R] + [(x, y + bd, p, q) for x, y, p, q in T]
                if len(alles) > len(best):
                    best = alles
        self.M[key] = best
        return best


def bbox(r):
    return (max((x + a for x, _, a, _ in r), default=0), max((y + b for _, y, _, b in r), default=0))


def jx(r, W):
    X = bbox(r)[0]
    return [(x + (W - X) * (x / (X - a) if X - a > E else 0), y, a, b) for x, y, a, b in r]


def jy(r, D):
    Y = bbox(r)[1]
    return [(x, y + (D - Y) * (y / (Y - b) if Y - b > E else 0), a, b) for x, y, a, b in r]


def schuif(r, dx, dy):
    return [(x + dx, y + dy, a, b) for x, y, a, b in r]


def compact(r, W, D, vast=None):
    """Duw dozen naar de dichtstbijzijnde rand, zodat de buitenkanten recht zijn."""
    al = [list(q) for q in r]
    obs = [list(vast)] if vast else []
    ovY = lambda a, b: a[1] < b[1] + b[3] - E and b[1] < a[1] + a[3] - E
    ovX = lambda a, b: a[0] < b[0] + b[2] - E and b[0] < a[0] + a[2] - E
    for _ in range(3):
        L = sorted([q for q in al if q[0] + q[2] / 2 <= W / 2 + E], key=lambda q: q[0])
        R = sorted([q for q in al if q[0] + q[2] / 2 > W / 2 + E], key=lambda q: -(q[0] + q[2]))
        for q in L:
            nx = 0
            for o in al + obs:
                if o is not q and ovY(o, q) and o[0] + o[2] <= q[0] + E: nx = max(nx, o[0] + o[2])
            q[0] = nx
        for q in R:
            nx = W - q[2]
            for o in al + obs:
                if o is not q and ovY(o, q) and o[0] >= q[0] + q[2] - E: nx = min(nx, o[0] - q[2])
            q[0] = nx
        F = sorted([q for q in al if q[1] + q[3] / 2 <= D / 2 + E], key=lambda q: q[1])
        B = sorted([q for q in al if q[1] + q[3] / 2 > D / 2 + E], key=lambda q: -(q[1] + q[3]))
        for q in F:
            ny = 0
            for o in al + obs:
                if o is not q and ovX(o, q) and o[1] + o[3] <= q[1] + E: ny = max(ny, o[1] + o[3])
            q[1] = ny
        for q in B:
            ny = D - q[3]
            for o in al + obs:
                if o is not q and ovX(o, q) and o[1] >= q[1] + q[3] - E: ny = min(ny, o[1] - q[3])
            q[1] = ny
    return [tuple(q) for q in al]


def spiegel(q, mir, PW, PD):
    x, y, a, b = q
    if mir in ("vb", "rot"): y = PD - y - b
    if mir in ("lr", "rot"): x = PW - x - a
    return (x, y, a, b)


def sectie(b, P):
    """Legpatronen voor een doosmaat. Coordinaten in mm: x langs de voorkant, y = 0 is de voorkant."""
    PW, PD = P["pw"], P["pd"]
    steps = max(PW, PD) / min(b["l"], b["w"])
    lv = 1 if steps > 30 else 2 if steps > 14 else 3
    pk = Pakker(b["l"], b["w"])
    warn, U, n = [], None, 0
    if b["staand"]:
        g, ud, sw = b["h"], b["w"], (PW - b["h"]) / 2
        n = round(b["l"] / b["h"])
        if n < 1:
            raise Fout(3, "de doos is liggend hoger dan lang; een staande doos is dan niet zinvol")
        if sw < 0 or ud > PD:
            raise Fout(3, "de staande doos past niet op deze pallet")
        best = None
        for sd in sorted({b["w"], b["l"]}):
            if sd < ud - E or sd > PD + E:
                continue
            L, Bk = pk.pack(sw, sd, lv), pk.pack(PW, PD - sd, lv)
            tot, ed = 2 * len(L) + len(Bk), (len(L) > 0) + (len(Bk) > 0)
            if not best or tot > best[0] or (tot == best[0] and ed > best[1]):
                best = (tot, ed, L, Bk)
        if not best:
            raise Fout(3, "de staande doos past niet op deze pallet")
        _, _, L, Bk = best
        lx = bbox(L)[0]
        bk = jx(Bk, PW); by = bbox(bk)[1]
        U = (sw, 0.0, g, ud)
        A = compact(L + schuif(L, PW - lx, 0) + schuif(bk, 0, PD - by), PW, PD, U)
        diff = b["l"] - n * b["h"]
        if abs(diff) > 5:
            warn.append(f"staand is de doos {b['l']:g} mm hoog, {n} lagen zijn {n*b['h']:g} mm (verschil {abs(diff):g} mm)")
    else:
        A = compact(jy(jx(pk.pack(PW, PD, lv), PW), PD), PW, PD)
    if not A:
        raise Fout(3, "deze doos is te groot voor de pallet")
    randen = [("links", any(q[0] < E for q in A)), ("rechts", any(q[0] + q[2] > PW - E for q in A)),
              ("voorkant", any(q[1] < E for q in A)), ("achterkant", any(q[1] + q[3] > PD - E for q in A))]
    los = [nm for nm, ok in randen if not ok]
    if los:
        warn.append("aan de " + " en ".join(los) + " komt geen doos tegen de rand van de pallet"
                    + ("; zet de staande doos uit voor rechte kanten" if b["staand"] else ""))
    N = n if b["staand"] else max(1, b["per"])
    mir = b["spiegel"]
    opp = sum(q[2] * q[3] for q in A) + (U[2] * U[3] if U else 0)
    s = {"A": A, "B": [spiegel(q, mir, PW, PD) for q in A], "U": U, "UB": spiegel(U, mir, PW, PD) if U else None,
         "N": N, "n": n, "warn": warn, "fill": opp / (PW * PD) * 100}
    if U:
        z = sectie({**b, "staand": False}, P)
        s.update(A0=z["A"], B0=z["B"], fill0=z["fill"])
    return s


# ---------------------------------------------------------------- hele pallet
def bereken(dozen, pallet="euro", max_hoogte=2150, max_gewicht=1000, pallethoogte=None, palletgewicht=25):
    if pallet in PALLETS:
        PW, PD, PH = PALLETS[pallet]
    else:
        try:
            PW, PD = (float(v) for v in str(pallet).lower().split("x"))
        except ValueError:
            raise Fout(2, f"onbekende pallet '{pallet}' (euro, blok of BxD in mm)")
        PH = 144
    if pallethoogte is not None:
        PH = pallethoogte
    P = {"pw": PW, "pd": PD, "ph": PH, "mh": max_hoogte or 0}
    if not dozen:
        raise Fout(2, "geef minstens een --doos")
    for i, b in enumerate(dozen[:-1]):
        if b["lagen"] is None:
            raise Fout(2, f"doos {i+1}: geef lagen=N (alleen de bovenste doos mag zonder, die vult tot de max)")

    def stapel(ly_top):
        secs, warn, zc, L0 = [], [], 0.0, 0
        for i, b in enumerate(dozen):
            s = sectie(b, P)
            ly = b["lagen"] if b["lagen"] is not None else ly_top
            s["warn"] = [f"doos {i+1}: {w}" for w in s["warn"]]
            ups = []
            if s["U"]:
                k = 0
                while (k + 1) * s["n"] <= ly:
                    ups.append({"z": k * s["n"], "r": s["UB"] if k % 2 and b["spiegel"] != "none" else s["U"]}); k += 1
            full = len(ups) * s["n"] if s["U"] else ly
            if s["U"] and ly > full:
                rest = ly - full
                s["warn"].append(f"doos {i+1}: " + (f"de bovenste {rest} lagen hebben" if rest > 1 else "de bovenste laag heeft")
                                 + f" geen volledige staande doos (die is {s['n']} lagen hoog), daar liggen {len(s['A0'])} dozen per laag")
            lagen = []
            for l in range(ly):
                useB = (l // s["N"]) % 2 == 1 and b["spiegel"] != "none"
                if l < full:
                    lagen.append(("B" if useB else "A", s["B"] if useB else s["A"]))
                else:
                    lagen.append(("B0" if useB else "A0", s["B0"] if useB else s["A0"]))
            s.update(i=i, b=b, ly=ly, z0=zc, L0=L0, ups=ups, full=full, lagen=lagen)
            warn += s["warn"]
            zc += ly * b["h"]; L0 += ly
            secs.append(s)
        top = zc
        for s in secs:
            for u in s["ups"]:
                top = max(top, s["z0"] + u["z"] * s["b"]["h"] + s["b"]["l"])
        aantal = sum(len(r) for s in secs for _, r in s["lagen"]) + sum(len(s["ups"]) for s in secs)
        kg = sum((sum(len(r) for _, r in s["lagen"]) + len(s["ups"])) * s["b"]["kg"] for s in secs)
        return secs, warn, top, aantal, kg

    beperking = "opgegeven lagen"
    top_b = dozen[-1]
    if top_b["lagen"] is None:
        if not max_hoogte:
            raise Fout(2, "geef lagen=N bij de bovenste doos als er geen maximale hoogte is")
        onder = sum(b["lagen"] * b["h"] for b in dozen[:-1])
        ly = int(math.floor((max_hoogte - PH - onder) / top_b["h"] + E))
        if ly < 1:
            raise Fout(3, "onder de maximale hoogte is geen ruimte voor de bovenste doos")
        ly = min(ly, 60)
        beperking = "hoogte"
        while ly > 1:
            secs, warn, top, aantal, kg = stapel(ly)
            if PH + top > max_hoogte + E:
                ly -= 1; continue
            if max_gewicht and kg and kg + palletgewicht > max_gewicht + E:
                ly -= 1; beperking = "gewicht"; continue
            break
    else:
        ly = top_b["lagen"]
    secs, warn, top, aantal, kg = stapel(ly)
    if max_hoogte and PH + top > max_hoogte + E:
        warn.insert(0, f"te hoog: de pallet wordt {PH+top:g} mm, {PH+top-max_hoogte:g} mm boven de max van {max_hoogte:g} mm")
    bruto = kg + palletgewicht if kg else None
    if max_gewicht and bruto and bruto > max_gewicht + E:
        warn.insert(0, f"te zwaar: {bruto:g} kg bruto incl. pallet, max is {max_gewicht:g} kg")

    rd = lambda r: [[round(v, 1) for v in q] for q in r]
    out_secs = []
    for s in secs:
        b = s["b"]
        mt = len(s["A"]) if s["full"] > 0 else None
        zonder = len(s["A0"]) if s["U"] else len(s["A"])
        dz = sum(len(r) for _, r in s["lagen"]) + len(s["ups"])
        out_secs.append({
            "naam": naam(s), "doos_mm": [b["l"], b["w"], b["h"]], "bruto_kg_per_doos": b["kg"] or None,
            "lagen": s["ly"], "van_laag": s["L0"] + 1, "tot_laag": s["L0"] + s["ly"],
            "dozen_per_laag": mt if b["staand"] else len(s["A"]),
            "dozen_per_laag_zonder_staande": zonder if b["staand"] else None,
            "staande_dozen": len(s["ups"]), "staand_lagen_hoog": s["n"] or None,
            "dozen": dz, "spiegelen": SPIEGEL[b["spiegel"]], "spiegelen_per_lagen": s["N"],
            "vulgraad_oppervlak_pct": round(s["fill"] if s["full"] > 0 or not s["U"] else s["fill0"], 1),
            "patroon_A": rd(s["A"]), "patroon_B": rd(s["B"]),
            "staande_doos_A": [round(v, 1) for v in s["U"]] if s["U"] else None,
            "staande_doos_B": [round(v, 1) for v in s["UB"]] if s["U"] else None,
            "patroon_zonder_staande": rd(s["A0"]) if s["U"] else None,
        })
    r = {"ok": True, "versie": VERSIE,
         "pallet": {"breedte_mm": PW, "diepte_mm": PD, "hoogte_mm": PH, "gewicht_kg": palletgewicht},
         "max_hoogte_mm": max_hoogte, "max_gewicht_kg": max_gewicht,
         "secties": out_secs, "lagen": sum(s["ly"] for s in secs), "dozen_per_pallet": aantal,
         "hoogte_totaal_mm": round(PH + top, 1), "bruto_kg": round(bruto, 1) if bruto else None,
         "beperkende_factor": beperking, "waarschuwingen": warn}
    return r, secs, P


def naam(s):
    b = s["b"]
    return b["naam"] or f"Doos {s['i']+1} ({b['l']:g}x{b['w']:g}x{b['h']:g} mm)"


# ---------------------------------------------------------------- tekenen
def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def boxes3d(secs, P):
    """Alle dozen als (x0,y0,z0,x1,y1,z1,kleur)."""
    out = []
    for s in secs:
        b, c = s["b"], KLEUREN[s["i"] % len(KLEUREN)]
        for l, (pat, r) in enumerate(s["lagen"]):
            z = s["z0"] + l * b["h"]
            col = c[1] if pat.startswith("B") else c[0]
            for x, y, a, d in r:
                out.append((x, y, z, x + a, y + d, z + b["h"], col))
        for u in s["ups"]:
            x, y, a, d = u["r"]; z = s["z0"] + u["z"] * b["h"]
            out.append((x, y, z, x + a, y + d, z + b["l"], STAAND_KLEUR))
    return out


def tekenvolgorde(bx):
    """Painter: kijker staat voor (y klein), rechts (x groot) en boven. Ver/laag eerst."""
    n = len(bx)
    na = [[] for _ in range(n)]; indeg = [0] * n
    for i in range(n):
        p = bx[i]
        for j in range(n):
            if i == j: continue
            q = bx[j]
            # p moet voor q getekend worden als p achter (grotere y), links of onder q ligt
            if p[1] >= q[4] - E or p[3] <= q[0] + E or p[5] <= q[2] + E:
                if not (q[1] >= p[4] - E or q[3] <= p[0] + E or q[5] <= p[2] + E):
                    na[i].append(j); indeg[j] += 1
    rest = sorted(range(n), key=lambda k: (-bx[k][1], bx[k][0], bx[k][2]))
    klaar, uit = set(), []
    queue = [k for k in rest if indeg[k] == 0]
    while len(uit) < n:
        if not queue:
            queue = [next(k for k in rest if k not in klaar)]
        k = queue.pop(0)
        if k in klaar: continue
        klaar.add(k); uit.append(bx[k])
        for j in na[k]:
            indeg[j] -= 1
            if indeg[j] == 0 and j not in klaar: queue.append(j)
    return uit


def schaduw(hexkleur, f):
    h = hexkleur.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v * f))) for v in (r, g, b))


def svg(r, secs, P, titel=None):
    PW, PD, PH = P["pw"], P["pd"], P["ph"]
    # bovenaanzichten verzamelen
    figs = []
    for s in secs:
        b, c, nm = s["b"], KLEUREN[s["i"] % len(KLEUREN)], naam(s)
        def lagen_van(pats):
            idx = [s["L0"] + l + 1 for l, (p, _) in enumerate(s["lagen"]) if p in pats]
            if not idx: return ""
            rr, st = [], idx[0]
            for a, bb in zip(idx, idx[1:] + [None]):
                if bb != a + 1:
                    rr.append(f"{st}" if st == a else f"{st}-{a}"); st = bb
            return "lagen " + ", ".join(rr)
        if s["full"] > 0 or not s["U"]:
            figs.append((f"{nm}: patroon A", lagen_van({"A"}), s["A"], s["U"], c[0]))
            if b["spiegel"] != "none" and lagen_van({"B"}):
                figs.append((f"{nm}: patroon B", lagen_van({"B"}), s["B"], s["UB"], c[1]))
        if s["U"] and s["full"] < s["ly"]:
            figs.append((f"{nm}: zonder staande doos", lagen_van({"A0", "B0"}), s["A0"], None, c[0]))

    ts = min(0.3, 360 / PW)
    fw, fh = PW * ts + 40, PD * ts + 70
    kol = 2
    rijen = math.ceil(len(figs) / kol)
    Wd = 1500
    Hd = max(860, 130 + rijen * fh + 20)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd}" height="{Hd:.0f}" viewBox="0 0 {Wd} {Hd:.0f}" font-family="Arial, Helvetica, sans-serif">',
         f'<rect width="{Wd}" height="{Hd:.0f}" fill="#ffffff"/>']
    kop = titel or "Stapelplan " + " + ".join(naam(s) for s in secs)
    o.append(f'<text x="30" y="40" font-size="24" font-weight="bold" fill="#222">{esc(kop)}</text>')
    o.append(f'<text x="30" y="64" font-size="14" fill="#666">Pallet {PW:g} x {PD:g} mm (voorkant = {PW:g}), max {r["max_hoogte_mm"]:g} mm hoog incl. pallet. Bovenaanzicht: voorkant onderaan.</text>')

    for k, (t, sub, R, U, col) in enumerate(figs):
        ox, oy = 40 + (k % kol) * (fw + 20), 110 + (k // kol) * fh
        o.append(f'<text x="{ox}" y="{oy}" font-size="15" font-weight="bold" fill="#333">{esc(t)}</text>')
        o.append(f'<text x="{ox}" y="{oy+18}" font-size="12" fill="#666">{esc(sub)}</text>')
        y0 = oy + 28
        Y = lambda q: y0 + (PD - q[1] - q[3]) * ts
        o.append(f'<rect x="{ox}" y="{y0}" width="{PW*ts:.1f}" height="{PD*ts:.1f}" fill="#e6d2b0" stroke="#8a6a3a" stroke-width="1.5"/>')
        for i, q in enumerate(R):
            o.append(f'<rect x="{ox+q[0]*ts:.1f}" y="{Y(q):.1f}" width="{q[2]*ts:.1f}" height="{q[3]*ts:.1f}" fill="{col}" stroke="#0b2a40" stroke-width="1"/>')
            fs = max(8, min(12, q[2] * ts / 3, q[3] * ts / 2))
            o.append(f'<text x="{ox+(q[0]+q[2]/2)*ts:.1f}" y="{Y(q)+q[3]*ts/2+fs/3:.1f}" font-size="{fs:.0f}" text-anchor="middle" fill="#fff">{i+1}</text>')
        if U:
            o.append(f'<rect x="{ox+U[0]*ts:.1f}" y="{Y(U):.1f}" width="{U[2]*ts:.1f}" height="{U[3]*ts:.1f}" fill="{STAAND_KLEUR}" stroke="#0b2a40" stroke-width="1"/>')
        o.append(f'<text x="{ox+PW*ts/2:.1f}" y="{y0+PD*ts+15:.1f}" font-size="12" text-anchor="middle" fill="#666">voorkant</text>')

    # 3D rechts
    cx, cy = 1010, Hd - 180
    tot = r["hoogte_totaal_mm"]
    sc = min(0.3, 520 / (tot + (PW + PD) * 0.5), 330 / (PW * 0.87 + PD * 0.87))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    # kijker voor (y=0) en rechts: y' = PD - y zodat voorkant naar de kijker wijst
    def Pp(x, y, z):
        yy = PD - y
        return (cx + (x - yy) * c30 * sc, cy + (x + yy) * s30 * sc - z * sc)
    def poly(pts, fill):
        o.append('<polygon points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in (Pp(*p) for p in pts))
                 + f'" fill="{fill}" stroke="#0b2a40" stroke-width="0.6"/>')
    def blok(x0, y0, z0, x1, y1, z1, col):
        poly([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], schaduw(col, 0.85))   # voorkant
        poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], schaduw(col, 0.7))    # rechterkant
        poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], col)                  # bovenkant
    blok(0, 0, 0, PW, PD, PH, "#c9a36b")
    for x0, y0, z0, x1, y1, z1, col in tekenvolgorde(boxes3d(secs, P)):
        blok(x0, y0, z0 + PH, x1, y1, z1 + PH, col)
    lx, ly = Pp(PW / 2, 0, 0)
    o.append(f'<text x="{lx:.1f}" y="{ly+28:.1f}" font-size="13" text-anchor="middle" fill="#666">voorkant</text>')

    # samenvatting
    rx, ry = 1180, 110
    regels = [("Dozen per pallet", r["dozen_per_pallet"]), ("Lagen", r["lagen"]),
              ("Hoogte incl. pallet", f"{r['hoogte_totaal_mm']:g} mm"),
              ("Bruto incl. pallet", f"{r['bruto_kg']:g} kg" if r["bruto_kg"] else "-")]
    for sd in r["secties"]:
        pl = sd["dozen_per_laag"] if sd["dozen_per_laag"] is not None else sd["dozen_per_laag_zonder_staande"]
        regels.append((sd["naam"][:24], f"{sd['lagen']} x {pl}" + (f" + {sd['staande_dozen']}" if sd["staande_dozen"] else "")))
    o.append(f'<rect x="{rx-15}" y="{ry-30}" width="310" height="{len(regels)*30+30}" rx="8" fill="#f6f6f4" stroke="#ddd"/>')
    for i, (k, v) in enumerate(regels):
        o.append(f'<text x="{rx}" y="{ry+i*30}" font-size="14" fill="#555">{esc(k)}</text>')
        o.append(f'<text x="{rx+280}" y="{ry+i*30}" font-size="15" font-weight="bold" text-anchor="end" fill="#222">{esc(v)}</text>')
    o.append("</svg>")
    return "\n".join(o), Wd, int(Hd)


def naar_png(svg_pad, png_pad, w, h):
    """Python-playwright, Node-playwright of ImageMagick."""
    import subprocess, shutil
    sa, pa = os.path.abspath(svg_pad), os.path.abspath(png_pad)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            pg.goto("file://" + sa); pg.screenshot(path=pa); b.close()
        return True
    except Exception:
        pass
    if shutil.which("node"):
        js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
              f"const p=await b.newPage({{viewport:{{width:{w},height:{h}}},deviceScaleFactor:2}});"
              "await p.goto('file://'+process.argv[1]);await p.screenshot({path:process.argv[2]});await b.close();})()"
              ".catch(e=>{console.error(e.message);process.exit(1)})")
        try:
            rr = subprocess.run(["node", "-e", js, sa, pa], capture_output=True, text=True, timeout=90)
            if rr.returncode == 0 and os.path.exists(pa):
                return True
        except Exception:
            pass
    for tool in ("rsvg-convert", "convert", "magick"):
        if shutil.which(tool):
            cmd = [tool, "-o", pa, sa] if tool == "rsvg-convert" else [tool, "-density", "144", sa, pa]
            try:
                if subprocess.run(cmd, capture_output=True, timeout=90).returncode == 0 and os.path.exists(pa):
                    return True
            except Exception:
                pass
    return False


# ---------------------------------------------------------------- cli
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--doos", action="append", default=[], help="doos-spec, herhaalbaar, van onder naar boven")
    p.add_argument("--pallet", default="euro", help="euro | blok | BxD in mm (B = voorkant)")
    p.add_argument("--max-hoogte", type=float, default=2150, help="mm incl. pallet, 0 = geen")
    p.add_argument("--max-gewicht", type=float, default=1000, help="kg bruto incl. pallet, 0 = geen")
    p.add_argument("--pallethoogte", type=float)
    p.add_argument("--palletgewicht", type=float, default=25)
    p.add_argument("--titel")
    p.add_argument("--uit", default="weijert.png", help="pad voor de PNG; SVG komt ernaast")
    p.add_argument("--geen-plaatje", action="store_true")
    p.add_argument("--json", action="store_true", help="alleen JSON op stdout (voor andere skills)")
    p.add_argument("--catalogus", action="store_true", help="toon de dozencatalogus")
    a = p.parse_args(argv)

    if a.catalogus:
        for r in catalogue_rows():
            print(f"{r['leverancier']:<26} {r['code'] or '-':<8} {r['naam']:<20} {r['lengte_mm']}x{r['breedte_mm']}x{r['hoogte_mm']}")
        return 0
    try:
        dozen = [lees_spec(s) for s in a.doos]
        r, secs, P = bereken(dozen, a.pallet, a.max_hoogte, a.max_gewicht, a.pallethoogte, a.palletgewicht)
        if not a.geen_plaatje:
            base = os.path.splitext(os.path.abspath(a.uit))[0]
            os.makedirs(os.path.dirname(base), exist_ok=True)
            tekst, w, h = svg(r, secs, P, a.titel)
            with open(base + ".svg", "w", encoding="utf-8") as fh:
                fh.write(tekst)
            r["svg"] = base + ".svg"
            r["png"] = base + ".png" if naar_png(base + ".svg", base + ".png", w, h) else None
    except Fout as f:
        if a.json:
            print(json.dumps({"ok": False, "fout": str(f)}, ensure_ascii=False))
        else:
            print("FOUT:", f, file=sys.stderr)
        return f.code
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        for sd in r["secties"]:
            pl = sd["dozen_per_laag"] if sd["dozen_per_laag"] is not None else sd["dozen_per_laag_zonder_staande"]
            extra = f" + {sd['staande_dozen']} staand" if sd["staande_dozen"] else ""
            print(f"{sd['naam']}: {sd['lagen']} lagen x {pl} per laag{extra} = {sd['dozen']} dozen")
        print(f"Totaal {r['dozen_per_pallet']} dozen, {r['lagen']} lagen, {r['hoogte_totaal_mm']:g} mm hoog"
              + (f", {r['bruto_kg']:g} kg bruto" if r["bruto_kg"] else "") + f" (beperkend: {r['beperkende_factor']})")
        for w in r["waarschuwingen"]:
            print("Let op:", w)
        if r.get("png") or r.get("svg"):
            print("Plaatje:", r.get("png") or r.get("svg"))
    return 0


catalogue_rows = catalogus

if __name__ == "__main__":
    sys.exit(main())
