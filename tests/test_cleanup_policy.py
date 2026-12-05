import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cleanup_policy import approved_candidates, inspect_candidate, preflight


class CleanupPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.cache = self.home / '.npm' / '_cacache'
        self.cache.mkdir(parents=True)
        (self.cache / 'cache.bin').write_bytes(b'cache')

    def test_exact_cache_only(self):
        docs = self.home / 'Documents'
        docs.mkdir()
        for path in (self.home, docs, self.cache.parent, self.cache / 'cache.bin', self.home / 'Library'):
            self.assertEqual(approved_candidates([str(path)], str(self.home)), {})
        approved = approved_candidates([str(self.cache)], str(self.home))
        self.assertEqual(preflight([str(self.cache)], approved, str(self.home)), [os.path.normcase(str(self.cache))])

    def test_protected_path_ancestor_and_descendant(self):
        for protected in (self.cache, self.cache.parent, self.cache / 'cache.bin'):
            self.assertEqual(approved_candidates([str(self.cache)], str(self.home), [str(protected)]), {})

    def test_batch_rejects_before_action(self):
        approved = approved_candidates([str(self.cache)], str(self.home))
        for paths in ([str(self.cache), str(self.home)], [str(self.cache)] * 2, [], 'invalid'):
            with self.assertRaises(ValueError):
                preflight(paths, approved, str(self.home))
        self.assertTrue((self.cache / 'cache.bin').exists())

    def test_replaced_cache_rejected(self):
        approved = approved_candidates([str(self.cache)], str(self.home))
        self.cache.rename(self.cache.with_name('old-cache'))
        self.cache.mkdir()
        with self.assertRaises(ValueError):
            preflight([str(self.cache)], approved, str(self.home))

    def test_repository_marker_and_inspection_limit(self):
        with self.assertRaises(ValueError):
            inspect_candidate(str(self.cache), str(self.home), max_entries=0)
        (self.cache / '.git').write_text('gitdir: elsewhere')
        self.assertEqual(approved_candidates([str(self.cache)], str(self.home)), {})

    def test_symlink_inside_and_at_root(self):
        outside = self.home / 'private'
        outside.mkdir()
        try:
            (self.cache / 'alias').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('symlink unavailable')
        self.assertEqual(approved_candidates([str(self.cache)], str(self.home)), {})
        (self.cache / 'alias').unlink()
        self.cache.rename(self.cache.with_name('old-cache'))
        self.cache.symlink_to(outside, target_is_directory=True)
        self.assertEqual(approved_candidates([str(self.cache)], str(self.home)), {})

    def test_path_traversal_and_relative(self):
        for path in ('.npm/_cacache', str(self.cache.parent / '..' / '.npm' / '_cacache')):
            self.assertEqual(approved_candidates([path], str(self.home)), {})


if __name__ == '__main__':
    unittest.main()
