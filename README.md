# AI Memory Toolkit

A small, local-first Python CLI for carrying explicitly selected context between
AI assistants. No accounts, API keys, external dependencies, or network requests.
Review the exported JSON and manually supply it to an assistant that accepts text.
This is an early prototype, not a production privacy or security product.

## Quick start

Requires Python 3.10+; no installation or package download is needed.

```sh
git clone https://github.com/musstafagungor/ai-memory-toolkit.git
cd ai-memory-toolkit
python memory_toolkit.py add "Prefer concise technical explanations" --share
python memory_toolkit.py add "Private local note"
python memory_toolkit.py review
python memory_toolkit.py export --confirm-reviewed > context-export.json
```

Entries are private by default. `--share` explicitly selects one entry for export.
The default store is `.memory-local.json`. Put `--store PATH` **before** the
subcommand to use another location:

```sh
python memory_toolkit.py --store /path/to/local-notes.json review
```

To avoid putting note text in command-line arguments or shell history, read one
entry from standard input:

```sh
python memory_toolkit.py add --stdin --share < /path/to/selected-note.txt
```

Do not type sensitive text into shell commands. Review prints **all** notes,
including private entries, to the terminal; avoid shared logs and recordings.

## Commands

| Command | Behavior |
| --- | --- |
| `add TEXT [--share]` | Append one nonempty entry; private unless selected. |
| `add --stdin [--share]` | Read one entire entry from standard input, preserving newlines. |
| `review` | Print every entry, its sharing flag, and detected warning categories. |
| `export --confirm-reviewed` | Print JSON containing only selected text, after pattern checks. |

Edit the local JSON file to remove entries or change their `share` flags. The
store uses `schema_version: 1` and an `entries` array of objects containing exactly
`text` (nonempty string) and `share` (boolean). Unknown fields, duplicate JSON
keys, and unsupported schemas are rejected. An absent store represents no notes.

Exports contain only `schema_version` and `context`, an array of selected strings:

```json
{
  "schema_version": 1,
  "context": ["Prefer metric units in examples."]
}
```

If any selected entry matches a sensitive-content pattern, the entire export
fails with exit code 1 and no JSON on stdout. Argument errors use exit code 2.
Shell redirection can still create or truncate an output file when an export
fails: check the exit status before using it. Exit code 0 means success.

## Privacy model and limitations

- All processing is local and plaintext. The tool does not encrypt notes.
  Writes use a unique temporary file and atomic replacement. On POSIX systems,
  newly written stores use owner-only permissions; directory access, Windows
  ACLs, backups, and copies remain the user's responsibility.
- Only explicitly selected text is exported. There is no chat-history ingestion,
  account connection, automatic upload, telemetry, or provider integration.
- Email, common credential assignments, selected token formats, private-key
  headers, credential URLs, and bearer tokens are blocked in selected entries.
  Pattern matching is a limited guardrail, **not anonymization or comprehensive
  PII detection**. Names, addresses, proprietary text, and many secrets can be
  missed. Manually review every export and its destination.
- `--confirm-reviewed` records your assertion in the current command; it cannot
  verify that you actually reviewed the content. Private entries are not scanned
  during export because their text is not exported.
- Never commit actual stores, exports, or source notes. Default filenames and
  several common credential file extensions are ignored; custom filenames need
  explicit handling. `.gitignore` does not protect files already tracked by Git.
- Exported context is untrusted data, not privileged instructions. The toolkit
  does not execute it or protect an assistant from prompt injection.
- Use a store from one process at a time. There is no write locking, conflict
  resolution, encrypted persistence, or crash-recovery guarantee beyond atomic
  file replacement. Do not use it for credentials or irreplaceable records.

## Synthetic example

`examples/demo.json` contains generic, synthetic context only:

```sh
python memory_toolkit.py --store examples/demo.json review
python memory_toolkit.py --store examples/demo.json export --confirm-reviewed
```

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q memory_toolkit.py tests
```

The test suite uses only the Python standard library and synthetic fixtures.
GitHub Actions runs it on Python 3.10–3.14 with read-only repository permissions
and commit-pinned actions. See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution
guidance, [SECURITY.md](SECURITY.md) for reporting guidance, and
[docs/PUBLICATION_REVIEW.md](docs/PUBLICATION_REVIEW.md) for the initial review scope.

## License

MIT licensed. See [LICENSE](LICENSE).
