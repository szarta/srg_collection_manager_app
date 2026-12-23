# Card rendering: store the art, draw the frame

Idea (2026-12-18): for main deck cards with the standard frame, store only the
art window and have the app draw the frame, text and overlays from card data.
Full-art cards keep a whole image.

## Expected savings

Measured on samples of get-diced's mobile images (450x614 WebP, 346 MB total;
main deck cards are 272 MB of that, about 50 KB each):

| Option | Size vs. today |
|---|---|
| Whole image, WebP quality 60 | 86% |
| Whole image, WebP quality 45 | 72% |
| Art window only, WebP quality 80 | 50% |
| Art window only, WebP quality 45 | 29% |

Classifying every main deck image on 2026-12-19 found 4,145 framed cards, 76 of
which stay whole images (below). Their mobile images take 192 MB; art-only at quality 45 takes
about 38 MB, at up to 700 px wide instead of today's 450 px cards (300-card
sample, 9.4 KB each). With every other image at quality 45, all mobile images
go from 331 MB to roughly 140 MB.

Before committing to quality 45, compare crops at 45, 60 and the current
quality, viewed full screen.

## What the app needs to draw a standard frame

- Frame by attack type (Strike, Grapple, Submission), art window size
  (below), logo on Finishes (`logos` in get-diced's `cards.yaml`)
- Name, play order, attack type, card text (keywords colored:
  POWER, STRIKE, GRAPPLE, SUBMISSION), card number
- Stop sign overlay (`is_stop`), spotlight overlay (`spotlight`)
- Copyright line, stored verbatim (includes year and illustrator)

Source images need registration before cropping: many are angled photos or
watermarked srgpc.net copies. Clean scans are the place to prototype.

New fields and art crops must be served alongside the existing sync files; the
get-diced mobile sync contract (`docs/mobile-sync-contract.md` there) is frozen.

No set claim: the drawn card leaves out set codes and collector numbers
(e.g. `GP325A1`, `195/216`), even where the printed card has them.

### Copyright belongs to the art

Attribute each art correctly: if Big Body Block has three alternate arts, each
shows its own illustrator. Alternate arts are their own cards with their own
`db_uuid` (get-diced `docs/decisions/0009-alternate-arts-are-cards.md`), so one
copyright line per uuid is one per art.

The only copyright facts we have are the lines printed on the images we hold.
So the line is a property of the stored image: read it off that image, verbatim,
and replace it whenever the image is replaced. It makes no claim about other
printings of the card. Where our image's line is cut off, watermarked or too
small to read, leave it empty and report it; never fill it from another
printing or a guess.

### Credits per art: `credits_ocr/results.csv`

Year and artist for every standard-frame card, keyed by `db_uuid`. The
`source` column says where each came from: typed by Brandon, checked by
Brandon on a review page (or told in chat), read by OCR with every reading
agreeing, or two independent checks agreeing. The one exception to "read it
off this image" is Depths Of Hades, whose picture has no line: Brandon gave
it the credit of its two sister finishes.

How it was made, to rerun on new cards:

1. `crops.py` cuts the copyright line from each card three ways (colour,
   watermark faded, tight); `read_lines.py`/`run_all.sh` read them with
   LightOnOCR-3 on a GPU node (the readings, `reads/*.jsonl`, are kept out of
   git: about 45 MB).
2. `combine.py` decides which readings are sure; `year_digits.py` and
   `artist_names.py` are second opinions trained on the settled cards
   (99% of held-out years and artists right).
3. `settle.py OUTDIR CROPS answers/*.csv` merges everything, writes
   `results.csv` and a review page (`review.html`) with only what is open.
   Brandon's answers are never overwritten; a later round's answer wins.

Lessons: a reading of 2010 has always been a blurred 2018 or 2019 (the
earliest year is 2014); the digit check can confuse 8 and 9 on blurred lines;
a logo with exactly three finishes shares artist and year 96% of the time;
the artist list is short (42 names), and a few cards print a name misspelled
("Kolesnick", "Denoiya"), which we file under the usual spelling.

## Frames and art windows

`card_frames/` holds the exported layers, all 828x1185 with the printed area at
(35, 39), and the scripts, in the order they run:

1. `export_frames.py` makes the layers from the GIMP templates.
2. `classify_layouts.py` finds which images have the standard frame and where
   the printed area sits in each one. A score of 0.5 or more is a framed card.
3. `measure_windows.py` finds each card's art window by its pale border, and
   prints the cards to check by eye.
4. `draw_card.py` draws cards: the reference for the app's renderer.

`layouts.json` holds the results per uuid: closest layout, score, printed-area
box in the fullsize image, all scores, art window. `load()` in `draw_card.py`
returns the cards to draw.

The name bar and rules box never move. The art window does, so use the stored
window of each card (x0, y0, x1, y1 inside the 761x1111 printed area), not its
layout letter. Most cards have one of these:

| Layout | Window |
|---|---|
| A, standard | 38, 198, 715, 603 |
| B, tall | 19, 154, 734, 632 |
| C, extra tall | 19, 143, 738, 682 |

About 1 in 20 has its own size (the Drumstick and Microphone cards, for
example). No size needs its own template: cut the hole in the same frame and
resize `art_border`. The 2014 and 2016 cards have a cracked frame texture; they
are drawn with the current one.

### Cards kept as whole images

`whole_image.json` lists framed cards that are not drawn, with the reason:

- a different frame (Wrestling Revolver barbed wire, Gen Con comic, gold borders)
- art that goes past the window
- an event or partner stamp printed on the frame

When a card's image is replaced, rerun steps 2 and 3 for it and look at it again.

### Rules text follows the print: `text_lines.json`, `text_layout.json`

Lines of rules text are game data (Wall Of Text and Simple Chuck count them), so a drawn
card prints exactly the printed number of lines. `card_frames/measure_lines.py` writes:

- `text_lines.json`: lines per card. get-diced's `text_lines_count` wins, then
  `read_by_eye.json` (cards whose measurement looked irregular, read off the card), then
  the measurement (499 of 501 typed counts agree with it).
- `text_layout.json`: where each printed line sits and how wide it is. `draw_rules()`
  picks the line breaks whose widths best match (the font's widths match the print's to
  within 1%) and puts each line at its printed height, paragraph gaps included.
  Where a Stop sign, the box edge or srgpc's watermark hides one end of a line, its width
  is twice the other end's distance from the card's centre (lines are centred within a
  few pixels); low in the box, where the watermark can reach both ends, it stays unknown.

How the breaks are chosen (Brandon's review of the #1s, 2026-12-23):

- A line may be as wide as the print's widest line. When the print's breaks don't fit our
  font, the text goes up to 2 points smaller with the same breaks, rather than other breaks.
- Our data has line breaks the print doesn't ("…discard pile.\nYour opponent…"). A
  sentence may run on past one when the print's widths call for it; stat lines
  ("+2 TO POWER") always stand alone.
- An unmeasured line prefers to end at a sentence ("STOP ANY LEAD GRAPPLE." on its own).
- A line with a Stop or spotlight icon is moved down for the icon only when its measured
  top sits above the line spacing (the icon's top was measured, not the text's).

Without a layout the text is wrapped to the line count, centred on y 871, lines 39.5 apart
(38.2 for 7 lines; 8 lines use cap 30, 33 apart). Words inside quotes, such as a card name,
are never coloured as keywords.

### srgpc's watermark in the logo corner

About 91% of our images carry srgpc's translucent SRG mark: frame × 0.563 + (111, 109, 30).
`corner_logo()` counts a pixel as background when the frame explains it with or without
the mark; right of x 172, where the mark's letters start and few logos reach, it is
stricter. Pieces under 9 rows high are dropped, and nothing is cut from the printed
copyright line's rows. Only 58 of 695 logo ids have a clean (unwatermarked) card, so one
shared cut per logo has to wait for clean scans.

### Symbols in rules text

Cards print a small Stop sign or spotlight in the text for the noun, and the
word for the verb. `symbols()` in `draw_card.py` has the rule:

- "has a Stop in play", "each Stop", "2 Stops": sign, then any "S"
- "Stop any Strike", "when you stop a card", "played as a Stop": the word
- "Spotlight": always the symbol

A few older cards print the word for the noun too. They are drawn with the sign.

### Skill badges and logos

Plain 8+ skill cards use the shared files in `badges/`. Other bottom-left marks
are cut out of the card image by `corner_logo()`.

## Open

- Cards that print logos or gimmick icons inside the rules text are kept whole
  (`whole_image.json`).
- Dark logos (about 15 cards, such as Rerouting and Sedation Medication) don't
  cut out. A competitor's logo is the same on all of their cards, so use one
  shared file per id in `cards/logos.yaml` instead of cutting each card.
- NJPW cards have a second emblem bottom right and their own copyright line
  (Sudden Death, CRII). Find them all, then draw or keep whole.
- 16+ cards print "TAG TEAM" by the badge; not drawn yet.
- Three very long names shrink below the usual size.

## Fonts

Closest open (Google Fonts, OFL) matches to the printed card fonts:

| Text | Font |
|---|---|
| Name, play order/attack type, rules text, card number | Saira ExtraCondensed ExtraBold |
| Copyright and illustrator line | Smooch Sans ExtraBold (700 also close) |

Notes:

- The capitals are squared-off (boxy C, D, S, O; plain pointed W). Saira
  ExtraCondensed has the same shapes and is within 2% of the printed width.
  Big Shoulders Display Black and Anton scored well on blurry scans but have
  the wrong W and rounder letters on a sharp one.
- Smooch Sans prints slightly tighter than the card; add a little letter
  spacing. The 2017 and 2024 copyright lines use the same face.
- Keyword colors and curly quotes were not checked.

Reference cards used: Snap Punch (2017, clean 849 px scan), Running Takedown
and Break It Up (small scans, too low-res to separate fonts), Bladder Punch
(2024, sharp phone screenshot).

### Method, to rerun

1. Mask white text (min RGB > ~190) in a line's box; crop to the ink.
2. Split the line into words at its widest column gaps.
3. For each candidate font and weight, render each word, scale to the
   printed word's height, then score glyph overlap (IoU after stretching to
   the printed box) and width error. Rank by `IoU - 0.6 * |log(width ratio)|`.
4. Confirm the top few by eye: printed line on top, candidates below, white
   on black, all at the same height. Low-res scans (text under ~20 px tall)
   don't separate the candidates; use them only as a check.
