"""Tests voor onpallet.py: python3 -I test_onpallet.py"""
import os, sys, json, random, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import onpallet as op

def geldig(lay, X, Y):
    for x, y, a, b in lay:
        assert x >= -1e-6 and y >= -1e-6 and x + a <= X + 1e-6 and y + b <= Y + 1e-6, ("buiten pallet", x, y, a, b)
    for i in range(len(lay)):
        for j in range(i + 1, len(lay)):
            x1, y1, a1, b1 = lay[i]; x2, y2, a2, b2 = lay[j]
            assert x1 + a1 <= x2 + 1e-6 or x2 + a2 <= x1 + 1e-6 or y1 + b1 <= y2 + 1e-6 or y2 + b2 <= y1 + 1e-6, ("overlap", lay[i], lay[j])

def run(l, w, h, **kw):
    r, lay, even = op.bereken(l, w, h, **kw)
    X = r["pallet"]["lengte_mm"] + 2 * r["pallet"]["overhang_mm"]; Y = r["pallet"]["breedte_mm"] + 2 * r["pallet"]["overhang_mm"]
    geldig(lay, X, Y); geldig(even, X, Y)
    assert len(even) == len(lay)
    return r

# bekende uitkomsten europallet
for (l, w), n in {(400, 300): 8, (600, 400): 4, (300, 200): 16, (400, 200): 12, (385, 260): 9, (1200, 800): 1}.items():
    r = run(l, w, 100)
    assert r["dozen_per_laag"] == n, (l, w, r["dozen_per_laag"], n)

# gemengd patroon moet beter zijn dan elk raster
r = run(380, 280, 100)
assert r["dozen_per_laag"] >= 8, r["dozen_per_laag"]

# lagen en grenzen
r = run(400, 300, 120, netto=5, bruto=5.6)
assert r["lagen"] == 16 and r["hoogte_totaal_mm"] <= 2150 and r["bruto_kg"] <= 1000
r = run(400, 300, 120, netto=10, bruto=11)
assert r["beperkende_factor"] == "gewicht" and r["bruto_kg"] <= 1000, r
r = run(400, 300, 120, netto=10, bruto=11, max_gewicht=0)
assert r["beperkende_factor"] == "hoogte"

# willekeurige dozen: altijd geldig en nooit slechter dan een eenvoudig raster
random.seed(1)
for _ in range(150):
    l, w = random.randint(150, 600), random.randint(100, 450)
    r = run(l, w, 100)
    raster = max((1200 // l) * (800 // w), (1200 // w) * (800 // l))
    assert r["dozen_per_laag"] >= raster
    assert r["dozen_per_laag"] * l * w <= 1200 * 800

# CLI: JSON en foutcodes
s = os.path.join(os.path.dirname(os.path.abspath(__file__)), "onpallet.py")
d = tempfile.mkdtemp()
p = subprocess.run([sys.executable, "-I", s, "40", "30", "12", "--cm", "--bruto", "5.6", "--json", "--uit", d + "/x.png"], capture_output=True, text=True)
j = json.loads(p.stdout); assert p.returncode == 0 and j["ok"] and j["dozen_per_laag"] == 8 and os.path.exists(j["svg"])
p = subprocess.run([sys.executable, "-I", s, "40", "30", "12", "--json", "--geen-plaatje"], capture_output=True, text=True)
assert p.returncode == 2 and json.loads(p.stdout)["fout"].endswith("--cm")
p = subprocess.run([sys.executable, "-I", s, "1300", "900", "100", "--json", "--geen-plaatje"], capture_output=True, text=True)
assert p.returncode == 3 and not json.loads(p.stdout)["ok"]
print("alle tests geslaagd")
