"""Local, explicit-context export for AI assistants. Standard library only."""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCHEMA = 1
# Conservative indicators, not a complete personal-information detector.
PATTERNS = {
    'email': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
    'private key': re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    'credential': re.compile(r'(?i)\b(?:api[_ -]?key|password|access[_ -]?token|secret)\s*[:=]\s*\S+'),
    'token': re.compile(r'\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b'),
    'credential URL': re.compile(r'(?i)\b[a-z][a-z0-9+.-]*://[^\s/@]+:[^\s/@]+@'),
    'bearer token': re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/-]{8,}=*'),
}


def validate(data):
    """Validate the complete store, including entries not selected for export."""
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'entries'}
            or type(data['schema_version']) is not int or data['schema_version'] != SCHEMA
            or not isinstance(data['entries'], list)):
        raise ValueError('Unsupported memory format')
    for entry in data['entries']:
        if (not isinstance(entry, dict) or set(entry) != {'text', 'share'}
                or not isinstance(entry['text'], str) or not entry['text'].strip()
                or type(entry['share']) is not bool):
            raise ValueError('Invalid entry')
    return data


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def load(path):
    """Read a store; a missing path represents an empty store."""
    path = Path(path)
    try:
        raw = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return {'schema_version': SCHEMA, 'entries': []}
    try:
        data = json.loads(raw, object_pairs_hook=_unique_object)
    except json.JSONDecodeError:
        raise ValueError('Invalid JSON store') from None
    return validate(data)


def save(path, data):
    """Atomically replace a validated store with a privately created file."""
    validate(data)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '.', suffix='.tmp', dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def warnings(text):
    return [name for name, pattern in PATTERNS.items() if pattern.search(text)]


def export(data):
    """Return explicitly shareable text; reject common sensitive-content patterns."""
    validate(data)
    entries = [entry['text'] for entry in data['entries'] if entry['share']]
    if any(warnings(text) for text in entries):
        raise ValueError('Export blocked: potential sensitive content. Edit the local store and review again.')
    return {'schema_version': SCHEMA, 'context': entries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=Path('.memory-local.json'))
    commands = parser.add_subparsers(dest='command', required=True)
    add = commands.add_parser('add', help='Add a local context entry')
    source = add.add_mutually_exclusive_group(required=True)
    source.add_argument('text', nargs='?')
    source.add_argument('--stdin', action='store_true', help='Read one entry from standard input')
    add.add_argument('--share', action='store_true', help='Explicitly allow this entry in exports')
    commands.add_parser('review', help='Print all local entries and warning categories')
    out = commands.add_parser('export', help='Export explicitly shareable context to stdout')
    out.add_argument('--confirm-reviewed', action='store_true', required=True, help='Confirm manual privacy review')
    args = parser.parse_args(argv)
    try:
        data = load(args.store)
        if args.command == 'add':
            text = sys.stdin.read() if args.stdin else args.text
            if not text.strip():
                raise ValueError('Entry cannot be empty')
            data['entries'].append({'text': text, 'share': args.share})
            save(args.store, data)
        elif args.command == 'review':
            for i, entry in enumerate(data['entries'], 1):
                print(json.dumps({'index': i, 'share': entry['share'], 'warnings': warnings(entry['text']), 'text': entry['text']}, ensure_ascii=False))
        elif args.command == 'export':
            print(json.dumps(export(data), ensure_ascii=False, indent=2))
    except UnicodeError:
        parser.exit(1, 'Error: Invalid text encoding\n')
    except OSError:
        parser.exit(1, 'Error: Unable to read or write the store\n')
    except ValueError as exc:
        parser.exit(1, f'Error: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
