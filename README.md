# LEO Link Budget Toolkit (Streamlit)

Python port of `LEO_Toolkit.xlsx`. Atmospheric losses use ITU-R models via ITU-Rpy; Tsys is built from noise figure + external noise; capacity is derived from the link (Eb/N0 -> ModCod -> eta -> roll-off -> capacity).

## Files
- `app.py` - Streamlit UI
- `linkbudget.py` - geometry and link-budget engine
- `propagation.py` - ITU-R rain / gas / cloud / scintillation through ITU-Rpy
- `modcod.py` - DVB-S2 / DVB-S2X ModCod tables (ETSI EN 302 307-1 Table 13, EN 302 307-2 Table 20a) and capacity selection
- `report.py` - result tables and the single-sheet Excel export
- `simple_model.py` - legacy workbook rules, used only for tests/comparison
- `compare_modes.py` - prints a simple-vs-ITU comparison table
- `test_linkbudget.py`, `test_compare_modes.py` - tests
- `requirements.txt`

## Run locally (Windows PowerShell)
    py -m venv C:\venvs\satkit
    C:\venvs\satkit\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

## Test
    python test_linkbudget.py          # offline, no ITU-Rpy needed
    python test_compare_modes.py       # also runs ITU-Rpy checks if installed
    python compare_modes.py            # simple vs ITU comparison table
    python -m pip install pytest && python -m pytest -q   # optional

## Deploy
Push to GitHub; on https://share.streamlit.io set the main file to `app.py`.

## Excel export
The "Export all results to Excel" button writes every result section (inputs, summary, link budget,
noise, capacity, geometry, ITU-R propagation, elevation sweep) to one worksheet.

## Numerical check (offline)
`modcod.capacity_chain(100, 240e6, 0.2, 1.0, 0.0)`: Rs = 200 Msym/s -> Es/N0 = 16.99 dB -> 64APSK 4/5
(eta 4.735354) -> Rb = 947.07 Mbps -> Eb/N0 = 10.24 dB -> required 10.12 dB -> margin +0.12 dB.
