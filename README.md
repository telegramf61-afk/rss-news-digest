# RSS News Digest

Turn saved public RSS and Atom feeds into a deduplicated digest to review and copy into Telegram, or export the results as JSON. Built with Python's standard library; no API key, account, network connection or third-party packages are needed.

## Quick start

Requires Python 3.10+.

```sh
python digest.py --lang ckb sample.xml
python digest.py --lang fa --show-source --newest --limit 10 feed1.xml feed2.xml
python digest.py --format json --skip-invalid feed1.xml feed2.xml
python -m unittest -v
```

The sample is synthetic: three entries produce two headlines. For real use, download feed files yourself, save them as UTF-8, and pass their paths. The digest heading can be Persian (`fa`) or Sorani Kurdish (`ckb`). The tool does not translate headlines or generate summaries.

| Flag | Behaviour |
| --- | --- |
| `--show-source` | Show feed titles alongside text headlines. |
| `--newest` | Sort parsed dates newest first; undated items come last. |
| `--limit N` | Return at most N entries. Without `--newest`, stops reading once enough items are found. |
| `--format json` | Emit an array of title, URL, source and UTC publication date (or null). |
| `--skip-invalid` | Warn on standard error and continue with other feeds. |

## How duplicates and links are handled

The first copy wins if either the normalised headline or cleaned URL matches. The tool normalises common Persian and Arabic letter variants and removes common tracking parameters from links while keeping other parameters and fragments. It does not compare paraphrases. Inputs larger than 2 MB and XML with DTDs or entity declarations are rejected. Only absolute HTTP(S) links are included; the tool never visits them. Review the output before posting and check the source's terms if you plan to republish material.

## Contributing

Useful first contributions include tests for public feed formats, Sorani and Persian text edge cases, and documentation improvements. Use synthetic or publicly shareable fixtures. Run `python -m unittest -v` before opening a pull request. See LICENSE for MIT reuse terms.
