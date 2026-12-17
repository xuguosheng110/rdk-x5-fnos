"""No device, credentials or private UART recordings needed."""
from pathlib import Path
import tempfile
import unittest

from fnos.lab.boot_trace import assess
from fnos.lab.locks import board_lock
from fnos.lab.uart_session import (
    FakeSerialTransport, SerialSession, SessionRefused, STATE_LINUX_LOGIN,
)


class BootTraceTests(unittest.TestCase):
    def test_quiet_and_verbose_handoff(self):
        for banner in ("", "[    0.000000] Linux version 6.18.0\r\n"):
            log = "Starting kernel ...\r\n" + banner + "trim login: [  32.2] eth0: Link is Up"
            self.assertTrue(assess(log)["single_clean_boot"])

    def test_bootrom_checksum_retry_and_dfu_are_not_clean_boot(self):
        good = "NOTICE:  BL1: Booting BL2\nStarting kernel ...\ntrim login:"
        self.assertTrue(assess(good)["single_clean_boot"])
        for line, reason in (("ERROR:   Failed to checksum image id=1 (-97)", "bl2_checksum"),
                             ("NOTICE:  DFU Start...", "bootrom_dfu")):
            with self.subTest(line=line):
                result = assess(line + "\n" + good)
                self.assertFalse(result["single_clean_boot"])
                self.assertIn(reason, result["reasons"])

    def test_retries_and_incomplete_boot(self):
        for log in ("Starting kernel ...\nStarting kernel ...\ntrim login:",
                    "Linux version 6.18\nLinux version 6.18\nlogin:",
                    "trim login:\nStarting kernel ...\n",
                    "systemd\ntrim login:", "Linux version 6.18\nlogin:\nInternal error: Oops:",
                    "Starting kernel ...\nlogin:\nWelcome to Horizon X5 ASIC BOOTROM"):
            with self.subTest(log=log):
                self.assertFalse(assess(log)["single_clean_boot"])

    def test_card_read_errors_fail_even_if_resize_and_login_succeed(self):
        trace = ("Starting kernel ...\r\n"
                 "[  49.62] EXT4-fs (mmcblk1p2): resizing filesystem\n"
                 "[  61.27] EXT4-fs (mmcblk1p2): resized filesystem to 4194304\n"
                 "trim login: ")
        self.assertTrue(assess(trace)["single_clean_boot"])
        for error in ("I/O error, dev mmcblk1, sector 2385968 op 0x0:(READ)",
                      "Buffer I/O error on dev mmcblk1p2, logical block 4194182",
                      "EXT4-fs error (device mmcblk1p2): inode read failed",
                      "EXT4-fs (mmcblk1p2): Remounting filesystem read-only"):
            with self.subTest(error=error):
                report = assess(trace + "[  71.08] " + error)
                self.assertFalse(report["single_clean_boot"])
                self.assertIn("storage_io_error", report["reasons"])

    def test_long_boot_keeps_fault_and_rejects_lost_cursors(self):
        with tempfile.TemporaryDirectory() as tmp, board_lock(Path(tmp), "x5-lab-01") as lock:
            transport = FakeSerialTransport(initial=b"Hobot> ")
            session = SerialSession(board_id="x5-lab-01", port="/dev/fake-long",
                                    held=lock, state_root=Path(tmp), transport=transport)
            session.open()
            self.addCleanup(session.close)
            start = session.cursor()
            def receive(data):
                transport.feed(data)
                session.refresh(0.01)
            receive(b"\nStarting kernel ...\nKernel panic - not syncing: Oops\n")
            for _ in range(6):
                receive(b"trace line\n" * 5000)
            receive(b"Starting kernel ...\ntrim login: ")
            self.assertIn("Kernel panic", session.text_since(start))
            self.assertEqual(STATE_LINUX_LOGIN, session.state)
            for _ in range(20):
                receive(b"trace line\n" * 5000)
            with self.assertRaises(SessionRefused):
                session.text_since(start)
            recent = session.cursor()
            receive(b"\nlogin: ")
            self.assertEqual(session.text_since(recent), "\nlogin: ")
