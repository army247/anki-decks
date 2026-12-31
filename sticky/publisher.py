"""Prepare immutable APKG batches for the Sticky catalog (no network or git writes).

Run in a staging checkout. Publish only after the native importer succeeds;
the caller atomically commits cards.json, catalog.json and the new archive.
"""
import argparse
import hashlib
import html
import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile

import genanki

RAW = "https://raw.githubusercontent.com/army247/anki-decks/main/sticky/decks/"
FIRST_ID = "English-Grammar-Sticky"
FIRST_SHA = "a2d13df159b377ab46f2ab82884f645ee5c43a726486b6fa5a8657ac98d829be"
ID = re.compile(r"en-[0-9]{4,}")
BATCH_ID = re.compile(r"(?:English-Grammar-Sticky|en-[0-9]{4,}-[0-9]{4,})")

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate_cards(cards):
    require(isinstance(cards, list) and bool(cards), "empty or invalid cards")
    seen_ids, seen_fronts = set(), set()
    for row in cards:
        require(isinstance(row, dict) and set(row) == {"card_id", "front", "back", "tags"}, "card schema")
        require(all(isinstance(v, str) and v.strip() for v in row.values()), "blank card field")
        require(ID.fullmatch(row["card_id"]) is not None, "invalid card ID")
        require(row["card_id"] not in seen_ids and row["front"] not in seen_fronts, "duplicate ID or prompt")
        require(not any(ord(c) < 32 and c != "\n" for v in row.values() for c in v), "unsupported control character")
        seen_ids.add(row["card_id"]); seen_fronts.add(row["front"])

def faces(row):
    return [html.escape(row["front"]).replace("\n", "<br>"), html.escape(row["back"]).replace("\n", "<br>"), row["card_id"]]

def guid(row):
    return genanki.guid_for("army247-grammar", row["card_id"])

def verify_archive(path, rows, native=None):
    """Verify exact APKG text/IDs and, with native path, test actual importer."""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)/"batch"
            with zipfile.ZipFile(path) as z:
                require(z.testzip() is None, "ZIP checksum")
                require(set(z.namelist()) == {"collection.anki2", "media"}, "unexpected archive members")
                base.with_suffix(".sqlite").write_bytes(z.read("collection.anki2"))
                base.with_suffix(".media").write_bytes(z.read("media"))
                require(json.loads(z.read("media")) == {}, "unexpected media")
            with sqlite3.connect(base.with_suffix(".sqlite")) as db:
                require(db.execute("pragma integrity_check").fetchone() == ("ok",), "SQLite integrity")
                require(db.execute("select count(*) from cards").fetchone()[0] == len(rows), "card count")
                require(db.execute("select count(distinct nid) from cards").fetchone()[0] == len(rows), "one card per note")
                actual = db.execute("select guid, flds, tags from notes").fetchall()
                expected = {guid(row): ("\x1f".join(faces(row)), set(row["tags"].split())) for row in rows}
                require(len(actual) == len(expected), "note count")
                require({g: (f, set(t.split())) for g,f,t in actual} == expected, "card text, IDs or tags differ")
            if native:
                base.with_suffix(".expected").write_bytes("\x1e".join(row["front"]+"\x1f"+row["back"] for row in rows).encode("utf-8"))
                subprocess.run([str(pathlib.Path(native).resolve()), str(base)], check=True)
    except (zipfile.BadZipFile, sqlite3.Error, OSError, KeyError, subprocess.CalledProcessError) as e:
        raise ValueError(f"invalid package {path.name}: {e}") from e

def entry(batch_id, rows, path):
    return {"id":batch_id, "title":"English Grammar" if batch_id==FIRST_ID else batch_id,
            "author":f"{len(rows)} cards", "url":RAW+path.name,
            "sha256":digest(path), "card_ids":[r["card_id"] for r in rows]}

def seed(cards, original, native=None):
    validate_cards(cards)
    require(len(cards)==56 and [r["card_id"] for r in cards]==[f"en-{n:04}" for n in range(1,57)], "wrong initial cards")
    require(original.name == FIRST_ID+".apkg" and digest(original)==FIRST_SHA, "must retain original bytes and filename")
    verify_archive(original, cards, native)
    return {"schema":1, "batches":[entry(FIRST_ID,cards,original)]}

