"""Reconcile d-MC search exports by DOI, with an unambiguous title fallback."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import unicodedata


def canonical_title(title):
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_title.lower())


def read_exports(directory):
    import pandas as pd

    for path in sorted(directory.rglob("*"), key=lambda file: (file.name, file)):
        if (
            not re.match(r"^(Scopus|WoS|IEEE)_Search", path.name)
            or path.suffix.lower() not in {".csv", ".xls"}
        ):
            continue
        reader = pd.read_excel if path.suffix.lower() == ".xls" else pd.read_csv
        frame = reader(path, dtype=str).fillna("")
        title_field = next(name for name in ("Title", "Article Title", "Document Title") if name in frame)
        year_field = "Year" if "Year" in frame else "Publication Year"
        for row in frame.to_dict("records"):
            title = row[title_field].strip()
            if not title:
                raise ValueError(f"Missing title in {path.name}")
            doi = row.get("DOI", "").strip().lower().removeprefix("https://doi.org/")
            yield title, doi, row.get(year_field, "").strip(), path.name


def reconcile(rows):
    title_dois = defaultdict(set)
    for title, doi, _, _ in rows:
        if doi:
            title_dois[canonical_title(title)].add(doi)
    groups = defaultdict(list)
    for row in rows:
        title, doi, _, _ = row
        key = canonical_title(title)
        if not doi and len(title_dois[key]) == 1:
            doi = next(iter(title_dois[key]))
        groups[("doi", doi) if doi else ("title", key)].append(row)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--rows", type=Path, default=root / "literature" / "retrieved_rows.csv")
    source.add_argument("--exports", type=Path, help="Directory of original CSV/XLS exports")
    parser.add_argument("--output", type=Path, default=root / "runs" / "retrieval_index.csv")
    args = parser.parse_args()
    if args.exports:
        rows = list(read_exports(args.exports))
    else:
        with args.rows.open(newline="", encoding="utf-8-sig") as stream:
            rows = [
                (r["title"], r["doi"], r["year_as_exported"], r["export_file"])
                for r in csv.DictReader(stream)
            ]
    if not rows:
        parser.error("No matching CSV or XLS exports")
    groups = reconcile(rows)
    print("Export rows by date and database:")
    print(Counter((re.search(r"2026-11-\d+", name)[0], name.split("_", 1)[0]) for _, _, _, name in rows))
    original = sum(any("2026-11-19" in r[3] for r in group) for group in groups.values())
    revised = sum(any("2026-11-27" in r[3] for r in group) for group in groups.values())
    print(f"{len(rows)} rows, {len(groups)} clusters; original {original}, revised {revised}, shared {original + revised - len(groups)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("title", "doi", "year_as_exported", "export_files"))
        for (kind, key), group in sorted(groups.items(), key=lambda item: item[1][0][0].casefold()):
            title, _, year, _ = next((r for r in group if r[1]), group[0])
            writer.writerow((title, key if kind == "doi" else "", year,
                             " | ".join(sorted({r[3] for r in group}))))


if __name__ == "__main__":
    main()
