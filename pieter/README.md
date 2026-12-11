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

Standaardwaarden (Cornelis, dec 2026; aan te passen bovenin `pieter.py` of per keer met een optie):
zeevracht 4600 USD per container, afhandeling + loskosten 3700 EUR per container, 22.500 kg netto per container.
Voor de veiligheid rekent Pieter met een koers die 0,010 nadeliger is dan de marktkoers (1,102 wordt 1,092). De marktkoers EUR/USD komt van IEX.nl (https://www.iex.nl/Valuta-Koers/190143785/EUR-USD.aspx).

Voorbeeld:

```
python3 -I pieter/pieter.py 3200 --per ton --basis FOB --valuta USD --koers 1.0787 --code 0304 72 00 --land CN
```

Pieter toont bij elke berekening ook:
- **Koersrisico**: de kostprijs als de koers 2 of 3 cent slechter uitvalt dan de rekenkoers.
- **Andere herkomst**: de kostprijs als dezelfde vis uit een land met lager recht komt (met de landen).
- **Vrachtcheck**: is de standaardvracht ouder dan 30 dagen, dan vraagt Pieter naar de actuele reefervracht China -> Rotterdam/Antwerpen/Hamburg (ongeveer gelijk). Pas daarna `STD_VRACHT` en `STD_VRACHT_DATUM` aan.

Prijshistorie: met `--bewaar --product "..." --latijn "..." --leverancier "..."` komt de berekening in `prijshistorie.csv`; met `--historie zonnevis` zie je eerdere berekeningen. In het project staat de historie in `/mnt/project-files/database/pieter/prijshistorie.csv`.

Alle opties: `python3 -I pieter/pieter.py --help`. Btw is niet meegerekend.
