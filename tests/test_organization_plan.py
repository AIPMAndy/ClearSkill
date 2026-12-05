import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from organization_plan import plan_organization
from organization import scan_organization


def entry(root, name, kind='file'):
    return {'name': name, 'path': str(Path(root) / name), 'kind': kind,
            'extension': Path(name).suffix.lower() if kind == 'file' else ''}


def root(label, entries, **extra):
    return dict(label=label, entries=entries, status='ok', truncated=False,
                observed_count=len(entries), **extra)


class OrganizationPlanTests(unittest.TestCase):
    def setUp(self):
        self.home = Path.cwd() / 'synthetic-home'
        self.desktop = self.home / 'Desktop'
        self.downloads = self.home / 'Downloads'
        self.docs = self.home / 'Documents'
        self.data = {'inventory': [
            root('Desktop', [entry(self.desktop, '0201 report.pdf'), entry(self.desktop, '02 memo.txt')]),
            root('Downloads', [entry(self.downloads, '0201 notes.docx')]),
            root('Documents', [entry(self.docs, '0201 Content', 'folder'), entry(self.docs, '02 Ops', 'folder')]),
        ], 'memory': {'status': 'loaded', 'rules': {'desktop_limit': 1,
                  'categories': [{'code': '0201', 'label': 'Content'}]}}}

    def test_exact_codes_and_confirmed_labels(self):
        plan = plan_organization(self.data)
        self.assertEqual(len(plan['recommendations']), 3)
        self.assertEqual(plan['recommendations'][0]['target'], str(self.docs / '0201 Content' / '0201 report.pdf'))
        self.assertEqual(plan['recommendations'][0]['category'], '0201 Content')
        self.assertIn('超过建议目标 1 项', ' '.join(plan['desktop']['actions']))
        self.assertEqual(plan['memory_updates'], [])
        self.assertEqual(plan['recommendations'][1]['category'], '02 Ops')
        self.assertEqual(len(plan['desktop']['target']), 1)

    def test_ambiguous_and_link_destinations(self):
        docs = self.data['inventory'][2]['entries']
        docs.append(entry(self.docs, '0201 Other', 'link'))
        docs[1]['kind'] = 'link'
        self.assertEqual(plan_organization(self.data)['recommendations'], [])

    def test_partial_and_invalid_memory_fail_closed(self):
        self.data['inventory'][2]['truncated'] = True
        self.assertEqual(plan_organization(self.data)['recommendations'], [])
        self.data['inventory'][2]['truncated'] = False
        self.data['memory']['status'] = 'invalid_or_unreadable'
        self.assertEqual(plan_organization(self.data)['recommendations'], [])

    def test_protected_paths(self):
        self.data['memory']['rules']['protected_paths'] = [str(self.docs / '0201 Content'), str(self.desktop)]
        self.assertEqual(plan_organization(self.data)['recommendations'], [])

    def test_no_folders_shortcuts_or_three_digit_matches(self):
        self.data['inventory'][0]['entries'] = [entry(self.desktop, '0201 project', 'folder'),
            entry(self.desktop, '0201 shortcut.lnk'), entry(self.desktop, '0201 alias.pdf', 'link'),
            entry(self.desktop, '201 report.pdf')]
        self.data['inventory'][2]['entries'].append(entry(self.docs, '201 Old', 'folder'))
        self.assertEqual(len(plan_organization(self.data)['recommendations']), 1)

    def test_same_target_only_proposed_once(self):
        self.data['inventory'][1]['entries'].append(entry(self.downloads, '0201 report.pdf'))
        self.assertEqual(len(plan_organization(self.data)['recommendations']), 3)

    def test_real_inventory_integration_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for name in ('Desktop', 'Downloads', 'Documents'):
                (home / name).mkdir()
            folder = home / 'Documents' / '0201 Content'
            folder.mkdir()
            source = home / 'Desktop' / '0201 report.pdf'
            source.write_bytes(b'fixture')
            target = folder / source.name
            memory = home / 'memory.json'
            data = scan_organization(home, memory)
            self.assertEqual(data['recommendations'][0]['target'], str(target))
            self.assertEqual(source.read_bytes(), b'fixture')
            self.assertFalse(target.exists())
            self.assertFalse(memory.exists())

    def test_missing_desktop_is_unknown(self):
        self.data['inventory'].pop(0)
        self.assertIn('未完整扫描', plan_organization(self.data)['desktop']['current'])


if __name__ == '__main__':
    unittest.main()
