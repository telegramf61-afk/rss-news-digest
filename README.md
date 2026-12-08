# RSS News Digest

A small, offline Python utility that turns saved public RSS or Atom feeds into a plain-text digest for manual review and sharing. It keeps one copy of each normalised headline and preserves a link to the original article. Digest headings are available in Persian and Sorani; article titles stay in their original language.

## Quick start

Requires Python 3.8+; no third-party packages, account, or API key.

```sh
python digest.py --lang ckb sample.xml
python digest.py --lang fa feed1.xml feed2.xml
python -m unittest -v
```

The sample contains three entries and produces two headlines. Put saved UTF-8 RSS or Atom files in the same folder and substitute their filenames. The example URLs are placeholders, not news sources.

## Scope

This first version does not fetch feeds, translate or summarise articles, compare paraphrases, or post to Telegram. Duplicate titles are matched after basic script, punctuation and whitespace normalisation. The first matching article is kept. Review the digest before sharing and check the source's terms if you plan to republish material.

Issues and pull requests are welcome, especially test feeds with no private data, language fixes, and documentation improvements. See LICENSE for reuse terms.
