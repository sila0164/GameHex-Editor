import os
import tempfile
import unittest
from unittest.mock import call, patch

import dearpygui.dearpygui as dpg
import GameHex
from core.file import File
import gui.mainwindow as mainwindow
from gui.mainwindow import int_value_validation


class IntegerValueValidationTests(unittest.TestCase):
    @patch("gui.mainwindow.dpg.set_value")
    def test_invalid_values_revert_to_the_last_valid_value(self, set_value):
        user_data = ["uint8", 5]

        int_value_validation("input", "42", user_data)
        int_value_validation("input", "256", user_data)
        int_value_validation("input", "not a number", user_data)

        self.assertEqual(user_data[1], 42)
        self.assertEqual(
            set_value.call_args_list,
            [call("input", "42"), call("input", "42")],
        )


class FileOpeningTests(unittest.TestCase):
    def test_failed_script_keeps_current_file_open(self):
        previous_file = GameHex.file
        previous_suites = GameHex.suites
        self.addCleanup(setattr, GameHex, "file", previous_file)
        self.addCleanup(setattr, GameHex, "suites", previous_suites)
        current_file = object()
        GameHex.file = current_file
        GameHex.suites = object()

        with (
            patch("GameHex.filedialog.askopenfilename", return_value="chosen.bin"),
            patch("GameHex.File") as file_type,
            patch("GameHex.support_check", return_value=True),
            patch("GameHex.ghex.Script") as script_type,
            patch("GameHex.mw.reset_editor") as reset_editor,
        ):
            file_type.return_value.fullname = "chosen.bin"
            script_type.return_value.run.return_value = (False, "script error")

            GameHex.open_button()

        reset_editor.assert_not_called()
        self.assertIs(GameHex.file, current_file)


class UndoHistoryTests(unittest.TestCase):
    def test_each_undo_press_restores_one_prior_change(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "undo.bin")
            with open(path, "wb") as stream:
                stream.write(bytes([1]))
            file = File(path)
            file.saveoffset("uint8", "Value", 0, "little", False, False, False, None, None)

            mainwindow._undo_history.clear()
            with (
                patch("gui.mainwindow._set_undo_enabled"),
                patch("gui.mainwindow.reset_editor"),
                patch("gui.mainwindow.load_file_to_ui"),
            ):
                mainwindow._record_undo(file, {"0": "1"})
                file.set_values({"0": "2"})
                mainwindow._record_undo(file, {"0": "2"})
                file.set_values({"0": "3"})

                mainwindow.undo(file)
                self.assertEqual(file.stat["0"]["value"], "2")
                self.assertEqual(len(mainwindow._undo_history), 1)

                mainwindow.undo(file)
                self.assertEqual(file.stat["0"]["value"], "1")
                self.assertEqual(mainwindow._undo_history, [])

    def test_add_copy_renders_and_can_be_undone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "arrays.bin")
            with open(path, "wb") as stream:
                stream.write(bytes([10, 20, 30]))
            file = File(path)
            for offset in range(3):
                file.saveoffset("uint8", f"Byte {offset}", offset, "little", False, False, False, None, None)
            array_id = file.register_array("Entry", 0, 2, ["0", "1"], True, True)

            mainwindow._undo_history.clear()
            dpg.create_context()
            try:
                window = dpg.add_window(label="Editor", tag="editor")
                menu_bar = dpg.add_menu_bar(parent=window)
                menu = dpg.add_menu(label="File", parent=menu_bar)
                dpg.add_menu_item(label="Save", tag="save_button", parent=menu)
                dpg.add_menu_item(label="Save As", tag="saveas_button", parent=menu)
                dpg.add_menu_item(label="Undo", tag="undo_button", parent=menu)
                mainwindow.load_file_to_ui(file)

                mainwindow.array_action(None, None, (file, array_id, "copy"))
                self.assertEqual(file.hex, bytes([10, 20, 10, 20, 30]))
                self.assertTrue(dpg.does_item_exist("default"))

                mainwindow.undo(file)
                self.assertEqual(file.hex, bytes([10, 20, 30]))
                self.assertEqual(list(file.arrays), [array_id])

                mainwindow.array_action(None, None, (file, array_id, "remove"))
                restore_button = f"{array_id}_toggle"
                self.assertTrue(dpg.does_item_exist(restore_button))
                self.assertEqual(dpg.get_item_label(restore_button), "Add back")
                mainwindow.array_action(
                    restore_button,
                    None,
                    dpg.get_item_user_data(restore_button),
                )
                self.assertEqual(file.hex, bytes([10, 20, 30]))

                target_path = os.path.join(temp_dir, "saved.bin")
                dpg.set_value("0", "11")
                mainwindow.write_file_from_ui(file, path=target_path)
                with open(target_path, "rb") as stream:
                    self.assertEqual(stream.read(), bytes([11, 20, 30]))
                with open(path, "rb") as stream:
                    self.assertEqual(stream.read(), bytes([10, 20, 30]))
                self.assertEqual(file.path, target_path)
                self.assertEqual(mainwindow._undo_history, [])
            finally:
                mainwindow._undo_history.clear()
                dpg.destroy_context()


if __name__ == "__main__":
    unittest.main()
