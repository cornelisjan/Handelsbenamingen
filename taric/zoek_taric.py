"""Zoek goederencodes bevroren vis (TARIC, tarief.douane.nl, peildatum 11-12-2026). Gebruik:
  python3 -I zoek_taric.py 0303 89            # op (begin van) code
  python3 -I zoek_taric.py "Sparus aurata"    # op Latijnse naam
  python3 -I zoek_taric.py goudbrasem          # op woord in de omschrijving
  python3 -I zoek_taric.py kabeljauw --land NO # toon ook preferentieel recht voor land NO
  python3 -I zoek_taric.py zalm --kort         # alleen code + omschrijving
Bron: taric-vis-bevroren.csv (zelfde map)."""
import csv,sys,os,unicodedata
def n(s): return ''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c)).lower()
args=sys.argv[1:]; land=None
if '--land' in args: i=args.index('--land'); land=args[i+1].upper(); del args[i:i+2]
kort='--kort' in args; args=[a for a in args if not a.startswith('--')]
if not args: print(__doc__); sys.exit()
q=' '.join(args); qc=q.replace(' ','').replace('.','')
rows=list(csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'taric-vis-bevroren.csv'),encoding='utf-8')))
if qc.isdigit(): hit=[r for r in rows if r['goederencode'].startswith(qc)]
else:
    w=n(q).split()
    hit=[r for r in rows if all(x in n(r['volledige_omschrijving']+' '+r['latijnse_namen']) for x in w)]
print(f'{len(hit)} code(s) voor "{q}"')
for r in hit:
    print(f"\n{r['opgemaakt']}  (GN {r['gn_code_8']})  {r['soort_product']}\n  {r['volledige_omschrijving']}")
    if kort: continue
    if r['latijnse_namen']: print('  Latijn:',r['latijnse_namen']+('' if r['latijn_op_eigen_regel']=='ja' else '  (restgroep: namen van bovenliggende groep)'))
    s='  Recht derde landen: '+r['recht_derde_landen']
    if r['recht_bijzondere_bestemming']: s+=' | bijz. bestemming: '+r['recht_bijzondere_bestemming']
    s+=' | EER (NO/IS): '+r['EER_NO_IS_LI']
    if land: s+=f" | {land}: "+r.get('pref_'+land,'(land niet in lijst)')
    print(s)
    eis=[k for k,v in [('IUU-vangstcertificaat',r['vangstcertificaat_IUU']),('CITES',r['CITES']),('beperking vrij verkeer',r['beperking_vrij_verkeer'])] if v=='ja']
    if eis: print('  Documenten:',', '.join(eis))
    if r['contingenten']: print('  Contingenten:',r['contingenten'])
