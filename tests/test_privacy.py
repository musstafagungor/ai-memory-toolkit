"""Synthetic regression fixtures only; no real credentials or personal data."""
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from memory_toolkit import export, load, main, save, validate, warnings


def store(text='Example context', share=True):
    return {'schema_version': 1, 'entries': [{'text': text, 'share': share}]}


class ValidationTests(unittest.TestCase):
    def test_rejects_malformed_shapes(self):
        invalid = [None, [], {}, {'schema_version': True, 'entries': []},
                   {'schema_version': 1, 'entries': {}},
                   {'schema_version': 1, 'entries': [], 'extra': 'data'}]
        for entry in [None, {}, {'text': '', 'share': True},
                      {'text': '  ', 'share': False}, {'text': 3, 'share': True},
                      {'text': 'demo', 'share': 1},
                      {'text': 'demo', 'share': True, 'extra': 'data'}]:
            invalid.append({'schema_version': 1, 'entries': [entry]})
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate(data)

    def test_export_validates_without_mutation(self):
        data = store()
        original = json.dumps(data)
        self.assertEqual(export(data)['context'], ['Example context'])
        self.assertEqual(json.dumps(data), original)
        with self.assertRaises(ValueError):
            export({'entries': []})

    def test_missing_store_is_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(load(Path(directory) / 'missing'), {'schema_version': 1, 'entries': []})

    def test_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            for payload in ['{"schema_version":1,"schema_version":1,"entries":[]}',
                            '{"schema_version":1,"entries":[{"text":"demo","share":false,"share":true}]}']:
                path.write_text(payload, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Duplicate JSON key'):
                    load(path)

    def test_invalid_save_does_not_modify_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            save(path, store())
            original = path.read_bytes()
            with self.assertRaises(ValueError):
                save(path, {})
            self.assertEqual(path.read_bytes(), original)

    def test_replace_failure_preserves_original_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            save(path, store())
            original = path.read_bytes()
            with patch.object(Path, 'replace', side_effect=OSError('synthetic failure')):
                with self.assertRaises(OSError):
                    save(path, store('Replacement'))
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    @unittest.skipIf(os.name == 'nt', 'POSIX permissions')
    def test_saved_file_is_owner_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            save(path, store())
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


class PrivacyTests(unittest.TestCase):
    def test_sensitive_patterns(self):
        dummy_values = ['api_key = dummy-value', 'ACCESS_TOKEN: dummy-value',
                        'sk-' + 'x' * 24, 'ghp_' + 'x' * 36,
                        'github_pat_' + 'x' * 30, 'AKIA' + 'X' * 16,
                        'https://demo:dummy@example.invalid/path',
                        'Bearer ' + 'x' * 20, '-----BEGIN RSA PRIVATE KEY-----']
        for value in dummy_values:
            with self.subTest(kind=warnings(value)):
                self.assertTrue(warnings(value))
                with self.assertRaises(ValueError):
                    export(store(value))

    def test_pattern_matching_is_not_anonymization(self):
        # Ordinary prose can contain sensitive facts that patterns cannot classify.
        self.assertEqual(warnings('An unnamed confidential project detail'), [])

    def test_blocked_export_never_prints_partial_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            data = store('A safe sentence')
            data['entries'].append({'text': 'password: dummy', 'share': True})
            save(path, data)
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as result:
                    main(['--store', str(path), 'export', '--confirm-reviewed'])
            self.assertEqual(result.exception.code, 1)
            self.assertEqual(stdout.getvalue(), '')
            self.assertNotIn('password: dummy', stderr.getvalue())

    def test_invalid_utf8_error_does_not_echo_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            path.write_bytes(b'private fixture\xff')
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                main(['--store', str(path), 'review'])
            self.assertEqual(err.getvalue(), 'Error: Invalid text encoding\n')

    def test_os_error_does_not_echo_path_or_content(self):
        err = io.StringIO()
        with patch('memory_toolkit.load', side_effect=OSError('private fixture path')):
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                main(['review'])
        self.assertEqual(err.getvalue(), 'Error: Unable to read or write the store\n')


class CliTests(unittest.TestCase):
    def test_stdin_preserves_unicode_and_line_breaks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            with patch('sys.stdin', io.StringIO('Metric units\nCafé ☕\n')):
                self.assertEqual(main(['--store', str(path), 'add', '--stdin', '--share']), 0)
            self.assertEqual(export(load(path))['context'], ['Metric units\nCafé ☕\n'])

    def test_empty_input_does_not_create_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(['--store', str(path), 'add', '  '])
            self.assertFalse(path.exists())

    def test_stdin_and_positional_are_mutually_exclusive(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            main(['add', 'example', '--stdin'])
        self.assertEqual(result.exception.code, 2)

    def test_review_includes_private_entry_and_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'store.json'
            save(path, store('password: dummy', False))
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                main(['--store', str(path), 'review'])
            entry = json.loads(stdout.getvalue())
            self.assertFalse(entry['share'])
            self.assertIn('credential', entry['warnings'])

    def test_end_to_end_in_fresh_process(self):
        script = Path(__file__).resolve().parents[1] / 'memory_toolkit.py'
        with tempfile.TemporaryDirectory() as directory:
            def run(*args, text=None):
                return subprocess.run([sys.executable, str(script), *args], cwd=directory,
                                      input=text, text=True, capture_output=True, check=True)
            run('add', '--stdin', text='Local fixture')
            run('add', 'Use metric units', '--share')
            result = run('export', '--confirm-reviewed')
            self.assertEqual(json.loads(result.stdout)['context'], ['Use metric units'])
            self.assertEqual(result.stderr, '')


if __name__ == '__main__':
    unittest.main()
