"""The lock of a folder, which every checkpoint and receipt depends on."""
import os
from pathlib import Path
import tempfile
import unittest

from aifactory import checkpoints


class LockTests(unittest.TestCase):
    def test_the_end_of_a_lock_also_frees_the_copies_that_a_starting_program_holds(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch) / 'store'
            with checkpoints._locked_directory(folder, exclusive=True, create=True) as fd:
                copy = os.dup(fd)  # what a child has between fork and exec
                with self.assertRaises(BlockingIOError):
                    with checkpoints._locked_directory(folder, exclusive=False, blocking=False):
                        pass
            self.addCleanup(os.close, copy)
            with checkpoints._locked_directory(folder, exclusive=True, blocking=False):
                pass


if __name__ == '__main__':
    unittest.main()
