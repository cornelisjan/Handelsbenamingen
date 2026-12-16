"""Tests voor weijert.py: python3 -I test_weijert.py"""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weijert as w

def geldig(R, U, PW=1200, PD=800):
    alle = list(R) + ([U] if U else [])
    for x, y, a, b in alle:
        assert x >= -1e-6 and y >= -1e-6 and x + a <= PW + 1e-6 and y + b <= PD + 1e-6, ("buiten pallet", x, y, a, b)
    for i in range(len(alle)):
        for j in range(i + 1, len(alle)):
            p, q = alle[i], alle[j]
            assert p[0] + p[2] <= q[0] + 1e-6 or q[0] + q[2] <= p[0] + 1e-6 or p[1] + p[3] <= q[1] + 1e-6 or q[1] + q[3] <= p[1] + 1e-6, ("overlap", p, q)

def run(*specs, **kw):
    r, secs, P = w.bereken([w.lees_spec(s) for s in specs], **kw)
    for s in secs:
        for _, R in s["lagen"]:
            geldig(R, None)
        geldig(s["A"], s["U"]); geldig(s["B"], s["UB"])
    return r

# bekende aantallen per laag op een europallet
for spec, n in {"400x300x100": 8, "600x400x100": 4, "390x290x110": 8, "400x250x110": 9, "490x290x155": 6, "1200x800x100": 1}.items():
    r = run(spec)
    assert r["secties"][0]["dozen_per_laag"] == n, (spec, r["secties"][0]["dozen_per_laag"], n)

# vullen tot 2150 mm
r = run("390x290x110,kg=5.6")
assert r["lagen"] == 18 and r["hoogte_totaal_mm"] == 2124 and r["dozen_per_pallet"] == 144, r

# gewicht beperkt
r = run("390x290x110,kg=8")
assert r["beperkende_factor"] == "gewicht" and r["bruto_kg"] <= 1000, r

# meerdere doosmaten, catalogus
r = run("71.025,lagen=6,kg=10.8", "390x290x110,lagen=8")
assert [s["lagen"] for s in r["secties"]] == [6, 8] and r["dozen_per_pallet"] == 6 * 6 + 8 * 8
assert r["secties"][0]["naam"].startswith("10kg normaal")

# staande doos voorin
r = run("390x290x110,lagen=8,staand")
s = r["secties"][0]
assert s["staande_dozen"] == 2 and s["staand_lagen_hoog"] == 4 and s["staande_doos_A"][1] == 0

# spiegelen niet
r = run("390x290x110,lagen=6,spiegel=geen")
assert r["secties"][0]["patroon_A"] == r["secties"][0]["patroon_B"]

# fouten
for spec in ("39x29x11", "abc-onbekend", "390x290x110,lagen=0"):
    try:
        run(spec); raise AssertionError(spec)
    except w.Fout as f:
        assert f.code == 2
try:
    run("390x290x110", "400x300x100"); raise AssertionError("lagen verplicht")
except w.Fout:
    pass

# CLI met --json
out = subprocess.run([sys.executable, "-I", os.path.join(w.HIER, "weijert.py"), "--doos", "390x290x110,kg=5.6", "--json", "--geen-plaatje"],
                     capture_output=True, text=True)
j = json.loads(out.stdout); assert out.returncode == 0 and j["ok"] and j["dozen_per_pallet"] == 144
out = subprocess.run([sys.executable, "-I", os.path.join(w.HIER, "weijert.py"), "--doos", "5000x290x110", "--json"], capture_output=True, text=True)
assert out.returncode == 3 and json.loads(out.stdout)["ok"] is False
print("alle tests geslaagd")
