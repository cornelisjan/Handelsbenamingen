"""Pieter: snelle kostprijs/verkoopprijs bevroren vis vanaf een FOB-, CFR- of CIF-prijs.
Invoerrecht komt uit de TARIC-database van Klaas (taric/taric-vis-bevroren.csv).

Voorbeelden:
  python3 -I pieter.py 3.20 --basis CFR --valuta USD --koers 1.08 --code 0303631090 --land CN
  python3 -I pieter.py 3200 --per ton --basis FOB --valuta USD --koers 1.08 --zoek "Gadus morhua" \
        --land NO --marge 6
  python3 -I pieter.py 2.95 --basis CIF --valuta EUR --recht 7.5 --marge-kg 0.25

Opties (bedragen in de valuta van de prijs, tenzij EUR vermeld):
  --basis FOB|CFR|CIF       leveringsconditie van de opgegeven prijs (standaard CFR)
  --valuta USD|EUR|...      valuta van de prijs (standaard EUR); --koers = aantal valuta per 1 EUR
  --veiligheid 0.010        koers zoveel nadeliger rekenen (standaard 0,010; geef de marktkoers op)
  --per kg|ton              prijs per kg of per ton (standaard kg)
  --code 10 cijfers         TARIC-code; of --zoek "<Latijnse naam/woord>" (moet 1 code geven,
                            anders gebruik --code). --land XX = land van oorsprong (ISO-2)
  --recht 7.5               invoerrecht in % handmatig (overschrijft database)
  --geen-pref               reken met recht derde landen, ook als er een preferentie is
  --vracht 0.20             zeevracht per kg (alleen bij FOB), of
  --containervracht 4600    vracht per container (standaard 4600 USD)
  --netto 22500             netto kg per container (standaard 22500)
  --vracht-valuta USD       valuta van de vracht (standaard USD)
  --verzekering 0.3         verzekering in % van CFR (standaard 0; hoort bij de douanewaarde)
  --afhandeling 0.06        EUR/kg: afhandeling + loskosten, of
  --afhandeling-container 3700   EUR per container (standaard 3700)
  --inklaring 0.08          EUR/kg: inklaring, THC, havenkosten, documenten, keuring
  --transport 0.04          EUR/kg: vervoer haven -> koelhuis/klant
  --opslag 0.05             EUR/kg: koelhuis (in/uitslag + opslag)
  --overig 0.02             EUR/kg: overige kosten (financiering, bankkosten, ...)
  --marge 6                 marge in % van de kostprijs, of --marge-kg 0.25 (EUR/kg)
  --csv pad                 pad naar taric-vis-bevroren.csv (standaard ../taric/ of zelfde map)
  --bewaar                  berekening toevoegen aan prijshistorie.csv (met --product, --latijn,
                            --leverancier, --notitie)
  --historie "zonnevis"     eerdere berekeningen tonen (zoekt in alle velden)
  --historie-csv pad        ander historiebestand
"""
import csv, sys, os, argparse, unicodedata, datetime

EER = {'NO', 'IS', 'LI'}

# Standaardwaarden van Cornelis (dec 2026); overschrijfbaar met de opties.
STD_VRACHT = 4600.0       # zeevracht per container, in USD
STD_AFHANDELING = 3700.0  # afhandeling + loskosten per container, in EUR
STD_VEILIGHEID = 0.010     # koers EUR/USD 0,010 nadeliger rekenen (1,102 -> 1,092)
STD_NETTO = 22500.0       # netto kg per container (bevestigd door Cornelis)
STD_VRACHT_DATUM = '2026-12-11'  # laatst bevestigde reefervracht China -> RTM/ANR/HAM (ongeveer gelijk)
VRACHT_MAX_DAGEN = 30     # daarna vraagt Pieter om de actuele vracht
KOERSRISICO = (0.02, 0.03)  # kostprijs ook tonen bij een koers die zoveel slechter is
HISTORIE_VELDEN = ['datum', 'product', 'latijn', 'leverancier', 'land', 'code', 'prijs', 'valuta', 'per', 'basis',
                   'marktkoers', 'rekenkoers', 'vracht_container', 'vracht_datum', 'afhandeling_container', 'netto_kg',
                   'recht_pct', 'cif_eur_kg', 'kostprijs_eur_kg', 'notitie']

def historie_pad(pad=None):
    if pad: return pad
    gedeeld = '/mnt/project-files/database/pieter'
    if os.path.isdir(gedeeld): return os.path.join(gedeeld, 'prijshistorie.csv')
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prijshistorie.csv')

