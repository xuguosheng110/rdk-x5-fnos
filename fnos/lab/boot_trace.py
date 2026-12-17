"""Check one complete restart transcript. This is only the serial stage."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from .uart_session import normalize_terminal_text

# A quiet kernel can omit Linux version. U-Boot handoff and Linux banner
# describe successive stages of a single boot, not two independent boots.
_HANDOFF = re.compile(r"(?m)^(?:Hobot> *)?[ \t]*Starting kernel \.\.\.[ \t]*$")
_LINUX = re.compile(r"(?m)^(?:Hobot> *)?(?:\[ *[\d.]+\] *)?Linux version (\S+)")
_ROM = re.compile(r"Welcome to Horizon X5 ASIC BOOTROM")
READY = (r"(?m)^[ \t]*(?:(?:[\w.-]+ )?login:|"
         r"[\w.-]+@[\w.-]+:[^\r\n#$]*[#$][ \t]*$)")
_FATAL = r"Kernel panic - not syncing|Internal error: Oops|\bOops: Fatal exception"


# A normal resize or an unrelated USB filesystem probe is not an I/O fault.
# The X5 system devices are MMC; do not disclose their sectors in reports.
_MMC = r"mmcblk\d+(?:p\d+)?\b"
_STORAGE_FAULT = re.compile(
    rf"(?:Buffer )?I/O error,? (?:on )?dev {_MMC}|"
    rf"EXT4-fs error \(device {_MMC}|"
    rf"EXT4-fs \({_MMC}\): [^\n]*remounting filesystem read-only",
    re.IGNORECASE,
)


def assess(text: str) -> dict:
    """Fail closed on incomplete or out-of-order stages, even after recovery."""
    text = normalize_terminal_text(text)
    stages = [list(pattern.finditer(text)) for pattern in (_ROM, _HANDOFF, _LINUX)]
    rom, handoff, linux = stages
    positions = [m.start() for stage in stages for m in stage]
    reasons = []
    if re.search(r"(?m)^ERROR:\s+Failed to checksum image id=1\b", text):
        reasons.append("bl2_checksum")
    if re.search(r"(?m)^NOTICE:\s+DFU Start\.\.\.", text):
        reasons.append("bootrom_dfu")
    if re.search(_FATAL, text):
        reasons.append("kernel_fault")
    storage_errors = len(_STORAGE_FAULT.findall(text))
    if storage_errors:
        reasons.append("storage_io_error")
    if any(len(stage) > 1 for stage in stages) or positions != sorted(positions):
        reasons.append("multiple_attempts")
    if not handoff and not linux:
        reasons.append("missing_kernel_start")
    elif not re.compile(READY).search(text, max(positions)):
        reasons.append("missing_login_or_shell")
    return {"bootrom": len(rom), "handoffs": len(handoff), "linux_banners": len(linux),
            "storage_error_lines": storage_errors,
            "single_clean_boot": not reasons, "reasons": reasons}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for path in args.traces:
        raw = path.read_bytes()
        result = assess(raw.decode("utf-8", errors="replace"))
        # No hostnames, console commands, credentials or paths in CI output.
        print(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(), **result)))
        failed |= not result["single_clean_boot"]
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
