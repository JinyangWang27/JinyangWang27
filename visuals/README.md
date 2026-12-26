# README visuals

These scripts draw the images in `assets/` that the profile README shows.

```sh
python -m pip install -r visuals/requirements.txt
python visuals/fetch_data.py   # needs the gh CLI, signed in
python visuals/generate.py     # --palette ink (default), azurite or cinnabar
```

`.github/workflows/readme-visuals.yml` runs both every day at about 00:07 in Dubai.

- Repositories to leave out of the contributions graphic: `EXCLUDED` in `fetch_data.py`.
- The lunar date comes from [lunar-lite](https://pypi.org/project/lunar-lite/). The Moon is placed for 8 PM in Dubai.
- Star positions: Yale Bright Star Catalogue, 5th edition. The figure of 翼 is simplified, and 奎 leaves out faint 65 Psc.
- Fonts: subsets of Noto Serif SC, Instrument Sans and Gloock, under the SIL Open Font License (texts in `fonts/`).
