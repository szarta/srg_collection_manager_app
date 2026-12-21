#!/usr/bin/env python3
"""Side by side: each card's image (left) and the card drawn from its art and data (right).

    compare.py OUTDIR [--sample N] [--seed S] ["Card Name" ...]

Writes OUTDIR/compare.html and OUTDIR/img/. Named cards come first, then a random sample
spread over attack type, layout and year. Each pair can be marked OK or flagged with a
note; "Download my notes" saves compare_notes.csv (db_uuid, name, status, note).
"""
import argparse, collections, csv, html, json, os, random
from multiprocessing import Pool
import draw_card as d

W = 560                                   # shown width of each card


def pick(cards, names, n, seed):
    by = {c["name"]: c for c in cards}
    chosen = [by[x] for x in names]
    groups = collections.defaultdict(list)
    for c in cards:
        if c not in chosen:
            groups[c["atk_type"], c.get("art_year")].append(c)
    rng = random.Random(seed)
    for g in groups.values():
        rng.shuffle(g)
    keys = sorted(groups, key=str)
    while len(chosen) < len(names) + n and any(groups.values()):
        for k in keys:                     # round robin so every group shows up
            if groups[k] and len(chosen) < len(names) + n:
                chosen.append(groups[k].pop())
    return chosen


def one(a):
    c, layout, out = a
    o, m, info = d.draw(c, layout, d.credit_of(c), lines=d.text_lines().get(c["db_uuid"]), printed=d.text_layout().get(c["db_uuid"]))
    h = round(W * 1185 / 828)
    for tag, im in (("orig", o), ("drawn", m)):
        im.resize((W, h), d.Image.LANCZOS).save(f"{out}img/{c['db_uuid']}_{tag}.webp", quality=82)
    return c["db_uuid"], info


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Drawn cards vs printed</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{color-scheme:dark}body{margin:0;background:#15171b;color:#eceef1;font:16px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:#1d2026;border-bottom:1px solid #3a3f49;padding:10px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
h1{font-size:18px;margin:0}main{max-width:1200px;margin:0 auto;padding:16px 20px 120px}p{color:#b9bec8}
.pair{border:1px solid #363b45;border-radius:8px;padding:10px;margin:0 0 16px;background:#1b1e23}
.cards{display:flex;gap:10px}.cards figure{margin:0;flex:1 1 0;max-width:%(w)dpx}.cards img{display:block;width:100%%;height:auto}
.was{margin:8px 0 0;color:#eceef1;font-size:14px}figcaption{font-size:13px;color:#b9bec8;margin-top:4px}
.f{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:8px}.n{font-weight:600}
button,input{font:inherit;color:inherit;background:#2a2e36;border:1px solid #565d6b;border-radius:6px;padding:6px 10px}
button{cursor:pointer}button:hover{background:#383d48}:focus-visible{outline:3px solid #fff;outline-offset:1px}
input.note{flex:1;min-width:260px}.pair.ok{opacity:.55}.pair.ok .ok::before,.pair.flag .fl::before{content:"✓ "}
.pair.flag{border:3px solid #fff}.wide{margin-left:auto}label{display:flex;gap:6px;align-items:center}
</style>
<header><h1>Drawn cards vs printed</h1><span id="ct"></span><label><input type="checkbox" id="hide"> Hide marked</label>
<button id="save" class="wide">Download my notes</button></header>
<main><p>Left: the card image we hold. Right: drawn from the art window, the card's data and its credit.
Mark each pair OK, or Flag it and say what looks wrong. Notes are kept in this browser.</p><div id="m"></div></main>
<script>
const D=/*DATA*/null,K="srg-compare-v2";let S={};try{S=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
const $=(t,p={},...c)=>{const e=Object.assign(document.createElement(t),p);e.append(...c);return e};
const m=document.getElementById("m"),ct=document.getElementById("ct"),hide=document.getElementById("hide"),rows=[];
const keep=()=>{try{localStorage.setItem(K,JSON.stringify(S))}catch(e){}ct.textContent=rows.filter(r=>S[r.id]&&S[r.id].st).length+" of "+rows.length+" marked"};
D.forEach(r=>{const s=S[r.id]||{};const note=$("input",{className:"note",value:s.note||"",placeholder:"what looks wrong?",ariaLabel:"Note for "+r.name});
 const el=$("div",{className:"pair"},$("div",{className:"cards"},
  $("figure",{},$("img",{src:"img/"+r.id+"_orig.webp",loading:"lazy",alt:r.name+", printed"}),$("figcaption",{textContent:"Printed"})),
  $("figure",{},$("img",{src:"img/"+r.id+"_drawn.webp",loading:"lazy",alt:r.name+", drawn"}),$("figcaption",{textContent:"Drawn ("+r.facts+")"}))),
  r.was?$("p",{className:"was",textContent:r.was}):"",
  $("div",{className:"f"},$("span",{className:"n",textContent:r.name}),
  $("button",{className:"ok",textContent:"OK",onclick:()=>mark("ok")}),$("button",{className:"fl",textContent:"Flag",onclick:()=>{mark("flag");note.focus()}}),
  $("button",{textContent:"Undo",onclick:()=>{delete S[r.id];paint();keep()}}),note));
 const mark=st=>{S[r.id]={st,note:note.value.trim()};paint();keep()};
 const paint=()=>{const st=(S[r.id]||{}).st;el.classList.toggle("ok",st=="ok");el.classList.toggle("flag",st=="flag");el.hidden=hide.checked&&!!st};
 note.addEventListener("input",()=>{S[r.id]=Object.assign({st:(S[r.id]||{}).st||"flag"},{note:note.value.trim()});paint();keep()});
 r.paint=paint;rows.push(r);paint();m.append(el)});
hide.onchange=()=>rows.forEach(r=>r.paint());keep();
document.getElementById("save").onclick=()=>{const q=v=>'"'+String(v??"").replace(/"/g,'""')+'"';const L=["db_uuid,name,status,note"];
 rows.forEach(r=>{const s=S[r.id];if(s&&s.st)L.push([r.id,r.name,s.st,s.note].map(q).join())});
 const a=$("a",{href:URL.createObjectURL(new Blob([L.join("\\n")+"\\n"],{type:"text/csv"})),download:"compare_notes.csv"});document.body.append(a);a.click();a.remove()};
</script></html>
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("names", nargs="*")
    ap.add_argument("--sample", type=int, default=100); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--notes", help="an earlier compare_notes.csv: show those cards, each with its note")
    a = ap.parse_args()
    out = a.out.rstrip("/") + "/"; os.makedirs(out + "img", exist_ok=True)
    cards, lay = d.load()
    before = {r["db_uuid"]: r for r in csv.DictReader(open(a.notes))} if a.notes else {}
    if before:
        by = {c["db_uuid"]: c for c in cards}
        a.names = [by[u]["name"] for u in before if u in by] + a.names; a.sample = 0
    chosen = pick(cards, a.names, a.sample, a.seed)
    with Pool(8) as p:
        info = dict(p.imap(one, [(c, lay[c["db_uuid"]], out) for c in chosen], 4))
    rows = []
    for c in chosen:
        i = info[c["db_uuid"]]
        facts = f"art {i['art_bytes'] // 1024} KB, {'credit' if c.get('art_year') else 'no credit'}"
        was = before.get(c["db_uuid"])
        rows.append(dict(id=c["db_uuid"], name=c["name"], facts=facts,
                         was=f"Last time: {was['status']}" + (f" — {was['note']}" if was["note"] else "") if was else ""))
    page = PAGE % {"w": W}
    open(out + "compare.html", "w").write(page.replace("/*DATA*/null", json.dumps(rows).replace("</", "<\\/")))
    print(len(rows), "pairs ->", out + "compare.html")