def validate_catalog(cards, catalog, decks, native=None):
    validate_cards(cards)
    require(isinstance(catalog, dict) and set(catalog)=={"schema","batches"} and catalog["schema"]==1 and isinstance(catalog["batches"],list) and catalog["batches"], "invalid catalog")
    by_id={r["card_id"]:r for r in cards}
    covered, names=set(),set()
    for e in catalog["batches"]:
        require(isinstance(e,dict) and set(e)=={"id","title","author","url","sha256","card_ids"}, "batch schema")
        batch_id=e["id"]
        require(isinstance(batch_id,str) and BATCH_ID.fullmatch(batch_id) and batch_id not in names, "unsafe or repeated batch ID")
        names.add(batch_id)
        path=decks/(batch_id+".apkg")
        require(e["url"]==RAW+path.name and path.is_file() and digest(path)==e["sha256"], "missing, changed or misdirected APKG")
        ids=e["card_ids"]
        require(isinstance(ids,list) and bool(ids) and all(isinstance(k,str) and k in by_id for k in ids), "unrecognized card")
        require(len(ids)==len(set(ids)) and not (set(ids)&covered), "duplicate card across batches")
        covered.update(ids)
        rows=[by_id[i] for i in ids]
        require(e==entry(batch_id,rows,path), "inconsistent batch metadata")
        if batch_id==FIRST_ID:
            require(e["sha256"]==FIRST_SHA and ids==[f"en-{n:04}" for n in range(1,57)], "original package changed")
        else:
            require(batch_id==ids[0]+"-"+ids[-1].removeprefix("en-"), "bad batch filename")
        verify_archive(path, rows, native)
    require(FIRST_ID in names, "original deck missing")
    require({x.stem for x in decks.glob("*.apkg")}==names, "uncataloged APKG exists")
    return covered

def build(path, rows):
    model=genanki.Model(1777041001,"English Grammar Sticky",fields=[{"name":"Front"},{"name":"Back"},{"name":"SourceID"}],templates=[{"name":"Recall","qfmt":"{{Front}}","afmt":"{{Back}}"}],css=".card { color:black; background:white; }")
    deck=genanki.Deck(1777041002,"English Grammar Sticky")
    for row in rows:
        deck.add_note(genanki.Note(model=model,fields=faces(row),tags=row["tags"].split(),guid=guid(row)))
    genanki.Package(deck).write_to_file(str(path))

def prepare(cards, catalog, decks, native=None):
    covered=validate_catalog(cards,catalog,decks)
    rows=[r for r in cards if r["card_id"] not in covered]
    if not rows: return catalog, None
    rows.sort(key=lambda r:int(r["card_id"].split("-")[1]))
    batch_id=rows[0]["card_id"]+"-"+rows[-1]["card_id"].removeprefix("en-")
    dest=decks/(batch_id+".apkg")
    require(not dest.exists(), "never overwrite a deck")
    with tempfile.TemporaryDirectory(dir=decks) as tmp:
        staged=pathlib.Path(tmp)/dest.name
        build(staged,rows)
        verify_archive(staged,rows,native)
        # Exclusive create, even if another process creates the same name.
        with staged.open("rb") as inp, dest.open("xb") as out:
            shutil.copyfileobj(inp,out)
    updated={"schema":1,"batches":[entry(batch_id,rows,dest),*catalog["batches"]]}
    validate_catalog(cards,updated,decks)
    return updated,dest

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode",choices=["seed","prepare","verify"])
    ap.add_argument("cards",type=pathlib.Path)
    ap.add_argument("catalog",type=pathlib.Path)
    ap.add_argument("decks",type=pathlib.Path)
    ap.add_argument("--native",type=pathlib.Path,required=True,help="Pinned CrossNext host text importer executable")
    args=ap.parse_args()
    cards=json.loads(args.cards.read_text())
    if args.mode=="seed":
        require(not args.catalog.exists(), "catalog already exists")
        catalog=seed(cards,args.decks/(FIRST_ID+".apkg"),args.native)
        args.catalog.write_text(json.dumps(catalog,indent=2)+"\n")
    else:
        catalog=json.loads(args.catalog.read_text())
        if args.mode=="prepare":
            updated,new=prepare(cards,catalog,args.decks,args.native)
            if new:
                args.catalog.write_text(json.dumps(updated,indent=2)+"\n")
                print("NEW PACKAGE:",new)
            else:
                print("No new cards")
        else:
            covered=validate_catalog(cards,catalog,args.decks,args.native)
            require(covered=={r["card_id"] for r in cards},"catalog incomplete")
            print("Verified",len(covered),"cards")
if __name__=="__main__":
    main()
