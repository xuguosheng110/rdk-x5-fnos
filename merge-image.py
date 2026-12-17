#!/usr/bin/env python3
"""Download and join verified X5 images. Never write a physical disk."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import urllib.request

BASE = Path(__file__).resolve().parent
DOWNLOAD = 'https://github.com/xuguosheng110/rdk-x5-fnos/releases/download/'
STABLE = 'v0.3.4'
# Embedded so the helper works offline. Only system images, never optional FPKs.
IMAGES = {'v0.3.4': {'file': 'rdk-x5-fnos-v0.3.4.img.xz',
             'size': 2552980804,
             'sha256': 'b9714014fead24674cb0168b1ea4106ee2c968bc27f65371151d0c0e15caba6c',
             'parts': [{'name': 'rdk-x5-fnos-v0.3.4.img.xz.part01',
                        'size': 536870912,
                        'sha256': 'e68ea9dcc3eaafeff4f92a2e9f9c7bc40329303f1c965c555d2676b599b1c1ee'},
                       {'name': 'rdk-x5-fnos-v0.3.4.img.xz.part02',
                        'size': 536870912,
                        'sha256': 'a79ac6dac202ded21e7dc040c916e34aef48b53b8fb8ab594026431adfc924a5'},
                       {'name': 'rdk-x5-fnos-v0.3.4.img.xz.part03',
                        'size': 536870912,
                        'sha256': 'e09e3e3313dba01bff31af0d5fdb53d7076aa84f656fa29413ec4687e103a440'},
                       {'name': 'rdk-x5-fnos-v0.3.4.img.xz.part04',
                        'size': 536870912,
                        'sha256': '16b4e39ee83e83467f034a4b730566a0158a78164a4defc2f564ae30da644066'},
                       {'name': 'rdk-x5-fnos-v0.3.4.img.xz.part05',
                        'size': 405497156,
                        'sha256': 'e06005ac37b4293bf0c87cd8c52d211ba0156f543629e98e158bf835b6be2f07'}]},
 'v0.3.1': {'file': 'rdk-x5-fnos-v0.3.1.img.xz',
            'size': 2612850028,
            'sha256': '59e6a7f8af809d2d8a2e692b384335843aa5227e0925b3ef3857adb853c15791',
            'parts': [{'name': 'rdk-x5-fnos-v0.3.1.img.xz.part01',
                       'size': 536870912,
                       'sha256': 'e6c42673e28c719bb63570819443a45f1061535485f19cc51a2b6dacebc8e713'},
                      {'name': 'rdk-x5-fnos-v0.3.1.img.xz.part02',
                       'size': 536870912,
                       'sha256': '3cf0068361a7848b040a7dffbad73e5d4f490241ccf83506693c12d8521d1f98'},
                      {'name': 'rdk-x5-fnos-v0.3.1.img.xz.part03',
                       'size': 536870912,
                       'sha256': '452e5d3f91b2e297bc28dc0910bf38d8c6fd62e85e091142847ab4f48bba1228'},
                      {'name': 'rdk-x5-fnos-v0.3.1.img.xz.part04',
                       'size': 536870912,
                       'sha256': '7e31b5e2da7576571a656222c1f22998fe32a8ab101296ea74648aed2e7df64c'},
                      {'name': 'rdk-x5-fnos-v0.3.1.img.xz.part05',
                       'size': 465366380,
                       'sha256': '5859ff2e1fa8310511b3ce022e4ada6e92efc937c0d8d72d1b09c275d03d6984'}]},
 'v0.3.3': {'file': 'fnos-x5-v0.3.3-pr4-rc1.img.xz',
            'size': 2478653552,
            'sha256': 'ea02e5b8b158aaf1fdee4ec22bfcee5d9bb6412ecd68199d8b2bf9ce874a76d0',
            'parts': [{'name': 'fnos-x5-v0.3.3-pr4-rc1.img.xz.part01',
                       'size': 536870912,
                       'sha256': '23510f22828fb309a040cedba13b31dc64b33d2953b9b41a86d759007945beea'},
                      {'name': 'fnos-x5-v0.3.3-pr4-rc1.img.xz.part02',
                       'size': 536870912,
                       'sha256': 'fa8447c340f4788a52d4eca42c44109c620fb2f772640433ee16b0447df362dc'},
                      {'name': 'fnos-x5-v0.3.3-pr4-rc1.img.xz.part03',
                       'size': 536870912,
                       'sha256': '66b389f81cc57c03fd0306dfe8579e02ecc770114d5c89e9b0fdc3adfa08ce0d'},
                      {'name': 'fnos-x5-v0.3.3-pr4-rc1.img.xz.part04',
                       'size': 536870912,
                       'sha256': '40adc2e2b6a382ce13018a97fb46fa7b8b7540684c7d6c1da12743c98205aa81'},
                      {'name': 'fnos-x5-v0.3.3-pr4-rc1.img.xz.part05',
                       'size': 331169904,
                       'sha256': 'b95f136bf3be7ad6e5348508ffbc4ad0fede4585300156f999326a72cb02f716'}]}}


def chunks(stream):
    return iter(lambda: stream.read(1024 * 1024), b'')


def verify(stream, item, output=None, total=None):
    digest = hashlib.sha256()
    size = 0
    for block in chunks(stream):
        size += len(block)
        if size > item['size']:
            raise ValueError('文件超出预期大小，请检查下载版本')
        digest.update(block)
        if output is not None:
            output.write(block)
        if total is not None:
            total.update(block)
    if size != item['size'] or digest.hexdigest() != item['sha256']:
        name = item.get('name') or item['file']
        raise ValueError('文件不完整或 SHA-256 不匹配，请移走后重试 ' + name)


@contextmanager
def staging(target):
    # Each run owns exactly one temporary path. An interrupted previous run
    # must not prevent a retry or cause us to remove somebody else's file.
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.' + target.name + '.',
                                     delete=False) as tmp:
        path = Path(tmp.name)
        try:
            yield tmp
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            if os.path.lexists(target):
                raise FileExistsError('目标文件已存在，已保留 ' + target.name)
            os.replace(path, target)
        finally:
            tmp.close()
            if path.exists():
                path.unlink()


def fetch(directory, version, part):
    target = directory / part['name']
    if os.path.lexists(target):
        # Verify existing bytes as part of the join, without a second pass.
        return
    with staging(target) as out:
        with urllib.request.urlopen(DOWNLOAD + version + '/' + part['name'], timeout=120) as response:
            verify(response, part, out)
    print('已下载并校验', target.name, flush=True)


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('需要普通文件 ' + path.name)
    return path.open('rb')


def assemble(directory, version, download=False):
    image = IMAGES[version]
    target = directory / image['file']
    if os.path.lexists(target):
        with regular(target) as src:
            verify(src, image)
        return target
    if download:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda part: fetch(directory, version, part), image['parts']))
    missing = [p['name'] for p in image['parts'] if not (directory / p['name']).exists()]
    if missing:
        raise ValueError('缺少分卷 ' + ', '.join(missing) + '。使用 --download 补齐。')
    digest = hashlib.sha256()
    with staging(target) as out:
        for part in image['parts']:
            with regular(directory / part['name']) as src:
                verify(src, part, out, digest)
        if out.tell() != image['size'] or digest.hexdigest() != image['sha256']:
            raise ValueError('整包校验失败 ' + target.name)
    return target


def main():
    parser = argparse.ArgumentParser(description='下载或合并 RDK X5 飞牛系统镜像。不会写入磁盘设备。')
    parser.add_argument('--download', action='store_true', help='补齐指定版本分卷，默认下载稳定版')
    parser.add_argument('--version', choices=IMAGES, help='指定目标系统版本')
    args = parser.parse_args()
    version = args.version
    if not version:
        candidates = [key for key, item in IMAGES.items()
                      if (BASE / item['file']).exists()
                      or any((BASE / p['name']).exists() for p in item['parts'])]
        if len(candidates) > 1 or (args.download and candidates and STABLE not in candidates):
            parser.error('目录中有其他版本，请通过 --version 明确指定版本')
        version = candidates[0] if candidates else STABLE
    print('目标系统', version, '稳定版' if version == STABLE else ('预览版，存在重启风险' if version == 'v0.3.3' else '历史版'), flush=True)
    try:
        target = assemble(BASE, version, args.download)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print('SHA-256 校验通过', target.name)
    print('请先解压 .img.xz，再将 .img 写入目标系统卡。')


if __name__ == '__main__':
    main()
