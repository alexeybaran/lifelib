"""Reject misleading source-CSV traces before comparing report values."""
from pathlib import Path
import tempfile
import unittest

from csv_audit import inspect_trace, REQUIRED


class NativeTrace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.trace = Path(temp.name) / 'run.trace'
        self.folder = Path(temp.name) / 'variable_annuity'
        self.start = ['12 execve("/sdk/dotnet", ["dotnet"] <unfinished ...>',
                      '11 execve("/bin/sha256sum", []) = 0',
                      '12 <... execve resumed>) = 0']
        self.files = REQUIRED[self.folder.name].split() + ['model_point_table_sec', 'mort_table']
        self.reads = [f'12 openat(AT_FDCWD, "{self.folder}/{f}.csv", O_RDONLY|O_CLOEXEC) = 4'
                      for f in self.files]

    def inspect(self, lines):
        self.trace.write_text('\n'.join(self.start + lines))
        return inspect_trace(self.trace, 'C', self.folder)

    def test_interleaving(self):
        self.assertEqual(self.inspect(self.reads), sorted(f+'.csv' for f in self.files))

    def test_checksum_reader_does_not_count(self):
        with self.assertRaisesRegex(ValueError, 'mort_table'):
            self.inspect(self.reads[:-1] + [self.reads[-1].replace('12 openat','11 openat')])

    def test_reject_other_root_and_binary_inputs(self):
        with self.assertRaisesRegex(ValueError, 'mort_table'):
            self.inspect(self.reads[:-1] + [self.reads[-1].replace('/variable_', '/other/variable_')])
        with self.assertRaisesRegex(ValueError, 'binary input'):
            self.inspect(self.reads + ['12 openat(AT_FDCWD, "data/premium.bin", O_RDONLY) = 3'])

    def test_reject_python(self):
        with self.assertRaisesRegex(ValueError, 'Python'):
            self.inspect(self.reads + ['14 execve("/usr/bin/python3", []) = 0'])
