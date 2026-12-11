# Douanetarief bevroren vis (TARIC)

Goederencodes voor bevroren vis uit het Gebruikstarief van de Douane (tarief.douane.nl), invoer, peildatum 11 december 2026.

- Bereik: post 0303 (hele vis, bevroren) en 0304 61 t/m 0304 99 (bevroren filets en ander bevroren visvlees). 291 aangeefbare codes.
- `taric-vis-bevroren.csv`: per 10-cijferige code de volledige omschrijving, Latijnse namen, recht derde landen, bijzondere bestemming, contingenten, benodigde documenten (IUU-vangstcertificaat, CITES, beperking vrij verkeer) en preferentiële rechten (EER en 20 landen).
- `taric-vis-bevroren.xlsx`: dezelfde data met een tab "Over" met uitleg per kolom.
- `zoek_taric.py`: zoeken op code, Latijnse naam of woord, bijv. `python3 -I zoek_taric.py "Sparus aurata" --land TR`.

Invoerrechten gelden alleen bij invoer van buiten de EU. Controleer bij een echte aangifte altijd tarief.douane.nl op de dag zelf.
