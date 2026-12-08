from argparse import ArgumentParser
import re
import unicodedata as ud
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

HEADINGS = {"fa": "خلاصهٔ خبرها", "ckb": "پوختەی هەواڵەکان"}
TRANS = str.maketrans({"ي":"ی", "ى":"ی", "ك":"ک", "\u200c":" ", "\u0640":""})

def key(title):
    text = ud.normalize("NFKC", title).translate(TRANS).casefold()
    return " ".join("".join(c if c.isalnum() or c.isspace() else "" if ud.category(c).startswith("M") else " " for c in text).split())

def tag(node):
    return node.tag.rsplit("}", 1)[-1]

def headlines(paths):
    seen = set()
    for path in paths:
        with open(path, "rb") as stream:
            raw = stream.read(2_000_001)
        if len(raw) > 2_000_000 or b"\0" in raw or re.search(rb"<!\s*(DOCTYPE|ENTITY)", raw, re.I):
            raise ValueError(f"{path}: expected a UTF-8 feed smaller than 2 MB, without DTDs")
        root = ET.fromstring(raw.decode("utf-8-sig"))
        for entry in root.iter():
            if tag(entry) not in {"item", "entry"}:
                continue
            title = next((" ".join("".join(n.itertext()).split()) for n in entry if tag(n) == "title"), "")
            for link in (n for n in entry if tag(n) == "link" and n.get("rel", "alternate") == "alternate"):
                url = (link.get("href") or link.text or "").strip()
                try:
                    target = urlsplit(url)
                    valid = target.scheme in {"https", "http"} and target.hostname and not target.username and not re.search(r"\s", url)
                except ValueError:
                    valid = False
                if not valid:
                    continue
                identifier = key(title)
                if identifier and identifier not in seen:
                    seen.add(identifier)
                    yield title, url
                break

def main():
    parser = ArgumentParser(description="Build a plain-text news digest from saved RSS or Atom feeds.")
    parser.add_argument("feeds", nargs="+")
    parser.add_argument("--lang", choices=HEADINGS, default="fa", help="Digest heading language; titles remain unchanged")
    args = parser.parse_args()
    try:
        entries = list(headlines(args.feeds))
    except (ValueError, ET.ParseError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(HEADINGS[args.lang])
    for title, url in entries:
        print(f"\n• {title}\n{url}")

if __name__ == "__main__":
    main()