def toon_historie(term, pad):
    if not os.path.exists(pad): print('Nog geen prijshistorie in', pad); return
    rows = list(csv.DictReader(open(pad, encoding='utf-8')))
    w = norm(term).split()
    hit = [r for r in rows if all(x in norm(' '.join(r.values())) for x in w)]
    print(f'{len(hit)} berekening(en) voor "{term}" ({pad})')
    for r in hit:
        print(f"{r['datum']}  {r['product'][:45]:<45} {r['land']:<3} {r['prijs']} {r['valuta']}/{r['per']} {r['basis']}"
              f"  koers {r['rekenkoers']}  recht {r['recht_pct']}%  -> kostprijs {r['kostprijs_eur_kg']} EUR/kg  {r['leverancier']}")

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).lower()

def pct(s):
    s = (s or '').split('%')[0].strip()
    try:
        return float(s)
    except ValueError:
        return None

def zoek_csv(pad):
    if pad: return pad
    hier = os.path.dirname(os.path.abspath(__file__))
    for p in [os.path.join(hier, '..', 'taric', 'taric-vis-bevroren.csv'),
              os.path.join(hier, 'taric-vis-bevroren.csv'),
              '/mnt/project-files/database/taric/taric-vis-bevroren.csv']:
        if os.path.exists(p): return p
    return None

