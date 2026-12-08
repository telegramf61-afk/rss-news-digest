"""Build a local, deduplicated news digest from saved RSS and Atom files."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from itertools import islice
import json
import re
import unicodedata as ud
from urllib.parse import unquote_plus, urlsplit, urlunsplit
from xml.etree import ElementTree as ET

HEADINGS = {"fa": "خلاصهٔ خبرها", "ckb": "پوختەی هەواڵەکان"}
TRANSLATE = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "\u200c": " ", "\u0640": ""})
TRACKERS = {"fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid", "igshid"}
MAX_BYTES = 2_000_000


@dataclass(frozen=True)
class Entry:
    title: str
    url: str
    source: str
    published: str | None


def clean_text(text):
    """Keep normal RTL and ZWNJ rendering, but remove explicit bidi overrides."""
    return " ".join("".join(c for c in text if c not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069").split())


def key(title):
    text = ud.normalize("NFKC", clean_text(title)).translate(TRANSLATE).casefold()
    return " ".join("".join(c if c.isalnum() or c.isspace() else
                            "" if ud.category(c).startswith("M") else " "
                            for c in text).split())


def tag(node):
    return node.tag.rsplit("}", 1)[-1]


def values(node, field):
    return [clean_text("".join(child.itertext())) for child in node if tag(child) == field]


def parse_date(node):
    for field in ("published", "pubDate", "updated", "date"):
        for value in values(node, field):
            for parser in (lambda s: datetime.fromisoformat(s.removesuffix("Z") + ("+00:00" if s.endswith("Z") else "")),
                           parsedate_to_datetime):
                try:
                    date = parser(value)
                    if date.tzinfo is None:
                        continue
                    return date.astimezone(timezone.utc).isoformat(timespec="microseconds")
                except (ValueError, TypeError, OverflowError):
                    continue
    return None


def clean_url(raw):
    """Drop only common tracking keys; preserve fragments and all other params."""
    if not raw or re.search(r"[\s\x00-\x1f\x7f\\]", raw):
        return None
    try:
        url = urlsplit(raw)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
            return None
        _ = url.port
    except ValueError:
        return None
    kept = []
    for part in url.query.split("&"):
        name = unquote_plus(part.split("=", 1)[0]).casefold()
        if name not in TRACKERS and not name.startswith("utm_"):
            kept.append(part)
    return urlunsplit((url.scheme, url.netloc, url.path, "&".join(kept), url.fragment))


def url_key(url):
    parts = urlsplit(url)
    port = parts.port
    host = parts.netloc.lower()
    if (parts.scheme, port) in {("https", 443), ("http", 80)}:
        host = host.rsplit(":", 1)[0]
    return urlunsplit((parts.scheme, host, parts.path or "/", parts.query, parts.fragment))


def feed_entries(path):
    with open(path, "rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or b"\0" in raw or re.search(rb"<!\s*(DOCTYPE|ENTITY)", raw, re.I):
        raise ValueError("expected a UTF-8 feed no larger than 2 MB, without DTDs")
    root = ET.fromstring(raw.decode("utf-8-sig"))
    kind = tag(root)
    if kind == "rss":
        channel = next((child for child in root if tag(child) == "channel"), None)
        if channel is None:
            raise ValueError("RSS channel is missing")
        item_tag = "item"
    elif kind == "feed":
        channel, item_tag = root, "entry"
    elif kind == "RDF":
        channel, item_tag = root, "item"
    else:
        raise ValueError("expected an RSS or Atom feed")
    source_node = next((child for child in root if tag(child) == "channel"), channel)
    source = next(iter(values(source_node, "title")), "")
    for node in channel:
        if tag(node) != item_tag:
            continue
        title = next(iter(values(node, "title")), "")
        if not key(title):
            continue
        for link in node:
            if tag(link) != "link" or link.get("rel", "alternate") != "alternate":
                continue
            url = clean_url((link.get("href") or link.text or "").strip())
            if url:
                yield Entry(title, url, source, parse_date(node))
                break


def entries(paths, on_error=None):
    titles, urls = set(), set()
    for path in paths:
        try:
            for entry in feed_entries(path):
                title, url = key(entry.title), url_key(entry.url)
                if title in titles or url in urls:
                    continue
                titles.add(title)
                urls.add(url)
                yield entry
        except (OSError, ValueError, ET.ParseError) as exc:
            if on_error is None:
                raise
            on_error(path, exc)


def headlines(paths):
    """Keep the original two-value public helper."""
    for entry in entries(paths):
        yield entry.title, entry.url


def positive(value):
    from argparse import ArgumentTypeError
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number < 1:
        raise ArgumentTypeError("expected a positive integer")
    return number


def main():
    import sys

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("feeds", nargs="+", help="saved UTF-8 feed files")
    parser.add_argument("--lang", choices=HEADINGS, default="fa", help="heading language only")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--limit", type=positive)
    parser.add_argument("--newest", action="store_true", help="newest dated entries first")
    parser.add_argument("--show-source", action="store_true", help="add feed titles to text output")
    parser.add_argument("--skip-invalid", action="store_true", help="warn and continue after invalid files")
    args = parser.parse_args()
    errors = []

    def warn(path, exc):
        errors.append(path)
        print(f"Warning: {path}: {exc}", file=sys.stderr)

    try:
        result = entries(args.feeds, warn if args.skip_invalid else None)
        if args.newest:
            result = iter(sorted(result, key=lambda entry: entry.published or "", reverse=True))
        if args.limit is not None:
            result = islice(result, args.limit)
        result = list(result)
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    if not result and errors:
        parser.exit(2, "Error: no usable entries remained\n")
    if args.format == "json":
        print(json.dumps([asdict(entry) for entry in result], ensure_ascii=False, indent=2))
        return
    print(HEADINGS[args.lang])
    for entry in result:
        label = f" ({entry.source})" if args.show_source and entry.source else ""
        print(f"\n• {entry.title}{label}\n{entry.url}")


if __name__ == "__main__":
    main()
