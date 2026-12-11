# Pieter: prijscalculator bevroren vis

Pieter rekent een FOB-, CFR- of CIF-prijs om naar een kostprijs (franco koelhuis NL) en eventueel een verkoopprijs, in EUR per kg, per ton en per container. Het invoerrecht komt uit de TARIC-database van Klaas (`taric/taric-vis-bevroren.csv`).

Rekenschema:

```
FOB (valuta)  + zeevracht                      = CFR
CFR           + verzekering (optioneel)        = CIF = douanewaarde
CIF in EUR    (gedeeld door de koers)
              + invoerrecht (% van CIF in EUR; preferentie als het land die heeft)
              + afhandeling + loskosten (+ inklaring, transport, opslag, overig)
              = KOSTPRIJS
              + marge (% of EUR/kg)            = VERKOOPPRIJS
```

Voorbeeld:

```
python3 -I pieter/pieter.py 3200 --per ton --basis FOB --valuta USD --koers 1.08 \
   --code 0304 72 00 --land CN --containervracht 4500 --netto 24000 --afhandeling-container 1400
```

Alle opties: `python3 -I pieter/pieter.py --help`. Btw is niet meegerekend.
