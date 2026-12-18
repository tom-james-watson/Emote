"""Download CLDR emoji annotations for a language and bundle them for search.

CLDR (the Unicode Common Locale Data Repository) publishes the same kind of
per-emoji name and keywords as OpenMoji, translated into other languages. This
lets search match "chat" to the same emoji as "cat" without hand-translating
the whole English catalogue.
"""

import argparse
import csv
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree

CLDR_BASE_URL = "https://raw.githubusercontent.com/unicode-org/cldr/main/common"
# "annotations" covers individually curated emoji; "annotationsDerived" covers
# sequences CLDR builds mechanically from components (flags, skin tones, ...).
ANNOTATION_PATHS = ("annotations", "annotationsDerived")
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "static"


def fetch_annotations(language):
    names = {}
    keywords = {}
    for directory in ANNOTATION_PATHS:
        url = f"{CLDR_BASE_URL}/{directory}/{language}.xml"
        with urlopen(url) as response:
            root = ElementTree.fromstring(response.read())
        for element in root.iter("annotation"):
            codepoint = element.get("cp")
            text = (element.text or "").strip()
            if not codepoint or not text:
                continue
            if element.get("type") == "tts":
                names.setdefault(codepoint, text)
            else:
                terms = [term.strip() for term in text.split("|") if term.strip()]
                keywords.setdefault(codepoint, ", ".join(terms))
    return names, keywords


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "language",
        help="CLDR language code to fetch, for example fr",
    )
    args = parser.parse_args()

    names, keywords = fetch_annotations(args.language)
    codepoints = sorted(set(names) | set(keywords))

    output_path = OUTPUT_DIR / f"emojis_{args.language}.csv"
    with output_path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["codepoint", "name", "keywords"])
        writer.writeheader()
        for codepoint in codepoints:
            writer.writerow(
                {
                    "codepoint": codepoint,
                    "name": names.get(codepoint, ""),
                    "keywords": keywords.get(codepoint, ""),
                }
            )

    print(f"Wrote {len(codepoints)} {args.language} emoji annotations to {output_path}")


if __name__ == "__main__":
    main()
