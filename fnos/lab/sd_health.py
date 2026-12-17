"""Read the running X5 SD root's cumulative controller and ext4 counters."""
import json
from pathlib import Path
import re
import subprocess
import sys


def _one(pattern, text):
    matches = re.findall(pattern, text, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError("missing or ambiguous SD counter")
    return int(matches[0])


def inspect_sd(device, sysfs=Path('/sys')):
    match = re.fullmatch(r'/dev/(mmcblk[0-9]+)p2', device)
    if not match:
        raise ValueError('expected the system SD partition')
    disk = match[1]
    card = (sysfs / 'class/block' / disk / 'device').resolve(strict=True)
    host = card.parent.name
    if (not re.fullmatch(r'mmc[0-9]+', host) or card.parent.parent.name != 'mmc_host'
            or not card.name.startswith(host + ':') or (card / 'type').read_text().strip() != 'SD'):
        raise ValueError('cannot identify the SD controller')
    debug = sysfs / 'kernel/debug' / host
    hz = _one(r'^actual clock:[ \t]+([0-9]+) Hz$', (debug / 'ios').read_text())
    if not hz:
        raise ValueError('no active SD clock')
    stats = (debug / 'err_stats').read_text()
    counters = {
        'command_crc': _one(r'^# Command CRC Errors Occurred:[ \t]+([0-9]+)$', stats),
        'data_crc': _one(r'^# Data CRC Errors Occurred:[ \t]+([0-9]+)$', stats),
        'ext4': _one(r'^[0-9]+$', (sysfs / 'fs/ext4' / (disk + 'p2') / 'errors_count').read_text()),
    }
    return {'host': host, 'actual_hz': hz, 'counters': counters,
            'faults': [name for name, value in counters.items() if value]}


def main():
    try:
        root = subprocess.check_output(['findmnt', '-nro', 'SOURCE', '/'], text=True).strip()
        result = inspect_sd(root)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({'status': 'unverified', 'error': str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result))
    return int(bool(result['faults']))


if __name__ == '__main__':
    raise SystemExit(main())
