# mailearn

Personal maimai DX progression analysis. The goal is to find out *where* accuracy is lost (by note type, difficulty and chart) and what to practise next.

## 1. Collect plays from maimai DX NET

DX NET only keeps your most recent plays, so run the collector after each arcade session.

1. `node collector/build_bookmarklet.mjs`. This writes `dist/bookmarklet.txt`.
2. Create a browser bookmark and paste the contents of that file as its URL.
3. Log in to maimai DX NET (maimaidx.jp or maimaidx-eng.com), open any page there, and click the bookmark.
   On mobile Chrome, type the bookmark's name in the address bar and tap it.
4. A `mailearn-plays-*.json` file downloads. Move it into `exports/`.

Each run fetches only plays newer than the last successful export. To re-export everything, run
`localStorage.removeItem("mailearn:lastPlayKey")` in the browser console on DX NET.

## 2. Import and analyse

```sh
python3 ingest.py import exports/*.json
python3 ingest.py summary
```

Each play is checked on import:
- the DX score recomputed from the judgment table must match the page
- the note total must equal both the DX score max ÷ 3 and the combo total
- the break loss must fall inside the range its judgment counts allow

Any failure is printed. It usually means the page layout changed.

Unofficial, for personal use. Not affiliated with SEGA. Keep the request rate low.
