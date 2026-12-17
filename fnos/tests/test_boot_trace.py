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

    def test_retries_and_incomplete_boot(self):
        for log in ("Starting kernel ...\nStarting kernel ...\ntrim login:",
                    "Linux version 6.18\nLinux version 6.18\nlogin:",
                    "trim login:\nStarting kernel ...\n",
                    "systemd\ntrim login:", "Linux version 6.18\nlogin:\nInternal error: Oops:",
                    "Starting kernel ...\nlogin:\nWelcome to Horizon X5 ASIC BOOTROM"):
            with self.subTest(log=log):
                self.assertFalse(assess(log)["single_clean_boot"])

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
