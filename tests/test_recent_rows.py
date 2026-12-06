from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from emote import user_data
from emote.picker import EmojiPicker, PickerRow
from emote.settings import Settings
from gi.repository import Gio


class RecentRowsTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        shelf = patch.object(
            user_data, "SHELVE_PATH", str(Path(directory.name) / "data")
        )
        shelf.start()
        self.addCleanup(shelf.stop)

    def test_default_and_persisted_bounds(self):
        self.assertEqual(user_data.load_recent_rows(), 2)
        for value, expected in ((7, 7), (0, 1), (12, 10), ("invalid", 2)):
            with self.subTest(value=value):
                user_data.update_recent_rows(value)
                self.assertEqual(user_data.load_recent_rows(), expected)

    def test_preferences_updates_picker(self):
        picker = SimpleNamespace(recent_rows=2, searching=False, refresh_rows=Mock())
        picker.set_recent_rows = lambda rows: EmojiPicker.set_recent_rows(picker, rows)
        preferences = SimpleNamespace(picker=picker)

        Settings.on_recent_rows_changed(
            preferences, SimpleNamespace(get_selected=lambda: 9), None
        )

        self.assertEqual(picker.recent_rows, 10)
        self.assertEqual(user_data.load_recent_rows(), 10)
        picker.refresh_rows.assert_called_once_with()

    @patch("emote.picker.emojis.update_recent_category")
    @patch("emote.picker.emojis.get_category_order")
    @patch("emote.picker.emojis.get_emojis_by_category")
    def test_catalogue_and_incremental_refresh_use_current_columns(
        self, categories, category_order, _update_recent
    ):
        recents = [{"char": str(index)} for index in range(60)]
        smiley = {"char": "🙂"}
        categories.return_value = {"recent": recents, "smileys-people": [smiley]}
        category_order.return_value = (
            ("recent", "Recently Used", ""),
            ("smileys-people", "Smileys & People", ""),
        )
        picker = SimpleNamespace(
            emojis_per_row=5,
            recent_rows=2,
            rows=Gio.ListStore.new(PickerRow),
            visible_rows={},
            visible_buttons={},
            set_active_category=Mock(),
        )
        picker.replace_rows = lambda rows, **_: picker.rows.splice(
            0, picker.rows.get_n_items(), rows
        )
        picker.limit_recent_entries = lambda entries: EmojiPicker.limit_recent_entries(
            picker, entries
        )

        EmojiPicker.show_catalogue(picker)
        self.assertEqual(picker.display_emojis, recents[:10] + [smiley])

        picker.recent_rows = 10
        EmojiPicker.show_catalogue(picker)
        self.assertEqual(picker.display_emojis, recents[:50] + [smiley])
        recents.reverse()
        EmojiPicker.refresh_recent_rows(picker)
        self.assertEqual(picker.display_emojis, recents[:50] + [smiley])
        self.assertEqual(picker.emoji_rows[50], 12)

        picker.emojis_per_row = 8
        EmojiPicker.show_catalogue(picker)
        self.assertEqual(picker.display_emojis, recents + [smiley])
