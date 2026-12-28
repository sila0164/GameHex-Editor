import os
import tempfile
import unittest
from types import SimpleNamespace

from core.file import File
from core.ghex import Script


class FileArrayTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = os.path.join(self.temp_dir.name, "sample.bin")

    def create_file(self, data: bytes) -> File:
        with open(self.path, "wb") as stream:
            stream.write(data)
        return File(self.path)

    @staticmethod
    def add_byte_stats(file: File, offsets: range):
        stat_ids = []
        for offset in offsets:
            stat_id = str(file.stat_id)
            file.saveoffset(
                "uint8",
                f"Byte {offset}",
                offset,
                "little",
                hide=False,
                removable=False,
                addable=False,
                newvalue=None,
                dict=None,
            )
            stat_ids.append(stat_id)
        return stat_ids

    def test_removal_and_restore_preserve_bytes_and_following_offsets(self):
        file = self.create_file(bytes([0, 10, 20, 30]))
        stat_ids = self.add_byte_stats(file, range(4))
        array_id = file.register_array("Entry", 1, 3, stat_ids[1:3], True, True)

        file.apply_values({stat_ids[1]: "11"})
        file.remove_array(array_id)

        self.assertEqual(file.hex, bytes([0, 30]))
        self.assertEqual(file.stat[stat_ids[3]]["offset"], 1)
        self.assertFalse(file.is_stat_active(stat_ids[1]))

        file.restore_array(array_id)

        self.assertEqual(file.hex, bytes([0, 11, 20, 30]))
        self.assertEqual(file.stat[stat_ids[3]]["offset"], 3)
        self.assertTrue(file.is_stat_active(stat_ids[1]))

    def test_add_copy_inserts_block_and_clones_member_stats(self):
        file = self.create_file(bytes([0, 10, 20, 30]))
        stat_ids = self.add_byte_stats(file, range(4))
        array_id = file.register_array("Entry", 1, 3, stat_ids[1:3], True, True)

        copy_id = file.add_array_copy(array_id)

        self.assertEqual(file.hex, bytes([0, 10, 20, 10, 20, 30]))
        self.assertEqual(file.arrays[copy_id]["offset"], 3)
        self.assertEqual(file.stat[stat_ids[3]]["offset"], 5)
        self.assertEqual(len(file.arrays[copy_id]["stat_ids"]), 2)

        file.write({})
        with open(self.path, "rb") as stream:
            self.assertEqual(stream.read(), bytes([0, 10, 20, 10, 20, 30]))

        file.remove_array(copy_id)
        self.assertEqual(file.hex, bytes([0, 10, 20, 30]))
        self.assertEqual(file.stat[stat_ids[3]]["offset"], 3)

    def test_save_as_writes_dropdown_value_and_switches_active_path(self):
        file = self.create_file(bytes([0]))
        file.saveoffset(
            "uint8",
            "Mode",
            0,
            "little",
            hide=False,
            removable=False,
            addable=False,
            newvalue=None,
            dict={"list": {"Off": "0", "On": "2"}, "list_reverse": {"0": "Off", "2": "On"}},
        )
        new_path = os.path.join(self.temp_dir.name, "copy.bin")

        file.write({"0": "On"}, path=new_path)

        with open(self.path, "rb") as stream:
            self.assertEqual(stream.read(), bytes([0]))
        with open(new_path, "rb") as stream:
            self.assertEqual(stream.read(), bytes([2]))
        self.assertEqual(file.path, new_path)
        self.assertEqual(file.fullname, "copy.bin")

    def test_write_encodes_unsigned_and_signed_values(self):
        file = self.create_file(bytes([0, 0, 0, 0]))
        file.saveoffset("uint16", "Unsigned", 0, "little", False, False, False, None, None)
        file.saveoffset("int16", "Signed", 2, "big", False, False, False, None, None)

        file.write({"0": "65535", "1": "-2"})

        with open(self.path, "rb") as stream:
            self.assertEqual(stream.read(), bytes([255, 255, 255, 254]))


class ScriptArrayTests(unittest.TestCase):
    def test_array_without_repeat_advances_to_the_next_script_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            binary_path = os.path.join(temp_dir, "test.bin")
            script_path = os.path.join(temp_dir, "test.ghex")
            with open(binary_path, "wb") as stream:
                stream.write(bytes([10, 20, 30]))
            with open(script_path, "w", encoding="utf-8") as stream:
                stream.write(
                    "file: bin\n"
                    "@ 0 array pair removable\n"
                    "@ 2 read uint8\n"
                )

            suites = SimpleNamespace(
                supported_extensions={"bin": script_path},
                loaded_lists={},
                loaded_arrays={"pair": {1: "@ read uint8", 2: "@ read uint8"}},
            )
            file = File(binary_path)

            success, result = Script(file, suites).run()

            self.assertTrue(success, result)
            self.assertEqual(len(file.arrays), 1)
            self.assertEqual(file.stat["2"]["offset"], 2)
            self.assertEqual(file.stat["2"]["value"], "30")

    def test_finite_repeat_creates_separate_array_instances(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            binary_path = os.path.join(temp_dir, "test.bin")
            script_path = os.path.join(temp_dir, "test.ghex")
            with open(binary_path, "wb") as stream:
                stream.write(bytes([10, 20, 30]))
            with open(script_path, "w", encoding="utf-8") as stream:
                stream.write("file: bin\n@ 0 array pair repeat 2 removable\n")

            suites = SimpleNamespace(
                supported_extensions={"bin": script_path},
                loaded_lists={},
                loaded_arrays={"pair": {1: "@ read uint8"}},
            )
            file = File(binary_path)

            success, result = Script(file, suites).run()

            self.assertTrue(success, result)
            arrays = list(file.arrays.values())
            self.assertEqual(len(arrays), 2)
            self.assertEqual([array["offset"] for array in arrays], [0, 1])

    def test_script_registers_repeated_removable_addable_arrays(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            binary_path = os.path.join(temp_dir, "test.bin")
            script_path = os.path.join(temp_dir, "test.ghex")
            with open(binary_path, "wb") as stream:
                stream.write(bytes([0, 10, 20, 30]))
            with open(script_path, "w", encoding="utf-8") as stream:
                stream.write(
                    "file: bin\n"
                    "@ search uint8 10 array pair repeat -1 removable addable\n"
                )

            suites = SimpleNamespace(
                supported_extensions={"bin": script_path},
                loaded_lists={},
                loaded_arrays={"pair": {1: "@ read uint8"}},
            )
            file = File(binary_path)

            success, result = Script(file, suites).run()

            self.assertTrue(success, result)
            self.assertEqual(len(file.arrays), 1)
            array = next(iter(file.arrays.values()))
            self.assertTrue(array["removable"])
            self.assertTrue(array["addable"])
            self.assertEqual(array["offset"], 1)
            self.assertEqual(array["size"], 1)
