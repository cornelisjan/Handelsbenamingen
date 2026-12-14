# Etiket: labeltekst in alle EU-talen (Kees)

`labeltekst.py` bouwt de verplichte vermeldingen voor een etiket van bevroren vis op, per taal van de
landen van verkoop, uit de officiele EU-teksten in deze repo.

```
python3 -I labeltekst.py "Oncorhynchus gorbuscha" --methode gevangen --gebied 67 --vistuig PS \
    --landen DE,IT,SI,HU,HR,IE --thd 31.12.2028 --ingevroren 14.08.2026 --netto "4 kg" \
    --water 19 --exploitant toto --erkenning "CN 3700/02D83" --lot L2612
python3 -I labeltekst.py "Penaeus vannamei" --methode gekweekt --herkomst Ecuador --landen EU --json
```

Opties: `--methode gevangen|zoetwater|gekweekt`, `--gebied` (FAO, bv. `67`, `27 IV b`), `--vistuig` (code
bijlage III, bv. `PS`, `OTB`), `--herkomst` (land van kweek), `--landen` (`NL,BE` of `EU`), `--talen`,
`--thd` (`dd.mm.jjjj` geeft "ten minste houdbaar tot", `mm.jjjj` geeft "tot einde"), `--ingevroren`
(dag, maand, jaar), `--ontdooid`, `--netto`, `--glazuur`, `--water` (procent toegevoegd water),
`--exploitant bv|seabound|toto|ltd`, `--erkenning`, `--lot`, `--json`.

Exit: 0 goed, 1 voor een of meer landen geen handelsbenaming op de EU-lijst, 2 ongeldige invoer.

## Bronnen
- `vaste-zinnen.csv`: 24 talen x 7 vaste zinnen, letterlijk uit EUR-Lex (opgehaald 14-12-2026):
  - Verordening (EU) 1169/2011 (CELEX 32011R1169): bijlage X punt 1 b (ten minste houdbaar tot / tot einde),
    punt 2 b (te gebruiken tot), bijlage III punt 6 + bijlage X punt 3 (ingevroren op).
  - Verordening (EU) 1379/2013 (geconsolideerd 27-11-2024) art 35 lid 1 b: gevangen / in zoet water gevangen / gekweekt.
- "ontdooid" (1169/2011 bijlage VI deel A punt 2) staat in het script; ET, HR, HU, LT en LV nog niet
  geverifieerd en komen als `[vertaal: ontdooid]`.
- Handelsbenamingen: `../handelsbenamingen.csv` + `../eigen_toevoegingen.csv` (alleen landelijke namen,
  regionale namen niet). Vistuig en gebieden: `../vangst/`.

## Wat het script niet doet
Teksten zonder vaste EU-formulering (bewaaradvies, bereiding, "met toegevoegd water", gebiedsnamen in
andere talen dan Engels, presentatievorm) komen als `[vertaal: ...]`. Die vertaalt Kees en markeert ze als
vertaling. Ingredienten, allergenen en voedingswaarde controleert Kees los.

Tests: `python3 -I test_labeltekst.py`.
