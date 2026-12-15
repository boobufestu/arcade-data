# arcade-data

Song lists + jackets for the home arcade site's bounty board (JP versions).
maimai covers stay in `boobufestu/maimaicovers`.

| Game | Source | Jackets |
|---|---|---|
| CHUNITHM, O.N.G.E.K.I. | [arcade-songs](https://arcade-songs.zetaraku.dev) (updates itself daily) | one per song |
| SOUND VOLTEX | [SDVX INDEX](https://sdvxindex.com) | one per chart (INF/GRV/HVN/VVD/XCD/MXM art) |

Built by GitHub Actions and served with GitHub Pages:

- `data/<game>.json` → `https://boobufestu.github.io/arcade-data/data/<game>.json`
- `jackets/<game>/<img>.jpg` → `https://boobufestu.github.io/arcade-data/jackets/<game>/<img>.jpg`

## Setup (once)

1. Create the **public** repo `boobufestu/arcade-data` and push these files.
2. **Settings → Pages**: Source "Deploy from a branch", branch `main`, folder `/ (root)`.
3. **Settings → Actions → General → Workflow permissions**: "Read and write permissions".
4. **Actions → Update song lists and jackets → Run workflow**. The first run downloads every jacket (about 15–25 min); later runs only fetch new ones.

## Keeping SDVX up to date

`sources/sdvx-songs.json` is a snapshot of SDVX INDEX's list (songs up to 2026-12-03). New SDVX songs won't appear until it's refreshed. Either:

- **Automatic:** open sdvxindex.com, press F12 → Network → filter `json`, reload, and find the request that returns the song list. Put that URL in `SDVX_SONGS` in `.github/workflows/build.yml`.
- **By hand:** replace `sources/sdvx-songs.json` with a newer copy (same format: a list of `{songid, title, artist, ascii, genres, difficulties: [{type, level, jacketArtPath}]}`).

SDVX INDEX is a fan site: jackets are downloaded once and kept here, and the script pauses between downloads. It would be polite to ask its owner (@sdvxindex on X) before running it.

Run locally: `pip install pillow && python scripts/build.py sdvx`
