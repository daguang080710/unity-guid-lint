import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout

from guidlint import scan as core
from guidlint.cli import main

META = (
    'fileFormatVersion: 2\n'
    'guid: %s\n'
    'MonoImporter:\n'
    '  externalObjects: {}\n'
    '  serializedVersion: 2\n'
    '  defaultReferences: []\n'
    '  executionOrder: 0\n'
    '  icon: {instanceID: 0}\n'
    '  userData: \n'
    '  assetBundleName: \n'
    '  assetBundleVariant: \n'
)

PREFAB = (
    '%%YAML 1.1\n'
    '%%TAG !u! tag:unity3d.com,2011:\n'
    '--- !u!114 &11400000\n'
    'MonoBehaviour:\n'
    '  m_ObjectHideFlags: 0\n'
    '  m_Script: {fileID: 11500000, guid: %s, type: 3}\n'
    '  m_Name: \n'
)

REF_LINE = '  m_Script: {fileID: 11500000, guid: %s, type: 3}'

PLAYER = '9f2c1a4b6d8e4f0aa1b2c3d4e5f60718'
MISSING = '3c7e5a1b9d2f4e6a8b0c1d2e3f4a5b6c'
OTHER = '77aa12bb34cc56dd78ee90ff12aa34bb'
FROM_PACKAGE = 'e1e2e3e4e5e6e7e8e9eaecedeeeffe00'
BUILTIN = '0000000000000000e000000000000000'


def write(root, rel_path, text):
    full = os.path.join(root, *rel_path.split('/'))
    parent = os.path.dirname(full)
    if not os.path.isdir(parent):
        os.makedirs(parent)
    with io.open(full, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)
    return full


def line_of(text, needle):
    return text.splitlines().index(needle) + 1


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='guidlint-')

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(argv))
        return code, buf.getvalue()

    def test_meta_guid_is_collected(self):
        path = write(self.root, 'Assets/Scripts/Player.cs.meta', META % PLAYER)
        declared = core.declared_guids(self.root)
        self.assertEqual(declared, {PLAYER: path})

    def test_meta_without_guid_is_skipped(self):
        write(self.root, 'Assets/Scripts/Player.cs.meta', 'fileFormatVersion: 2\n')
        self.assertEqual(core.declared_guids(self.root), {})

    def test_reference_to_declared_guid_is_not_reported(self):
        write(self.root, 'Assets/Scripts/Player.cs.meta', META % PLAYER)
        write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % PLAYER)
        res = core.scan(self.root)
        self.assertEqual(res.missing, {})
        self.assertEqual(res.references, 1)
        self.assertEqual(res.files, 1)
        self.assertEqual(res.declared, 1)

    def test_missing_guid_keeps_every_place_it_is_used(self):
        prefab = PREFAB % MISSING
        scene = PREFAB % MISSING + PREFAB % MISSING
        write(self.root, 'Assets/Prefabs/Hero.prefab', prefab)
        write(self.root, 'Assets/Scenes/Main.unity', scene)
        res = core.scan(self.root)
        got = [(os.path.relpath(p, self.root).replace(os.sep, '/'), n)
               for p, n in res.missing[MISSING]]
        first = line_of(prefab, REF_LINE % MISSING)
        self.assertEqual(got, [
            ('Assets/Prefabs/Hero.prefab', first),
            ('Assets/Scenes/Main.unity', first),
            ('Assets/Scenes/Main.unity', 7 + first),
        ])

    def test_builtin_guid_is_skipped(self):
        write(self.root, 'Assets/Scenes/Main.unity', PREFAB % BUILTIN)
        res = core.scan(self.root)
        self.assertEqual(res.missing, {})
        self.assertEqual(res.references, 0)

    def test_meta_file_is_not_scanned_for_references(self):
        write(self.root, 'Assets/Player.cs.meta',
              META % PLAYER + 'guid: %s\n' % MISSING)
        res = core.scan(self.root)
        self.assertEqual(res.missing, {})
        self.assertEqual(res.references, 0)

    def test_non_asset_file_is_not_scanned(self):
        write(self.root, 'Assets/Scripts/Player.cs', '// guid: %s\n' % MISSING)
        res = core.scan(self.root)
        self.assertEqual(res.references, 0)

    def test_ignore_file_parses_comments_and_blank_lines(self):
        path = write(self.root, '.guidignore',
                     '# gone on purpose\n\n%s  # old typo\n%s\n'
                     % (MISSING.upper(), OTHER))
        self.assertEqual(core.load_ignore(path), {MISSING, OTHER})

    def test_ignored_guid_is_not_reported(self):
        write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % MISSING)
        path = write(self.root, '.guidignore', MISSING + '\n')
        res = core.scan(self.root, ignore=core.load_ignore(path))
        self.assertEqual(res.missing, {})
        self.assertEqual(res.references, 0)

    def test_extra_root_contributes_meta_files(self):
        pkg = tempfile.mkdtemp(prefix='guidlint-pkg-')
        try:
            write(pkg, 'com.example.tools/Runtime/Tool.cs.meta', META % FROM_PACKAGE)
            write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % FROM_PACKAGE)
            self.assertIn(FROM_PACKAGE, core.scan(self.root).missing)
            self.assertEqual(core.scan(self.root, extra_roots=[pkg]).missing, {})
        finally:
            shutil.rmtree(pkg, ignore_errors=True)

    def test_library_folder_is_skipped(self):
        write(self.root, 'Library/PackageCache/com.example.tools/Tool.cs.meta',
              META % FROM_PACKAGE)
        write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % FROM_PACKAGE)
        self.assertIn(FROM_PACKAGE, core.scan(self.root).missing)

    def test_cli_clean_project_exits_zero(self):
        write(self.root, 'Assets/Scripts/Player.cs.meta', META % PLAYER)
        write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % PLAYER)
        code, out = self.run_cli(self.root)
        self.assertEqual(code, 0)
        self.assertIn('nothing missing', out)

    def test_cli_missing_guid_exits_one(self):
        prefab = PREFAB % MISSING
        write(self.root, 'Assets/Prefabs/Hero.prefab', prefab)
        code, out = self.run_cli(self.root)
        self.assertEqual(code, 1)
        self.assertIn(MISSING, out)
        self.assertIn('Assets/Prefabs/Hero.prefab:%d'
                      % line_of(prefab, REF_LINE % MISSING), out)

    def test_cli_no_fail_exits_zero(self):
        write(self.root, 'Assets/Prefabs/Hero.prefab', PREFAB % MISSING)
        code, _ = self.run_cli(self.root, '--no-fail')
        self.assertEqual(code, 0)

    def test_cli_json_lists_missing_places(self):
        prefab = PREFAB % MISSING
        write(self.root, 'Assets/Prefabs/Hero.prefab', prefab)
        code, out = self.run_cli(self.root, '--json')
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data['references'], 1)
        self.assertEqual(
            data['missing'][MISSING],
            ['Assets/Prefabs/Hero.prefab:%d' % line_of(prefab, REF_LINE % MISSING)])

    def test_cli_rejects_a_missing_directory(self):
        code, _ = self.run_cli(os.path.join(self.root, 'nope'))
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
