"""Refresh the human ratings from The Unjournal's public export.

    git clone --depth 1 https://github.com/unjournal/unjournaldata <checkout>
    python scripts/refresh_human_ratings.py <checkout>/data [--dry-run]

Writes data/rsx_evalr_rating.csv and data/research.csv. The chapters join these
files and data/UJ_map.csv on the exact paper title and silently drop whatever does
not match, so this script
  - leaves out ratings of papers whose evaluations are not published yet,
  - writes every rated paper's title as research.csv spells it,
  - gives evaluators different labels when the export lists them under two
    spellings of one title,
  - stops, without writing, if a rated paper has no row in UJ_map.csv.
"""
import collections
import csv
import pathlib
import re
import sys

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
PUBLISHED = "50_published evaluations (on PubPub, by Unjournal)"

# Ratings title -> research.csv title, where more than spacing or punctuation
# differs. Both titles were checked against the PDF in papers/.
SAME_PAPER = {
    "Forecasts estimate limited cultured meat production through 2050":
        "Forecasts estimate limited cultured meat production through 2050 (EA forum post)",
    "Maternal cash transfers for gender equity and child development: Experimental evidence from India":
        "Cash Transfers for Child Development: Experimental Evidence from India",
}
# Evaluated papers without a PDF in papers/, so without model ratings.
NO_PDF = {
    "Observational price variation in scanner data cannot reproduce experimental price elasticities",
}


def key(title):
    """Letters and digits only: spellings differ in quotes, commas and line breaks."""
    return re.sub(r"[^a-z0-9]", "", title.lower())


def clean(ratings, research, labelled_titles):
    """Return (ratings to keep, research rows, titles left out as unpublished)."""
    research = [{**r, "label_paper_title": " ".join(r["label_paper_title"].split())} for r in research]
    # A title can have several rows; the published one, sorted last, wins.
    by_key = {key(r["label_paper_title"]): r
              for r in sorted(research, key=lambda r: r["status"] == PUBLISHED)}
    kept, unpublished, labels = [], set(), collections.defaultdict(dict)
    for row in ratings:
        source = row["research"].strip()
        paper = by_key.get(key(SAME_PAPER.get(source, source)))
        if paper is None:
            raise SystemExit(f"Rated paper is not in research.csv: {source!r}")
        title = paper["label_paper_title"]
        if paper["status"] != PUBLISHED:
            unpublished.add(title)
            continue
        seen, who = labels[title], (source, row["evaluator"])
        if who not in seen:
            taken = set(seen.values())
            seen[who] = who[1] if who[1] not in taken else f"Evaluator {len(taken) + 1}"
        kept.append({**row, "research": title, "evaluator": seen[who]})
    missing = set(labels) - set(labelled_titles) - NO_PDF
    if missing:
        raise SystemExit("Add these titles to data/UJ_map.csv (or to NO_PDF):\n  " + "\n  ".join(sorted(missing)))
    return kept, research, unpublished


def read(path, delimiter=","):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=delimiter))


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    source = pathlib.Path(sys.argv[1])
    titles = {(r["research"] or "").strip() for r in read(DATA / "UJ_map.csv", ";")}
    ratings, research, unpublished = clean(
        read(source / "rsx_evalr_rating.csv"), read(source / "research.csv"), titles)
    print(f"{len(ratings)} ratings of {len({r['research'] for r in ratings})} papers with published evaluations")
    for title in sorted(unpublished):
        print("left out, evaluation not published:", title)
    if "--dry-run" not in sys.argv:
        write(DATA / "rsx_evalr_rating.csv", ratings)
        write(DATA / "research.csv", research)
