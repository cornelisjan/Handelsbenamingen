# Erkende visbedrijven buiten de EU

Bron: EU-lijst TRACES NT, sectie "Fishery products" (FFP), opgehaald 14-12-2026.
Landen: CN, VN, TR, IN, BD, CL, EC (3.566 bedrijven). Andere landen kunnen erbij.

```
python3 -I erkenning.py "CN 3700/02D83"
python3 -I erkenning.py "agromey" --naam
```

## Bijwerken of landen toevoegen
De publieke lijst staat op https://webgate.ec.europa.eu/tracesnt/directory/listing/establishment/publication/index#!/search
(Land kiezen, Voedsel, Fishery products, View; daar ook Download Excel).
JSON per land (max 1000 per pagina, offset ophogen):
`https://webgate.ec.europa.eu/tracesnt/directory/listing/establishment/publication/establishments/<LAND>/FFP?max=1000&offset=0&sort=name.value`
Vanuit de cloud is webgate.ec.europa.eu geblokkeerd; ophalen via de browser op de pc van Cornelis (fetch in de pagina).
Kolommen: land, erkenningsnummer, naam, plaats, regio, activiteit (PP, ZV, CS, ...), opmerking, laatst_gewijzigd.
