#!/usr/bin/env python3
"""Onpallet: palletisatie van dozen op een pallet, met plaatje (SVG, en PNG als het kan).

Voorbeeld:
  python3 -I onpallet.py 400 300 120 --bruto 5.6 --netto 5 --uit pallet.png
Maten in mm. Standaard europallet 1200 x 800, max 2150 mm hoog incl. pallet (144 mm), max 1000 kg bruto.
Geen extra pakketten nodig. PNG via playwright (indien aanwezig), anders alleen SVG.
"""
import argparse, math, os, sys, json

PALLETS = {"euro": (1200, 800), "industrie": (1200, 1000), "half": (800, 600)}


def grid(L, W, l, w):
    """dozen l (langs L) x w (langs W) in een rechthoek L x W."""
    nx, ny = int(L // l), int(W // w)
    return [(i * l, j * w, l, w) for i in range(nx) for j in range(ny)]


def best_layer(L, W, l, w):
    """Beste laag: enkel raster of twee blokken met verschillende richting (guillotine)."""
    best = []
    for a, b in ((l, w), (w, l)):
        g = grid(L, W, a, b)
        if len(g) > len(best):
            best = g
    # splitsen langs lengte: blok 1 richting (l,w), blok 2 gedraaid
    for a, b in ((l, w), (w, l)):
        for k in range(1, int(L // a) + 1):
            x = k * a
            g1 = grid(x, W, a, b)
            g2 = [(x + p, q, r, s) for p, q, r, s in grid(L - x, W, b, a)]
            if len(g1) + len(g2) > len(best):
                best = g1 + g2
        for k in range(1, int(W // b) + 1):
            y = k * b
            g1 = grid(L, y, a, b)
            g2 = [(p, y + q, r, s) for p, q, r, s in grid(L, W - y, b, a)]
            if len(g1) + len(g2) > len(best):
                best = g1 + g2
    # centreren
    if best:
        mx = max(x + r for x, _, r, _ in best); my = max(y + s for _, y, _, s in best)
        dx, dy = (L - mx) / 2, (W - my) / 2
        best = [(x + dx, y + dy, r, s) for x, y, r, s in best]
    return best


def mirror(layer, L, W):
    """Even lagen 180 graden gedraaid voor kruisverband."""
    return [(L - x - r, W - y - s, r, s) for x, y, r, s in layer]


def bereken(a):
    L, W = PALLETS[a.pallet] if a.pallet in PALLETS else tuple(map(int, a.pallet.split("x")))
    l, w, h = a.lengte, a.breedte, a.hoogte
    fmt = lambda v: f"{v:g}"
    laag = best_layer(L, W, l, w)
    per_laag = len(laag)
    max_lagen_h = int((a.max_hoogte - a.pallethoogte) // h)
    lagen = max_lagen_h
    beperking = "hoogte"
    if a.bruto and per_laag:
        max_lagen_g = int((a.max_gewicht - a.palletgewicht) // (per_laag * a.bruto))
        if max_lagen_g < lagen:
            lagen, beperking = max_lagen_g, "gewicht"
    dozen = per_laag * lagen
    r = {
        "pallet": f"{L} x {W} mm", "doos": f"{fmt(l)} x {fmt(w)} x {fmt(h)} mm",
        "dozen_per_laag": per_laag, "lagen": lagen, "dozen_per_pallet": dozen,
        "hoogte_totaal_mm": round(a.pallethoogte + lagen * h),
        "vulgraad_oppervlak_pct": round(100 * per_laag * l * w / (L * W), 1),
        "vulgraad_volume_pct": round(100 * dozen * l * w * h / (L * W * (a.max_hoogte - a.pallethoogte)), 1),
        "beperkende_factor": beperking,
        "netto_kg": round(dozen * a.netto, 1) if a.netto else None,
        "bruto_kg": round(dozen * a.bruto + a.palletgewicht, 1) if a.bruto else None,
        "kruisverband": sorted(map(lambda t: tuple(round(v) for v in t), mirror(laag, L, W))) != sorted(map(lambda t: tuple(round(v) for v in t), laag)),
    }
    return r, laag, (L, W, l, w, h)


# ---------- tekenen ----------
def svg(r, laag, dims, a):
    L, W, l, w, h = dims
    lagen = r["lagen"]
    out = []
    Wd, Hd = 1400, 860
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd}" height="{Hd}" viewBox="0 0 {Wd} {Hd}" font-family="Arial, Helvetica, sans-serif">')
    out.append(f'<rect width="{Wd}" height="{Hd}" fill="#ffffff"/>')
    titel = a.titel or f"Palletisatie doos {r['doos']} op {r['pallet']}"
    out.append(f'<text x="30" y="40" font-size="24" font-weight="bold" fill="#222">{titel}</text>')

    # --- bovenaanzicht oneven en even laag ---
    s = 0.36
    def top(ox, oy, lay, label):
        out.append(f'<text x="{ox}" y="{oy-10}" font-size="15" fill="#444">{label}</text>')
        out.append(f'<rect x="{ox}" y="{oy}" width="{L*s}" height="{W*s}" fill="#d9b382" stroke="#8a6a3d" stroke-width="2"/>')
        for i, (x, y, rr, ss) in enumerate(lay):
            kleur = "#f0c987" if rr == lay[0][2] else "#e6a95c"
            out.append(f'<rect x="{ox+x*s:.1f}" y="{oy+y*s:.1f}" width="{rr*s:.1f}" height="{ss*s:.1f}" fill="{kleur}" stroke="#7a5525" stroke-width="1.2"/>')
            out.append(f'<text x="{ox+(x+rr/2)*s:.1f}" y="{oy+(y+ss/2)*s+5:.1f}" font-size="13" text-anchor="middle" fill="#5a3d16">{i+1}</text>')
        out.append(f'<text x="{ox+L*s/2}" y="{oy+W*s+20}" font-size="13" text-anchor="middle" fill="#666">{L} mm</text>')
        out.append(f'<text x="{ox-10}" y="{oy+W*s/2}" font-size="13" text-anchor="end" fill="#666">{W}</text>')
    top(70, 100, laag, "Laag 1, 3, 5 ... (bovenaanzicht)")
    top(70, 100 + W * s + 80, mirror(laag, L, W), "Laag 2, 4, 6 ... (180° gedraaid)" if r["kruisverband"] else "Laag 2, 4, 6 ... (zelfde patroon, geen kruisverband)")

    # --- isometrisch 3D ---
    cx, cy = 870, 640
    tot_h = r["hoogte_totaal_mm"]
    sc = min(0.32, 560 / (tot_h + (L + W) * 0.5))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    def P(x, y, z):
        return (cx + (x - y) * c30 * sc, cy + (x + y) * s30 * sc - z * sc)
    def poly(pts, fill, stroke="#7a5525", sw=0.8):
        d = " ".join(f"{px:.1f},{py:.1f}" for px, py in (P(*p) for p in pts))
        out.append(f'<polygon points="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def box(x, y, z, dx, dy, dz, top_c, left_c, right_c, st="#7a5525"):
        poly([(x, y+dy, z), (x+dx, y+dy, z), (x+dx, y+dy, z+dz), (x, y+dy, z+dz)], left_c, st)
        poly([(x+dx, y, z), (x+dx, y+dy, z), (x+dx, y+dy, z+dz), (x+dx, y, z+dz)], right_c, st)
        poly([(x, y, z+dz), (x+dx, y, z+dz), (x+dx, y+dy, z+dz), (x, y+dy, z+dz)], top_c, st)
    ph = a.pallethoogte
    # pallet (draai zodat 120 cm naar rechts-voor loopt)
    box(0, 0, 0, L, W, ph, "#c89a63", "#a97a45", "#8f6536", "#6b4a24")
    for n in range(lagen):
        lay = laag if n % 2 == 0 else mirror(laag, L, W)
        z = ph + n * h
        # teken van achter naar voor
        for (x, y, rr, ss) in sorted(lay, key=lambda t: (t[0] + t[1])):
            box(x, y, z, rr, ss, h, "#f3d29b", "#dcae6a", "#c8964f")
    out.append(f'<text x="{cx}" y="{Hd-25}" font-size="13" text-anchor="middle" fill="#666">3D-weergave, {lagen} lagen, totale hoogte {tot_h} mm</text>')

    # --- gegevens ---
    rx, ry = 1110, 100
    regels = [
        ("Dozen per laag", r["dozen_per_laag"]), ("Lagen", r["lagen"]),
        ("Dozen per pallet", r["dozen_per_pallet"]), ("Hoogte incl. pallet", f"{tot_h} mm"),
        ("Netto per pallet", f"{r['netto_kg']} kg" if r["netto_kg"] is not None else "-"),
        ("Bruto incl. pallet", f"{r['bruto_kg']} kg" if r["bruto_kg"] is not None else "-"),
        ("Vulgraad oppervlak", f"{r['vulgraad_oppervlak_pct']} %"),
        ("Vulgraad volume", f"{r['vulgraad_volume_pct']} %"),
        ("Beperkend", r["beperkende_factor"]),
        ("Kruisverband", "ja" if r["kruisverband"] else "nee"),
    ]
    out.append(f'<rect x="{rx-15}" y="{ry-30}" width="290" height="{len(regels)*32+30}" rx="8" fill="#f6f6f4" stroke="#ddd"/>')
    for i, (k, v) in enumerate(regels):
        out.append(f'<text x="{rx}" y="{ry+i*32}" font-size="15" fill="#555">{k}</text>')
        out.append(f'<text x="{rx+260}" y="{ry+i*32}" font-size="16" font-weight="bold" text-anchor="end" fill="#222">{v}</text>')
    out.append("</svg>")
    return "\n".join(out)


def naar_png(svg_pad, png_pad):
    """Probeer achtereenvolgens: Python-playwright, Node-playwright, ImageMagick."""
    import subprocess, shutil
    svg_abs, png_abs = os.path.abspath(svg_pad), os.path.abspath(png_pad)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1400, "height": 860}, device_scale_factor=2)
            pg.goto("file://" + svg_abs); pg.screenshot(path=png_abs); b.close()
        return True
    except Exception:
        pass
    if shutil.which("node"):
        js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
              "const p=await b.newPage({viewport:{width:1400,height:860},deviceScaleFactor:2});"
              "await p.goto('file://'+process.argv[1]);await p.screenshot({path:process.argv[2]});await b.close();})()"
              ".catch(e=>{console.error(e.message);process.exit(1)})")
        r = subprocess.run(["node", "-e", js, svg_abs, png_abs], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(png_abs):
            return True
    if shutil.which("convert"):
        r = subprocess.run(["convert", "-density", "144", svg_abs, png_abs], capture_output=True)
        if r.returncode == 0 and os.path.exists(png_abs):
            return True
    print("PNG maken lukte niet; gebruik de SVG.", file=sys.stderr)
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lengte", type=float, help="doos lengte mm")
    p.add_argument("breedte", type=float, help="doos breedte mm")
    p.add_argument("hoogte", type=float, help="doos hoogte mm")
    p.add_argument("--netto", type=float, help="netto kg per doos")
    p.add_argument("--bruto", type=float, help="bruto kg per doos")
    p.add_argument("--pallet", default="euro", help="euro | industrie | half | LxB in mm")
    p.add_argument("--max-hoogte", type=float, default=2150, help="mm incl. pallet (standaard 2150)")
    p.add_argument("--max-gewicht", type=float, default=1000, help="kg bruto incl. pallet")
    p.add_argument("--pallethoogte", type=float, default=144)
    p.add_argument("--palletgewicht", type=float, default=25)
    p.add_argument("--titel")
    p.add_argument("--uit", default="onpallet.png", help="pad voor PNG (SVG komt ernaast)")
    a = p.parse_args()
    r, laag, dims = bereken(a)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if not laag:
        print("Doos past niet op de pallet.", file=sys.stderr); sys.exit(1)
    base = os.path.splitext(a.uit)[0]
    with open(base + ".svg", "w") as f:
        f.write(svg(r, laag, dims, a))
    print("SVG:", base + ".svg")
    if naar_png(base + ".svg", base + ".png"):
        print("PNG:", base + ".png")


if __name__ == "__main__":
    main()
