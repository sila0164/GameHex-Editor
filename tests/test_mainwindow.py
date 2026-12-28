import unittest
from unittest.mock import call, patch

import GameHex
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


if __name__ == "__main__":
    unittest.main()
