#!/usr/bin/env python3
"""Regression checks for the native title menu's original row dispatch."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD_ROWS = (ROOT / "stubs/ov/patch_ov088_STARTMENU_BuildRowList.c").read_text()
SELECT_ROWS = (ROOT / "stubs/ov/patch_ov088_STARTMENU_StateSelectRow.c").read_text()
CREATE_ROWS = (ROOT / "stubs/ov/patch_ov088_STARTMENU_CreateRowWindows.c").read_text()


class TitleMenuDispatch(unittest.TestCase):
    def test_hook_preserves_original_wfc_and_mic_rows(self):
        self.assertIn("SET_ROW_ID(p, i, 5);", BUILD_ROWS)
        self.assertIn("SET_ROW_ID(p, i, 6);", BUILD_ROWS)
        self.assertNotIn("if (!hook)", BUILD_ROWS)
        self.assertNotIn("MULTIPLAYER (kind 6", BUILD_ROWS)

    def test_mic_test_uses_original_label_with_settings_hook(self):
        self.assertIn("a = MSGDATA_AllocString(MENU_F5C(p), 7);", CREATE_ROWS)
        self.assertNotIn("a = multiplayer_label();", CREATE_ROWS)

    def test_relocator_gate_reads_native_unlock_pointer(self):
        self.assertIn("#define MENU_UNLOCK(p) (((StartMenuWork *)(p))->unlockData)", CREATE_ROWS)
        self.assertIn("MISC_GetSlotState(MENU_UNLOCK(p), 3)", CREATE_ROWS)
        self.assertNotIn("MISC_GetSlotState(*(void **)((char *)p + 8), 3)", CREATE_ROWS)

    def test_proc_rows_do_not_enter_unlabelled_state_11(self):
        native = SELECT_ROWS.split("static int state_select_row_native", 1)[1]
        native = native.split("int STARTMENU_StateSelectRow", 1)[0]
        for row in (2, 3, 4, 6, 7):
            block = re.search(rf"case {row}:(.*?)(?=\n        case |\n        }}\n    }}\n    if )",
                              native, re.S)
            self.assertIsNotNone(block, f"missing native action for title row {row}")
            self.assertIn("STARTMENU_BeginFadeIn((char *)work, 1)", block.group(1))
            self.assertNotIn("STARTMENU_BeginSelectAnim((char *)work, 11)", block.group(1))

    def test_wfc_settings_keeps_its_info_screen_path(self):
        native = SELECT_ROWS.split("static int state_select_row_native", 1)[1]
        native = native.split("int STARTMENU_StateSelectRow", 1)[0]
        block = re.search(r"case 5:(.*?)(?=\n        case )", native, re.S)
        self.assertIsNotNone(block)
        self.assertIn("STARTMENU_BeginSelectAnim((char *)work, 9)", block.group(1))


if __name__ == "__main__":
    unittest.main()
