"""Local, disposable profiles. Does not read the user's browser data."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class ImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.ice = home / 'ice' / 'Default'
        self.ice.mkdir(parents=True)
        self.file = self.ice / 'Bookmarks'
        self.source = home / '.config/google-chrome/Default'
        self.source.mkdir(parents=True)
        (self.source / 'Preferences').write_text('{}')
        self.url = {'type': 'url', 'url': 'https://example.org/', 'name': 'Test'}
        self.write(self.source / 'AccountBookmarks', [self.url])
        with patch.dict(os.environ, ICE_PROFILE=str(self.ice.parent), ICE_IMPORT_HOME=str(home)):
            self.mod = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'uvoz/ice-uvoz.py'))

    @staticmethod
    def write(path, items):
        path.write_text(json.dumps({'roots': {'bookmark_bar': {'children': items}}}))

    def load(self):
        return self.mod['import_browser'](str(self.source), ['bookmarks'])

    def test_repeat(self):
        self.assertEqual(self.mod['sources']()[0]['can'], ['bookmarks', 'settings'])
        self.assertFalse(self.load()['failed'])
        old = self.file.read_bytes()
        self.assertFalse(self.load()['failed'])
        self.assertEqual(old, self.file.read_bytes())
        self.write(self.source / 'Bookmarks', [self.url, dict(self.url, url='https://example.org/new')])
        self.assertFalse(self.load()['failed'])
        self.assertEqual(2, self.file.read_text().count('https://example.org/'))

    def test_collision(self):
        self.write(self.file, [{'type':'folder', 'name':'Uvezeno iz Google Chrome', 'id':'87',
                               'children':[dict(self.url, url='https://my.local/')]}])
        self.assertFalse(self.load()['failed'])
        tree = json.loads(self.file.read_text())
        kids = tree['roots']['bookmark_bar']['children']
        self.assertEqual(kids[0]['id'], '87')
        self.assertEqual(kids[0]['children'][0]['url'],'https://my.local/')
        kids[1]['name'] = 'Moved'
        self.file.write_text(json.dumps(tree))
        self.assertFalse(self.load()['failed'])
        self.assertEqual(json.loads(self.file.read_text()), tree)

    def test_broken(self):
        self.file.write_text('{bad')
        bak = self.file.with_suffix('.bak')
        bak.write_text('safe')
        r = self.load()
        self.assertTrue(r['failed'])
        self.assertEqual(self.file.read_text(), '{bad')
        self.assertEqual(bak.read_text(), 'safe')
        self.assertEqual((Path(r['backup']) / 'Bookmarks.bak').read_text(), 'safe')
        self.assertNotEqual(self.load()['backup'], r['backup'])

    def test_empty(self):
        with self.assertRaises(RuntimeError):
            self.mod['import_browser'](str(self.source), [])

    def test_invalid_preferences(self):
        (self.ice / 'Preferences').write_text('bad')
        self.mod['repair_profile']()
        self.assertFalse((self.ice.parent / 'ice-paket-verzija').exists())


if __name__ == '__main__':
    unittest.main()
