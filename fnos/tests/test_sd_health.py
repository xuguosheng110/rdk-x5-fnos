"""Host number and Linux disk number need not match."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fnos.lab.sd_health import inspect_sd


class SDHealthTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sys = Path(tmp.name)
        device = self.sys / 'devices/controller/mmc_host/mmc2/mmc2:0001'
        device.mkdir(parents=True)
        self.card_type = device / 'type'
        self.card_type.write_text('SD\n')
        block = self.sys / 'class/block/mmcblk1'
        block.mkdir(parents=True)
        (block / 'device').symlink_to(device)
        self.mmc = self.sys / 'kernel/debug/mmc2'
        self.mmc.mkdir(parents=True)
        (self.mmc / 'ios').write_text('clock: 200000000 Hz\nactual clock: 50000000 Hz\n')
        self.stats = self.mmc / 'err_stats'
        self.stats.write_text('# Command Timeout Occurred: 2\n# Command CRC Errors Occurred: 0\n# Data CRC Errors Occurred: 0\n')
        ext = self.sys / 'fs/ext4/mmcblk1p2'
        ext.mkdir(parents=True)
        self.ext4 = ext / 'errors_count'
        self.ext4.write_text('0\n')

    def inspect(self):
        return inspect_sd('/dev/mmcblk1p2', self.sys)

    def test_actual_clock_and_controller_from_sysfs(self):
        result = self.inspect()
        self.assertEqual(result['actual_hz'], 50000000)
        self.assertEqual(result['host'], 'mmc2')
        self.assertEqual(result['faults'], [])

    def test_detect_retried_reads_even_when_no_serial_fault(self):
        self.stats.write_text(self.stats.read_text().replace('Data CRC Errors Occurred: 0', 'Data CRC Errors Occurred: 609'))
        self.assertEqual(self.inspect()['faults'], ['data_crc'])

    def test_fs_and_command_crc(self):
        self.stats.write_text(self.stats.read_text().replace('Command CRC Errors Occurred: 0', 'Command CRC Errors Occurred: 1'))
        self.ext4.write_text('3')
        self.assertEqual(self.inspect()['faults'], ['command_crc', 'ext4'])

    def test_counter_absence_is_not_zero(self):
        self.stats.write_text('# Data CRC Errors Occurred: 0')
        with self.assertRaises(ValueError):
            self.inspect()
        self.stats.unlink()
        with self.assertRaises(OSError):
            self.inspect()

    def test_reject_other_devices(self):
        for dev in ('/dev/sda2', '/dev/mmcblk1p1', '/dev/../../dev/mmcblk1p2'):
            with self.assertRaises(ValueError):
                inspect_sd(dev, self.sys)
        self.card_type.write_text('MMC')
        with self.assertRaises(ValueError):
            self.inspect()
