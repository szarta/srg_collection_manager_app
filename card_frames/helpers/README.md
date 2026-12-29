# Card picture helpers

Scripts for redrawing get-diced card pictures in our frame (`../draw_card.py`)
and installing them. Work files live outside the repos, in `SRG_WORK`
(default `~/data/srg_card_work`): the Facebook cache copy (`fb/` and its
`index.json`), store pages, and one folder per batch. `GET_DICED` points at the
get-diced checkout (default `~/data/srg_card_search_website`).

| Script | Does | Venv |
|---|---|---|
| `bigger_source.py BATCH uuid…` | larger of our picture and the SRG store's; writes `BATCH/args.txt` | get-diced's |
| `redraw.py BATCH uuid=SRC[:alt][:scan][:std]…` | redraw in our frame: `BATCH/out/<uuid>.png` and a side-by-side `.jpg` | Pillow + numpy |
| `sheets.py BATCH uuid…` | four side-by-sides a sheet, for review | Pillow |
| `install.py BATCH pic.png=uuid…` | install into get-diced's images (all sizes), old files kept in `BATCH/old/` | get-diced's |
| `listnum.py N` | Facebook cache matches for main deck #N | get-diced's |
| `pair.py OUT "cachefile=Card Name"…` | cache copy beside ours | Pillow |
| `crossref.py N` | main deck #N against srgpc.net and the SRG store: bad/missing links, name, text and credit differences → `WORK/xref/NN.json` | get-diced's |

A batch: `bigger_source.py` (or name cache files / scans yourself),
`redraw.py`, `sheets.py`, look at every sheet, `install.py`, then get-diced's
`invoke validate`, `invoke build --skip-spa`, `invoke check` and the
`invoke deploy` dry run. Full-art cards keep their picture: install the
picture itself, not a redraw.
