import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from memory_toolkit import export, load, main, save, warnings


class MemoryTests(unittest.TestCase):
    def test_private_default_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'store.json'
            main(['--store', str(path), 'add', 'private'])
            main(['--store', str(path), 'add', 'public', '--share'])
            self.assertEqual(export(load(path))['context'], ['public'])

    def test_potential_secret_blocked(self):
        for text in ['name@example.com', 'password: demo-secret', '-----BEGIN PRIVATE KEY-----']:
            with self.subTest(text=text):
                self.assertTrue(warnings(text))
                with self.assertRaises(ValueError):
                    export({'schema_version': 1, 'entries': [{'text': text, 'share': True}]})

    def test_private_secret_not_exported(self):
        self.assertEqual(export({'schema_version': 1, 'entries': [{'text': 'password: example', 'share': False}]})['context'], [])

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'store.json'
            data = {'schema_version': 1, 'entries': [{'text': 'café', 'share': True}]}
            save(path, data)
            self.assertEqual(load(path), data)

    def test_invalid_schema(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'store.json'
            path.write_text(json.dumps({'schema_version': 999, 'entries': []}))
            with self.assertRaises(ValueError):
                load(path)

    def test_export_requires_confirmation(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            main(['export'])
        self.assertEqual(cm.exception.code, 2)

    def test_example(self):
        self.assertEqual(export(load(Path('examples/demo.json')))['context'], ['Prefer metric units in examples.'])


if __name__ == '__main__':
    unittest.main()