def main():
    a = argparse.ArgumentParser(add_help=False)
    a.add_argument('prijs', type=float, nargs='?')
    a.add_argument('--basis', default='CFR'); a.add_argument('--valuta', default='EUR')
    a.add_argument('--koers', type=float); a.add_argument('--veiligheid', type=float, default=STD_VEILIGHEID); a.add_argument('--per', default='kg')
    a.add_argument('--code', nargs='+'); a.add_argument('--zoek'); a.add_argument('--land')
    a.add_argument('--recht', type=float); a.add_argument('--geen-pref', action='store_true')
    a.add_argument('--vracht', type=float); a.add_argument('--containervracht', type=float, default=STD_VRACHT)
    a.add_argument('--netto', type=float, default=STD_NETTO); a.add_argument('--vracht-valuta', default='USD'); a.add_argument('--verzekering', type=float, default=0.0)
    a.add_argument('--afhandeling', type=float, default=0.0)
    a.add_argument('--afhandeling-container', type=float, default=STD_AFHANDELING)
    for k in ['inklaring', 'transport', 'opslag', 'overig']: a.add_argument('--' + k, type=float, default=0.0)
    a.add_argument('--marge', type=float); a.add_argument('--marge-kg', type=float)
    a.add_argument('--csv'); a.add_argument('-h', '--help', action='store_true')
    a.add_argument('--bewaar', action='store_true'); a.add_argument('--historie')
    a.add_argument('--historie-csv'); a.add_argument('--product'); a.add_argument('--latijn')
    a.add_argument('--leverancier', default=''); a.add_argument('--notitie', default='')
    o = a.parse_args()
    if o.historie: toon_historie(o.historie, historie_pad(o.historie_csv)); return
    if o.help or o.prijs is None: print(__doc__); return
    basis = o.basis.upper(); val = o.valuta.upper(); land = (o.land or '').upper()
    if basis not in ('FOB', 'CFR', 'CNF', 'CIF'): sys.exit('basis moet FOB, CFR of CIF zijn')
    if basis == 'CNF': basis = 'CFR'
    if val != 'EUR' and not o.koers: sys.exit(f'Geef --koers (aantal {val} per 1 EUR).')
    markt = o.koers
    if o.koers: o.koers = round(o.koers - o.veiligheid, 4)  # veiligheidsmarge: minder USD per EUR
    koers = 1.0 if val == 'EUR' else o.koers
    prijs = o.prijs / (1000 if o.per.lower().startswith('t') else 1)
    notes = []

    # vracht
    vracht = 0.0
    if basis == 'FOB':
        if o.vracht is not None: vracht = o.vracht
        else: vracht = o.containervracht / o.netto
        vv = o.vracht_valuta.upper()
        if vv != val:  # vracht omrekenen naar valuta van de prijs (alleen USD/EUR)
            if not o.koers: sys.exit(f'Vracht is in {vv}: geef --koers (USD per 1 EUR).')
            vracht = vracht * o.koers if vv == 'EUR' else vracht / o.koers
    cfr = prijs + vracht
    verz = 0.0 if basis == 'CIF' else cfr * o.verzekering / 100
    cif = cfr + verz
    cif_eur = cif / koers

    # invoerrecht
    regel = None; recht = o.recht; bron = 'handmatig opgegeven'
    if recht is None and (o.code or o.zoek):
        p = zoek_csv(o.csv)
        if not p: sys.exit('taric-vis-bevroren.csv niet gevonden; geef --csv of --recht.')
        rows = list(csv.DictReader(open(p, encoding='utf-8')))
        if o.code:
            c = ''.join(o.code).replace(' ', '').replace('.', '')
            hit = [r for r in rows if r['goederencode'].startswith(c)]
        else:
            w = norm(o.zoek).split()
            hit = [r for r in rows if all(x in norm(r['volledige_omschrijving'] + ' ' + r['latijnse_namen']) for x in w)]
        if len(hit) != 1:
            print(f'{len(hit)} codes gevonden; kies er een met --code:')
            for r in hit[:40]: print(f"  {r['opgemaakt']}  {r['soort_product']}: {r['volledige_omschrijving'][-110:]}  | recht {r['recht_derde_landen']}")
            return
        regel = hit[0]
        derde = pct(regel['recht_derde_landen'])
        pref = None; prefbron = ''
        if land:
            col = 'pref_' + land
            if col in regel and pct(regel[col]) is not None: pref, prefbron = pct(regel[col]), col
            elif land in EER and pct(regel['EER_NO_IS_LI']) is not None: pref, prefbron = pct(regel['EER_NO_IS_LI']), 'EER'
            elif land and col not in regel:
                notes.append(f'Geen preferentiekolom voor {land}: gerekend met recht derde landen. Valt {land} onder GSP+/EBA '
                             f"({regel['GSP+_en_EBA'] or '-'}) of SAP Balkan ({regel['SAP_westelijke_Balkan_e.a.'] or '-'}), reken dan opnieuw met --recht.")
        if derde is None:
            sys.exit(f"Recht derde landen niet als % te lezen ({regel['recht_derde_landen']!r}); geef --recht.")
        if pref is not None and pref < derde and not o.geen_pref:
            recht, bron = pref, f'preferentie {land} ({prefbron}), oorsprongsbewijs nodig; recht derde landen {derde:g}%'
        else:
            recht, bron = derde, 'recht derde landen' + (f' (geen lagere preferentie voor {land})' if land and not o.geen_pref else '')
        if regel['contingenten']: notes.append('Contingent mogelijk: ' + regel['contingenten'])
        if regel['recht_bijzondere_bestemming']: notes.append('Bijzondere bestemming (verwerking): ' + regel['recht_bijzondere_bestemming'])
        docs = [k for k, v in [('IUU-vangstcertificaat', regel['vangstcertificaat_IUU']), ('CITES', regel['CITES'])] if v == 'ja']
        if docs: notes.append('Documenten: ' + ', '.join(docs) + ', plus veterinaire grenscontrole (GDB/CHED-P).')
    if recht is None:
        recht = 0.0; bron = 'GEEN code of recht opgegeven: 0% gerekend'
    invoerrecht = cif_eur * recht / 100

    if o.afhandeling_container: o.afhandeling += o.afhandeling_container / o.netto
    kosten = o.afhandeling + o.inklaring + o.transport + o.opslag + o.overig
    kostprijs = cif_eur + invoerrecht + kosten
    if o.marge_kg is not None: marge = o.marge_kg; mtxt = f'{o.marge_kg:.3f} EUR/kg'
    elif o.marge is not None: marge = kostprijs * o.marge / 100; mtxt = f'{o.marge:g}% van kostprijs'
    else: marge = 0.0; mtxt = 'geen marge opgegeven'
    verkoop = kostprijs + marge

    e = lambda x: x / koers  # valuta -> EUR
    print('PIETER, inkoop-kostprijs (EUR per kg, excl. btw)')
    if regel: print(f"Product: {regel['opgemaakt']}  {regel['soort_product']}, {regel['omschrijving']}")
    print(f"Prijs: {o.prijs:g} {val}/{o.per} {basis}" + (f'  (rekenkoers {o.koers:g} USD/EUR = markt {markt:g} - {o.veiligheid:g})' if o.koers else ''))
    if basis == 'FOB' and o.vracht is None: print(f'Vracht: {o.containervracht:g} {o.vracht_valuta.upper()}/container, afhandeling+lossen: {o.afhandeling_container:g} EUR/container, {o.netto:g} kg netto')
    print('-' * 52)
    lines = [(f'{basis if basis!="CIF" else "CIF"}-prijs', e(prijs))]
    if basis == 'FOB': lines.append(('+ zeevracht', e(vracht)))
    if basis != 'CIF' and verz: lines.append((f'+ verzekering ({o.verzekering:g}% van CFR)', e(verz)))
    lines.append(('= CIF / douanewaarde', cif_eur))
    lines.append((f'+ invoerrecht {recht:g}%', invoerrecht))
    for k in ['afhandeling', 'inklaring', 'transport', 'opslag', 'overig']:
        v = getattr(o, k)
        if v: lines.append((f'+ {k}' + (' + loskosten' if k == 'afhandeling' else ''), v))
    lines.append(('= KOSTPRIJS (franco koelhuis NL)', kostprijs))
    if o.marge is not None or o.marge_kg is not None:
        lines.append((f'+ marge ({mtxt})', marge))
        lines.append(('= VERKOOPPRIJS', verkoop))
    for t, v in lines: print(f'{t:<36}{v:>10.3f}')
    print('-' * 52)
    nl = lambda x: f'{x:,.0f}'.replace(',', '.')
    vk = lambda x: f', verkoop {nl(x)} EUR' if marge else ''
    print(f'Per ton: kostprijs {nl(kostprijs*1000)} EUR' + vk(verkoop*1000))
    print(f'Per container ({nl(o.netto)} kg netto): kostprijs {nl(kostprijs*o.netto)} EUR' + vk(verkoop*o.netto))
    print('Invoerrecht: ' + bron)
    for n in notes: print(n)
    if regel:
        # andere herkomst: wat scheelt het als dezelfde vis uit een land met lager recht komt?
        alt = {}
        for k, v in regel.items():
            r = pct(v)
            if r is None or r >= recht: continue
            if k.startswith('pref_'): naam = k[5:]
            elif k == 'GSP+_en_EBA': naam = 'GSP+/EBA-landen'
            elif k == 'SAP_westelijke_Balkan_e.a.': naam = 'westelijke Balkan (SAP)'
            else: continue
            alt.setdefault(r, []).append(naam)
        if alt:
            print('Andere herkomst (oorsprongsbewijs nodig):')
            for r in sorted(alt):
                kp = cif_eur * (1 + r / 100) + kosten
                print(f'  {r:g}% recht: {kp:.3f} EUR/kg (-{kostprijs - kp:.3f}), o.a. {", ".join(sorted(alt[r]))}')
    if o.koers and val == 'USD':
        # koersrisico: herbereken met een slechtere koers (alleen het USD-deel verandert)
        usd_deel = cif  # prijs + vracht + verzekering in USD
        print('Koersrisico (kostprijs EUR/kg):', '  '.join(
            f'koers {o.koers - d:.4f}: {usd_deel / (o.koers - d) * (1 + recht / 100) + kosten:.3f} (+{usd_deel / (o.koers - d) * (1 + recht / 100) + kosten - kostprijs:.3f})'
            for d in KOERSRISICO))
    if basis == 'FOB' and o.vracht is None:
        dagen = (datetime.date.today() - datetime.date.fromisoformat(STD_VRACHT_DATUM)).days
        if o.containervracht == STD_VRACHT and dagen > VRACHT_MAX_DAGEN:
            print(f'VRAAG CORNELIS: standaardvracht {STD_VRACHT:g} USD is {dagen} dagen oud. Wat is de actuele reefervracht China -> RTM/ANR/HAM?')
    print('Btw niet meegenomen (bij invoer meestal verlegd met art. 23-vergunning).')
    if o.bewaar:
        pad = historie_pad(o.historie_csv); nieuw = not os.path.exists(pad)
        with open(pad, 'a', newline='', encoding='utf-8') as f:
            wr = csv.DictWriter(f, HISTORIE_VELDEN)
            if nieuw: wr.writeheader()
            wr.writerow({'datum': datetime.date.today().isoformat(),
                         'product': o.product or (regel['omschrijving'] if regel else ''),
                         'latijn': o.latijn or (regel['latijnse_namen'] if regel else ''),
                         'leverancier': o.leverancier, 'land': land, 'code': regel['opgemaakt'] if regel else '',
                         'prijs': o.prijs, 'valuta': val, 'per': o.per, 'basis': basis,
                         'marktkoers': markt or '', 'rekenkoers': o.koers or '',
                         'vracht_container': o.containervracht if basis == 'FOB' and o.vracht is None else '',
                         'vracht_datum': STD_VRACHT_DATUM if basis == 'FOB' and o.containervracht == STD_VRACHT else '',
                         'afhandeling_container': o.afhandeling_container, 'netto_kg': o.netto,
                         'recht_pct': f'{recht:g}', 'cif_eur_kg': f'{cif_eur:.3f}', 'kostprijs_eur_kg': f'{kostprijs:.3f}',
                         'notitie': o.notitie})
        print('Bewaard in', pad)

if __name__ == '__main__':
    main()
