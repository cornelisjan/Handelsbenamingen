#!/usr/bin/env python3
"""Onpallet: palletisatie van identieke dozen op een pallet, met plaatje.

Voorbeelden (maten in mm, tenzij --cm):
  python3 -I onpallet.py 400 250 110 --netto 5 --bruto 5.6 --uit /tmp/pallet.png
  python3 -I onpallet.py 40 25 11 --cm --netto 5 --bruto 5.6 --json

Standaard: europallet 1200 x 800 x 144 mm, 25 kg, max 2150 mm hoog incl. pallet,
max 1000 kg bruto incl. pallet, geen overhang. Dozen blijven rechtop (hoogte = hoogte).

Uitvoer: JSON met de uitkomst (met --json uitsluitend JSON op stdout, ook bij fouten),
plus een SVG en, als het kan, een PNG (playwright of ImageMagick). Geen extra pakketten nodig.
Exitcodes: 0 = gelukt, 2 = ongeldige invoer, 3 = doos past niet.
"""
import argparse, json, math, os, sys
from functools import lru_cache

VERSIE = "2.0"
PALLETS = {"euro": (1200, 800), "industrie": (1200, 1000), "blok": (1200, 1000), "half": (800, 600)}


# ---------------------------------------------------------------- laagpatroon
def normale_posities(X, a, b):
    """Alle combinaties i*a + j*b <= X (de enige zinvolle snijposities)."""
    s = set()
    for i in range(int(X // a) + 1):
        r = X - i * a
        for j in range(int(r // b) + 1):
            s.add(i * a + j * b)
    return sorted(s)


class Laag:
    """Zoekt het maximale aantal dozen l x w op een vlak X x Y (90 graden draaien mag)."""

    def __init__(self, X, Y, l, w):
        self.X, self.Y, self.l, self.w = X, Y, l, w
        self.nx = normale_posities(X, min(l, w), max(l, w))
        self.ny = normale_posities(Y, min(l, w), max(l, w))

    # guillotine: optimaal over alle rechte doorsneden
    @lru_cache(maxsize=None)
    def g(self, X, Y):
        l, w = self.l, self.w
        best = (0, ())
        for a, b in ((l, w), (w, l)):
            if a <= X and b <= Y:
                n = int(X // a) * int(Y // b)
                if n > best[0]:
                    best = (n, ("raster", a, b))
        if best[0] == 0:
            return best
        for x in self.nx:
            if 0 < x <= X / 2:
                n = self.g(x, Y)[0] + self.g(X - x, Y)[0]
                if n > best[0]:
                    best = (n, ("v", x))
        for y in self.ny:
            if 0 < y <= Y / 2:
                n = self.g(X, y)[0] + self.g(X, Y - y)[0]
                if n > best[0]:
                    best = (n, ("h", y))
        return best

    def plaats_g(self, x0, y0, X, Y):
        n, how = self.g(X, Y)
        if n == 0:
            return []
        if how[0] == "raster":
            _, a, b = how
            return [(x0 + i * a, y0 + j * b, a, b) for i in range(int(X // a)) for j in range(int(Y // b))]
        if how[0] == "v":
            x = how[1]
            return self.plaats_g(x0, y0, x, Y) + self.plaats_g(x0 + x, y0, X - x, Y)
        y = how[1]
        return self.plaats_g(x0, y0, X, y) + self.plaats_g(x0, y0 + y, X, Y - y)

    def vijfblok(self, ondergrens):
        """Niet-guillotine molenpatroon (5 blokken). Alleen als de zoekruimte klein genoeg is."""
        X, Y = self.X, self.Y
        nx = [x for x in self.nx if 0 < x < X]
        ny = [y for y in self.ny if 0 < y < Y]
        if len(nx) > 45 or len(ny) > 45:
            return None
        best = None
        g = lambda a, b: self.g(a, b)[0] if a > 0 and b > 0 else 0
        for x1 in nx:
            for x2 in nx:
                if x2 <= x1:
                    continue
                for y1 in ny:
                    for y2 in ny:
                        if y2 <= y1:
                            continue
                        n = (g(x2, y1) + g(X - x2, y2) + g(X - x1, Y - y2) + g(x1, Y - y1) + g(x2 - x1, y2 - y1))
                        if n > ondergrens and (best is None or n > best[0]):
                            best = (n, x1, x2, y1, y2)
        if not best:
            return None
        _, x1, x2, y1, y2 = best
        P = self.plaats_g
        return (P(0, 0, x2, y1) + P(x2, 0, X - x2, y2) + P(x1, y2, X - x1, Y - y2)
                + P(0, y1, x1, Y - y1) + P(x1, y1, x2 - x1, y2 - y1))

    def beste(self):
        lay = self.plaats_g(0, 0, self.X, self.Y)
        v = self.vijfblok(len(lay))
        if v and len(v) > len(lay):
            return v, "molenpatroon (5 blokken)"
        return lay, "blokpatroon"


def centreer(lay, X, Y):
    if not lay:
        return lay
    minx = min(x for x, _, _, _ in lay); miny = min(y for _, y, _, _ in lay)
    maxx = max(x + a for x, _, a, _ in lay); maxy = max(y + b for _, y, _, b in lay)
    dx, dy = (X - (maxx - minx)) / 2 - minx, (Y - (maxy - miny)) / 2 - miny
    return [(x + dx, y + dy, a, b) for x, y, a, b in lay]


def varianten(lay, X, Y):
    """Gespiegelde en gedraaide versies van een laag (zelfde aantal dozen)."""
    return {
        "180 graden gedraaid": [(X - x - a, Y - y - b, a, b) for x, y, a, b in lay],
        "gespiegeld in de lengte": [(X - x - a, y, a, b) for x, y, a, b in lay],
        "gespiegeld in de breedte": [(x, Y - y - b, a, b) for x, y, a, b in lay],
    }


def gelijke_posities(l1, l2):
    k = lambda t: tuple(round(v) for v in t)
    return len(set(map(k, l1)) & set(map(k, l2)))


def kies_even_laag(lay, X, Y, extra=()):
    """Kies voor de even lagen de variant die zo min mogelijk dozen recht boven elkaar zet."""
    opties = list(varianten(lay, X, Y).items()) + list(extra)
    beste = ("zelfde patroon", lay, len(lay))
    for naam, v in opties:
        n = gelijke_posities(lay, v)
        if n < beste[2]:
            beste = (naam, v, n)
    return beste


# ---------------------------------------------------------------- berekening
def bereken(lengte, breedte, hoogte, netto=None, bruto=None, pallet="euro", max_hoogte=2150,
            max_gewicht=1000, pallethoogte=144, palletgewicht=25, overhang=0):
    if pallet in PALLETS:
        PL, PW = PALLETS[pallet]
    else:
        PL, PW = (float(v) for v in str(pallet).lower().split("x"))
    X, Y = PL + 2 * overhang, PW + 2 * overhang
    l, w, h = float(lengte), float(breedte), float(hoogte)
    stapelruimte = max_hoogte - pallethoogte

    L = Laag(X, Y, l, w)
    lay, patroon = L.beste()
    lay = centreer(lay, X, Y)
    per_laag = len(lay)
    if per_laag == 0 or h > stapelruimte:
        return {"ok": False, "fout": "doos past niet op de pallet of is te hoog"}, None, None

    # alternatief optimaal patroon in de andere richting, voor beter kruisverband
    extra = []
    L2 = Laag(Y, X, l, w)
    alt, _ = L2.beste()
    if len(alt) == per_laag:
        alt = centreer([(y, x, b, a) for x, y, a, b in alt], X, Y)
        extra.append(("ander patroon", alt))
    even_naam, even, recht_boven = kies_even_laag(lay, X, Y, extra)

    lagen_h = int(stapelruimte // h)
    lagen, beperking = lagen_h, "hoogte"
    if bruto and max_gewicht:
        lagen_g = int((max_gewicht - palletgewicht) // (per_laag * bruto))
        if lagen_g < lagen:
            lagen, beperking = max(lagen_g, 0), "gewicht"
    dozen = per_laag * lagen
    dozen_lw = sum(1 for _, _, a, _ in lay if a == l)
    r = {
        "ok": True,
        "versie": VERSIE,
        "pallet": {"lengte_mm": PL, "breedte_mm": PW, "hoogte_mm": pallethoogte, "gewicht_kg": palletgewicht,
                   "overhang_mm": overhang},
        "doos": {"lengte_mm": l, "breedte_mm": w, "hoogte_mm": h, "netto_kg": netto, "bruto_kg": bruto},
        "dozen_per_laag": per_laag,
        "lagen": lagen,
        "dozen_per_pallet": dozen,
        "patroon": patroon,
        "dozen_lengte_langs_pallet": dozen_lw,
        "dozen_gedraaid": per_laag - dozen_lw,
        "even_lagen": even_naam,
        "kruisverband": recht_boven < per_laag,
        "dozen_recht_boven_elkaar": recht_boven,
        "hoogte_totaal_mm": round(pallethoogte + lagen * h),
        "ruimte_over_hoogte_mm": round(max_hoogte - pallethoogte - lagen * h),
        "netto_kg": round(dozen * netto, 1) if netto else None,
        "bruto_kg": round(dozen * bruto + palletgewicht, 1) if bruto else None,
        "ruimte_over_gewicht_kg": round(max_gewicht - (dozen * bruto + palletgewicht), 1) if bruto and max_gewicht else None,
        "vulgraad_oppervlak_pct": round(100 * per_laag * l * w / (PL * PW), 1),
        "vulgraad_volume_pct": round(100 * dozen * l * w * h / (PL * PW * stapelruimte), 1),
        "beperkende_factor": beperking,
        "max_hoogte_mm": max_hoogte,
        "max_gewicht_kg": max_gewicht,
        "laag_oneven": [[round(v, 1) for v in t] for t in lay],
        "laag_even": [[round(v, 1) for v in t] for t in even],
    }
    if per_laag and lagen == 0:
        r["ok"] = False
        r["fout"] = "zelfs een laag is te zwaar voor het maximale palletgewicht"
    return r, lay, even


# ---------------------------------------------------------------- tekenen
def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tekenvolgorde(laag):
    """Dozen van achter naar voor (kijker staat aan de kant van grote x en y)."""
    rest = list(laag); uit = []
    achter = lambda p, q: p[0] + p[2] <= q[0] + 1e-6 or p[1] + p[3] <= q[1] + 1e-6  # p ligt achter q
    while rest:
        for i, p in enumerate(rest):
            if not any(achter(q, p) and q is not p and not achter(p, q) for q in rest):
                uit.append(rest.pop(i)); break
        else:
            uit.append(rest.pop(0))
    return uit


def svg(r, lay, even, titel=None):
    PL, PW = r["pallet"]["lengte_mm"], r["pallet"]["breedte_mm"]
    ov = r["pallet"]["overhang_mm"]
    h = r["doos"]["hoogte_mm"]; ph = r["pallet"]["hoogte_mm"]
    lagen = r["lagen"]
    f = lambda v: f"{v:g}"
    Wd, Hd = 1400, 860
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd}" height="{Hd}" viewBox="0 0 {Wd} {Hd}" font-family="Arial, Helvetica, sans-serif">',
         f'<rect width="{Wd}" height="{Hd}" fill="#ffffff"/>']
    d = r["doos"]
    kop = titel or f"Palletisatie doos {f(d['lengte_mm'])} x {f(d['breedte_mm'])} x {f(d['hoogte_mm'])} mm"
    o.append(f'<text x="30" y="40" font-size="24" font-weight="bold" fill="#222">{esc(kop)}</text>')
    o.append(f'<text x="30" y="64" font-size="14" fill="#666">Pallet {f(PL)} x {f(PW)} mm, max {f(r["max_hoogte_mm"])} mm hoog incl. pallet</text>')

    s = min(0.36, 440 / (PL + 2 * ov), 250 / (PW + 2 * ov))
    l0 = d["lengte_mm"]

    def top(ox, oy, laag, label):
        o.append(f'<text x="{ox}" y="{oy-10}" font-size="15" fill="#444">{esc(label)}</text>')
        o.append(f'<rect x="{ox+ov*s:.1f}" y="{oy+ov*s:.1f}" width="{PL*s:.1f}" height="{PW*s:.1f}" fill="#d9b382" stroke="#8a6a3d" stroke-width="2"/>')
        for i, (x, y, a, b) in enumerate(laag):
            kleur = "#f0c987" if a == l0 else "#e3a55a"
            o.append(f'<rect x="{ox+x*s:.1f}" y="{oy+y*s:.1f}" width="{a*s:.1f}" height="{b*s:.1f}" fill="{kleur}" stroke="#7a5525" stroke-width="1.2"/>')
            fs = max(9, min(13, a * s / 3, b * s / 2))
            o.append(f'<text x="{ox+(x+a/2)*s:.1f}" y="{oy+(y+b/2)*s+fs/3:.1f}" font-size="{fs:.0f}" text-anchor="middle" fill="#5a3d16">{i+1}</text>')
        o.append(f'<text x="{ox+(ov+PL/2)*s:.1f}" y="{oy+(PW+2*ov)*s+20:.1f}" font-size="13" text-anchor="middle" fill="#666">{f(PL)} mm</text>')
        o.append(f'<text x="{ox-10}" y="{oy+(ov+PW/2)*s:.1f}" font-size="13" text-anchor="end" fill="#666">{f(PW)}</text>')

    top(70, 110, lay, "Laag 1, 3, 5 ... (bovenaanzicht)")
    lbl = f"Laag 2, 4, 6 ... ({r['even_lagen']})" if r["kruisverband"] else "Laag 2, 4, 6 ... (zelfde patroon, geen kruisverband)"
    top(70, 110 + (PW + 2 * ov) * s + 80, even, lbl)

    # isometrisch
    cx, cy = 870, 630
    tot = r["hoogte_totaal_mm"]
    sc = min(0.32, 560 / (tot + (PL + PW) * 0.5))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))

    def P(x, y, z):
        return (cx + (x - y) * c30 * sc, cy + (x + y) * s30 * sc - z * sc)

    def poly(pts, fill, st):
        o.append('<polygon points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in (P(*p) for p in pts)) + f'" fill="{fill}" stroke="{st}" stroke-width="0.8"/>')

    def blok(x, y, z, dx, dy, dz, c, st="#7a5525"):
        poly([(x, y + dy, z), (x + dx, y + dy, z), (x + dx, y + dy, z + dz), (x, y + dy, z + dz)], c[1], st)
        poly([(x + dx, y, z), (x + dx, y + dy, z), (x + dx, y + dy, z + dz), (x + dx, y, z + dz)], c[2], st)
        poly([(x, y, z + dz), (x + dx, y, z + dz), (x + dx, y + dy, z + dz), (x, y + dy, z + dz)], c[0], st)

    blok(ov, ov, 0, PL, PW, ph, ("#c89a63", "#a97a45", "#8f6536"), "#6b4a24")
    for n in range(lagen):
        laag = lay if n % 2 == 0 else even
        for (x, y, a, b) in tekenvolgorde(laag):
            blok(x, y, ph + n * h, a, b, h, ("#f3d29b", "#dcae6a", "#c8964f"))
    o.append(f'<text x="{cx}" y="{Hd-20}" font-size="13" text-anchor="middle" fill="#666">3D-weergave, {lagen} lagen, totale hoogte {tot} mm</text>')

    rx, ry = 1110, 110
    nk = lambda v, e: f"{v:g} {e}" if v is not None else "-"
    regels = [("Dozen per laag", r["dozen_per_laag"]), ("Lagen", lagen), ("Dozen per pallet", r["dozen_per_pallet"]),
              ("Hoogte incl. pallet", f"{tot} mm"), ("Netto per pallet", nk(r["netto_kg"], "kg")),
              ("Bruto incl. pallet", nk(r["bruto_kg"], "kg")), ("Vulgraad oppervlak", f"{r['vulgraad_oppervlak_pct']:g} %"),
              ("Vulgraad volume", f"{r['vulgraad_volume_pct']:g} %"), ("Beperkend", r["beperkende_factor"]),
              ("Kruisverband", "ja" if r["kruisverband"] else "nee")]
    o.append(f'<rect x="{rx-15}" y="{ry-30}" width="290" height="{len(regels)*32+30}" rx="8" fill="#f6f6f4" stroke="#ddd"/>')
    for i, (k, v) in enumerate(regels):
        o.append(f'<text x="{rx}" y="{ry+i*32}" font-size="15" fill="#555">{k}</text>')
        o.append(f'<text x="{rx+260}" y="{ry+i*32}" font-size="16" font-weight="bold" text-anchor="end" fill="#222">{esc(v)}</text>')
    o.append(f'<rect x="{rx-15}" y="{ry+len(regels)*32+20}" width="14" height="14" fill="#f0c987" stroke="#7a5525"/>'
             f'<text x="{rx+6}" y="{ry+len(regels)*32+32}" font-size="13" fill="#555">lengte langs {f(PL)} mm</text>'
             f'<rect x="{rx-15}" y="{ry+len(regels)*32+44}" width="14" height="14" fill="#e3a55a" stroke="#7a5525"/>'
             f'<text x="{rx+6}" y="{ry+len(regels)*32+56}" font-size="13" fill="#555">gedraaid</text>')
    o.append("</svg>")
    return "\n".join(o)


def naar_png(svg_pad, png_pad):
    """Probeer achtereenvolgens: Python-playwright, Node-playwright, ImageMagick."""
    import subprocess, shutil
    sa, pa = os.path.abspath(svg_pad), os.path.abspath(png_pad)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1400, "height": 860}, device_scale_factor=2)
            pg.goto("file://" + sa); pg.screenshot(path=pa); b.close()
        return True
    except Exception:
        pass
    if shutil.which("node"):
        js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
              "const p=await b.newPage({viewport:{width:1400,height:860},deviceScaleFactor:2});"
              "await p.goto('file://'+process.argv[1]);await p.screenshot({path:process.argv[2]});await b.close();})()"
              ".catch(e=>{console.error(e.message);process.exit(1)})")
        try:
            rr = subprocess.run(["node", "-e", js, sa, pa], capture_output=True, text=True, timeout=60)
            if rr.returncode == 0 and os.path.exists(pa):
                return True
        except Exception:
            pass
    for tool in ("rsvg-convert", "convert", "magick"):
        if shutil.which(tool):
            cmd = [tool, "-o", pa, sa] if tool == "rsvg-convert" else [tool, "-density", "144", sa, pa]
            try:
                if subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0 and os.path.exists(pa):
                    return True
            except Exception:
                pass
    return False


# ---------------------------------------------------------------- cli
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lengte", type=float); p.add_argument("breedte", type=float); p.add_argument("hoogte", type=float)
    p.add_argument("--cm", action="store_true", help="maten in cm in plaats van mm")
    p.add_argument("--netto", type=float, help="netto kg per doos")
    p.add_argument("--bruto", type=float, help="bruto kg per doos (incl. glazuur en karton)")
    p.add_argument("--pallet", default="euro", help="euro | industrie | blok | half | LxB in mm")
    p.add_argument("--max-hoogte", type=float, default=2150, help="mm incl. pallet")
    p.add_argument("--max-gewicht", type=float, default=1000, help="kg bruto incl. pallet, 0 = geen grens")
    p.add_argument("--pallethoogte", type=float, default=144)
    p.add_argument("--palletgewicht", type=float, default=25)
    p.add_argument("--overhang", type=float, default=0, help="mm per zijde")
    p.add_argument("--titel")
    p.add_argument("--uit", default="onpallet.png", help="pad voor de PNG; SVG komt ernaast")
    p.add_argument("--geen-plaatje", action="store_true")
    p.add_argument("--json", action="store_true", help="alleen JSON op stdout (voor andere skills)")
    a = p.parse_args(argv)

    def stop(code, msg):
        if a.json:
            print(json.dumps({"ok": False, "fout": msg}, ensure_ascii=False))
        else:
            print("FOUT:", msg, file=sys.stderr)
        sys.exit(code)

    k = 10 if a.cm else 1
    l, w, h = a.lengte * k, a.breedte * k, a.hoogte * k
    if min(l, w, h) <= 0:
        stop(2, "doosmaten moeten groter dan 0 zijn")
    if not a.cm and max(l, w, h) < 100:
        stop(2, f"doos {a.lengte} x {a.breedte} x {a.hoogte} mm is erg klein; bedoel je cm? Gebruik dan --cm")
    for n, v in (("netto", a.netto), ("bruto", a.bruto)):
        if v is not None and v <= 0:
            stop(2, f"{n}gewicht moet groter dan 0 zijn")
    if a.netto and a.bruto and a.bruto < a.netto:
        stop(2, "bruto gewicht is kleiner dan netto gewicht")
    try:
        r, lay, even = bereken(l, w, h, a.netto, a.bruto, a.pallet, a.max_hoogte, a.max_gewicht,
                               a.pallethoogte, a.palletgewicht, a.overhang)
    except ValueError:
        stop(2, f"onbekende pallet '{a.pallet}'")
    if not r["ok"]:
        stop(3, r["fout"])

    if not a.geen_plaatje:
        base = os.path.splitext(os.path.abspath(a.uit))[0]
        os.makedirs(os.path.dirname(base), exist_ok=True)
        with open(base + ".svg", "w", encoding="utf-8") as fh:
            fh.write(svg(r, lay, even, a.titel))
        r["svg"] = base + ".svg"
        r["png"] = base + ".png" if naar_png(base + ".svg", base + ".png") else None

    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        toon = {k2: v for k2, v in r.items() if k2 not in ("laag_oneven", "laag_even")}
        print(json.dumps(toon, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
