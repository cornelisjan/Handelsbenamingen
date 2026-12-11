# Handelsbenamingen van vis (EU)

Officiële handelsbenamingen van visserij- en aquacultuurproducten per Latijnse naam, lidstaat en taal.

- `handelsbenamingen.csv` — één regel per combinatie. Kolommen: `latijnse_naam`, `niveau` (soort/geslacht/familie…), `land` (ISO-code), `taal`, `regio` (ES/PT), `handelsbenaming`, `via_groep` (naam geldt via geslacht/familie), `op_lijst_als` (synoniem zoals op de lijst).
- `eigen_toevoegingen.csv` — eigen namen die NIET op de EU-lijst staan (bijv. bevestigd door een klant). Zelfde kolommen plus `toelichting`. `zoek.py` toont ze met de markering "EIGEN TOEVOEGING". Bij het verversen van de EU-data blijft dit bestand staan.
- `zoek.py` — opzoeken: `python3 -I zoek.py "Salmo salar" --land NL,BE` of `python3 -I zoek.py zalm --com`.

Bron: Europese Commissie, https://fish-commercial-names.ec.europa.eu/fish-names/home_nl (nationale lijsten van 27 lidstaten, 33 lijsten).
Opgehaald: 2026-12-11. Controleer bij twijfel de actuele lijst op de site.
