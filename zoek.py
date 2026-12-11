"""Zoek handelsbenamingen. Gebruik:
  python3 -I zoek.py "Salmo salar"            # Latijnse naam (deel mag)
  python3 -I zoek.py zalm --com               # zoek op handelsbenaming
  python3 -I zoek.py "Gadus morhua" --land NL,BE
Bron: handelsbenamingen.csv (EU-lijsten) + eigen_toevoegingen.csv (eigen namen, gemarkeerd), zelfde map."""
import csv,sys,os,unicodedata
def n(s): return ''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c)).lower()
a=[x for x in sys.argv[1:] if not x.startswith('--')]; q=n(' '.join(a))
com='--com' in sys.argv; land=None
if '--land' in sys.argv: land=set(sys.argv[sys.argv.index('--land')+1].upper().split(',')); q=n(' '.join(x for x in a if x.upper().replace(',','') not in {''.join(land)} and set(x.upper().split(','))!=land))
d=os.path.dirname(os.path.abspath(__file__))
rows=list(csv.DictReader(open(os.path.join(d,'handelsbenamingen.csv'),encoding='utf-8')))
e=os.path.join(d,'eigen_toevoegingen.csv')
if os.path.exists(e): rows+=list(csv.DictReader(open(e,encoding='utf-8')))
if com:
    lat={r['latijnse_naam'] for r in rows if q in n(r['handelsbenaming'])}
    hits=[r for r in rows if r['latijnse_naam'] in lat]
else:
    hits=[r for r in rows if q in n(r['latijnse_naam'])]
if land: hits=[r for r in hits if r['land'] in land]
cur=None
for r in sorted(hits,key=lambda r:(r['latijnse_naam'],r['land']!='NL',r['land']!='BE',r['land'],r['taal'],r['via_groep']!='',r['handelsbenaming'])):
    if r['latijnse_naam']!=cur: cur=r['latijnse_naam']; print(f"\n## {cur} ({r['niveau']})")
    extra=' | '.join(x for x in [r['regio'] and 'regio '+r['regio'], r['via_groep'] and 'via '+r['via_groep'], r['op_lijst_als'] and 'op lijst als '+r['op_lijst_als'], r.get('toelichting') and 'EIGEN TOEVOEGING, niet op EU-lijst: '+r['toelichting']] if x)
    print(f"{r['land']} {r['taal']}: {r['handelsbenaming']}" + (f"  [{extra}]" if extra else ''))
if not hits: print('Niets gevonden')
