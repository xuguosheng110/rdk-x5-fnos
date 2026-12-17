"""Build the v0.3.4 full image on Linux from the pinned blank PR4 RC1.

Run with python3 -m fnos.integration.image_assembly.stability_image
    PRIVATE_COPY PARENT_MANIFEST WIFI_TARGET NEW_OUTPUT_DIRECTORY
The private copy must be a disposable, unlinked regular file. It is consumed.
Never point this tool at the original release, a device or a live system.
"""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from . import assemble, factory_release as factory, product_inputs, root_expand
from .platform_runtime import _destination
from ..in_place_update import update

RELEASE = 'v0.3.4'
PARENT = 'eeac138a0c3a3456ed796ed51cedc355033a449288646e30d63b82f594e82983'
REPORT = 'c86aa18be98909b7bba6124532993b281bbefdb140184f419f129835f73bbca2'
SD = '/soc/hsio_apb/sdhci@35020000'
NAND = '/soc/hsio_apb/spi@35000000/spi-flash@0'
LIB = Path('usr/lib/fnos-x5')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_factory(root):
    check(not (root / root_expand.DONE.relative_to('/')).exists(), 'already expanded')
    for entry in (root / 'etc/passwd').read_text().splitlines():
        check(not 1000 <= int(entry.split(':')[2]) < 60000, 'personal account')
    check(not (root / 'etc/machine-id').read_text().strip(), 'machine identity')
    networks = root / 'etc/NetworkManager/system-connections'
    if networks.exists():
        for entry in networks.iterdir():
            check(entry.name == 'fnos-x5-usb-direct.nmconnection' and
                  entry.read_bytes() == (assemble.USB_DIRECT_ASSETS / entry.name).read_bytes(),
                  'unexpected network profile')


def build_dtb(data):
    check(update.sha256(data) == factory.LEGACY_DTB, 'wrong input DTB')
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'v1p0.dtb'
        path.write_bytes(data)
        # Do not change Wi-Fi SDIO, the SPI controller or any boot firmware.
        subprocess.run(['fdtput', '-t', 'u', path, SD, 'max-frequency', '50000000'], check=True)
        subprocess.run(['fdtput', '-t', 's', path, NAND, 'status', 'disabled'], check=True)
        check(factory.digest(path) == factory.STABLE_DTB, 'unexpected output DTB')
        return path.read_bytes()


def stage(root, manifest, wifi, delta):
    check_factory(root)
    factory.verify(root, 'v0.3.3', wifi)
    report = manifest['changes']['product_inputs']
    product_inputs.verify_product_inputs(root, report, require_root_owner=True)
    changes = {factory.BOARD_DTB: build_dtb((root / factory.BOARD_DTB).read_bytes())}
    for name in ('product_bootstrap.py', 'media_web.py'):
        rel = LIB / name
        row, = [item for item in report['files'] if item['path'] == str(rel)]
        changes[rel] = Path(__file__).with_name(name).read_bytes()
        row['sha256'] = update.sha256(changes[rel])
    changes[product_inputs.MANIFEST] = (json.dumps(report, indent=2) + '\n').encode()
    changes[update.RELEASE] = (RELEASE + '\n').encode()
    proof = {}
    for rel, content in changes.items():
        target = _destination(root, rel)
        info = target.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
              not (info.st_uid or info.st_gid or info.st_mode & 0o022), 'unsafe file ' + str(rel))
        previous = factory.digest(target)
        target.write_bytes(content)
        check(factory.digest(target) == update.sha256(content), 'staging mismatch')
        copy = delta / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(content)
        proof[str(rel)] = dict(old=previous, new=factory.digest(target), mode=stat.S_IMODE(info.st_mode))
    check_factory(root)
    factory.verify(root, RELEASE, wifi)
    product_inputs.verify_product_inputs(root, report, require_root_owner=True)
    return proof


def verify(image, directory, manifest, wifi):
    changes = manifest['changes']
    result = assemble.verify_final(
        image, directory, manifest['components']['p1']['sha256'], None,
        changes['platform_runtime'], changes['home_storage'], changes['native_media'],
        changes['native_photos'], changes['product_inputs'], changes['native_semantic768'],
        expect_usb_direct=True, expected_release=RELEASE, wifi_target=wifi)
    check(result['all_pass'], 'final validation failed: ' +
          str([key for key in result['critical'] if not result[key]]))
    for name in ('image', 'boot_cmd', 'boot_scr', 'initrd'):
        check(result['final_hashes'][name] == manifest['verification']['final_hashes'][name],
              'unexpected change ' + name)
    check(result['final_hashes']['fdt'] == factory.STABLE_DTB, 'DTB readback mismatch')
    return result


def build(image, report, wifi, out):
    info = image.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid(),
          'need private regular file')
    check(factory.digest(report) == REPORT, 'parent manifest mismatch')
    manifest = json.loads(report.read_text())
    print('checking blank parent', flush=True)
    check(assemble.sha256(image) == PARENT == manifest['candidate']['sha256'], 'wrong parent')
    out.mkdir(mode=0o700)
    pending = out / 'pending.img'
    image.rename(pending)
    print('applying board and application changes', flush=True)
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        subprocess.run(['fuse2fs', '-o', f'fakeroot,offset={assemble.P2_START_LBA * assemble.SEC}',
                        pending, directory], check=True)
        try:
            check(os.path.ismount(directory), 'mount missing')
            proof = stage(Path(directory), manifest, wifi, out / 'delta')
        finally:
            subprocess.run(['fusermount3', '-u', directory], check=True)
    (out / 'files.json').write_text(json.dumps(proof, indent=2))
    (out / 'inputs.json').write_text(json.dumps(manifest, indent=2))
    print('verifying final image', flush=True)
    result = verify(pending, out, manifest, wifi)
    (out / 'verification.json').write_text(json.dumps(result, indent=2))
    pending.rename(out / 'rdk-x5-fnos-v0.3.4.img')
    print('verified', result['final_hashes']['final_image'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('image', 'report', 'wifi', 'out'):
        parser.add_argument(key, type=Path)
    build(**{key: value.absolute() for key, value in vars(parser.parse_args()).items()})
