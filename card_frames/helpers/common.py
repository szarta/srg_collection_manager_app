"""Shared locations for the card picture helpers.

SRG_WORK   work folder outside any repo: fb/ (the Facebook cache copy),
           index.json (its card index), batch folders. Default ~/data/srg_card_work.
GET_DICED  the get-diced checkout. Default ~/data/srg_card_search_website.
"""
import json
import os
from pathlib import Path

WORK = Path(os.environ.get("SRG_WORK", "~/data/srg_card_work")).expanduser()
GET_DICED = Path(os.environ.get("GET_DICED", "~/data/srg_card_search_website")).expanduser()
CARDS = GET_DICED / "cards"
FRAMES = Path(__file__).resolve().parent.parent  # card_frames/


def ours(u: str, size: str = "fullsize") -> Path:
    return CARDS / "images" / size / u[:2] / f"{u}.webp"


def load_cards() -> list[dict]:
    import yaml

    return yaml.load(open(CARDS / "cards.yaml"), yaml.CSafeLoader)


def cache_index() -> dict:
    """{file: {box, uuid, how, s1, ...}} for the Facebook cache copy in WORK/fb."""
    p = WORK / "index.json"
    if not p.exists():
        raise SystemExit(f"no cache index at {p}: copy the cache to {WORK}/fb and its index.json first")
    return {r["file"]: r for r in json.load(open(p))}
