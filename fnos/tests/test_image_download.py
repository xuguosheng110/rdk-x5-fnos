"""Exercise the standalone helper in a fresh user's download directory."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


class ImageDownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = self.root / 'merge-image.py'
        shutil.copyfile(ROOT / 'merge-image.py', self.script)

    def test_missing_parts_never_advertise_a_ready_image(self):
        result = subprocess.run([sys.executable, str(self.script)], capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('.part01', result.stderr)
        self.assertNotIn('Decompress', result.stdout)
        self.assertFalse(list(self.root.glob('*.xz')))

    def test_default_is_verified_v034_with_older_images_retained(self):
        config = runpy.run_path(str(self.script))
        self.assertEqual(config['STABLE'], 'v0.3.4')
        self.assertTrue({'v0.3.1', 'v0.3.3', config['STABLE']}.issubset(config['IMAGES']))
        release = json.loads((ROOT / 'release.json').read_text())
        self.assertEqual(release['version'], config['STABLE'])
        self.assertEqual(release['image']['compressed_artifact']['sha256'],
                         config['IMAGES'][config['STABLE']]['sha256'])
        self.assertEqual(release['image']['parts'], config['IMAGES'][config['STABLE']]['parts'])

    def test_current_manifest_matches_and_optional_fpk_is_separate(self):
        manifests = runpy.run_path(str(self.script))['IMAGES']
        preview = json.loads((ROOT / 'parts.json').read_text())
        self.assertEqual(manifests[preview['release']], preview['files'][0])
        for image in manifests.values():
            self.assertTrue(image['file'].endswith('.img.xz'))
            self.assertEqual(sum(p['size'] for p in image['parts']), image['size'])
            self.assertTrue(all(p['name'].startswith(image['file'] + '.part') for p in image['parts']))

    def test_mixed_versions_require_explicit_target(self):
        for image in runpy.run_path(str(self.script))['IMAGES'].values():
            (self.root / image['parts'][0]['name']).touch()
        result = subprocess.run([sys.executable, str(self.script)], capture_output=True, text=True)
        self.assertEqual(2, result.returncode)
        self.assertIn('--version', result.stderr)

    def tiny_image(self):
        helper = runpy.run_path(str(self.script))
        def item(data):
            return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        helper['IMAGES']['test'] = {
            'file': 'image.xz', **item(b'abcde'),
            'parts': [{'name': 'part1', **item(b'abc')}, {'name': 'part2', **item(b'de')}]}
        return helper['assemble']

    def test_partial_retry_corruption_and_repeat(self):
        assemble = self.tiny_image()
        existing = self.root / 'part1'
        existing.write_bytes(b'abc')
        unrelated = self.root / 'part2.download'
        unrelated.write_bytes(b'old download')
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'xx')):
            with self.assertRaises(ValueError):
                assemble(self.root, 'test', True)
        self.assertFalse((self.root / 'image.xz').exists())
        self.assertFalse((self.root / 'part2').exists())
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'de')) as request:
            target = assemble(self.root, 'test', True)
            self.assertEqual(target.read_bytes(), b'abcde')
            self.assertEqual(unrelated.read_bytes(), b'old download')
            existing.unlink()
            self.assertEqual(target, assemble(self.root, 'test', True))
            request.assert_called_once()
            target.write_bytes(b'unrelated')
            with self.assertRaises(ValueError):
                assemble(self.root, 'test', True)
            self.assertEqual(target.read_bytes(), b'unrelated')

    def test_bad_local_part_never_publishes_an_image(self):
        assemble = self.tiny_image()
        (self.root / 'part1').write_bytes(b'ABC')
        (self.root / 'part2').write_bytes(b'de')
        with self.assertRaises(ValueError):
            assemble(self.root, 'test')
        self.assertFalse((self.root / 'image.xz').exists())
        self.assertEqual((self.root / 'part1').read_bytes(), b'ABC')
