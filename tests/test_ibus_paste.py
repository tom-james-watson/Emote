from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from gi.repository import GLib

from emote import EmoteApplication, ibus_paste, user_data
from emote.ibus_paste import UNFOCUSED_CONTEXT, IBusPaste, Insertion


class IBusSelectionTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        bus_directory = self.directory / "ibus" / "bus"
        bus_directory.mkdir(parents=True)
        (bus_directory / "machine-unix-wayland-0").write_text(
            "# comment\nIBUS_ADDRESS=unix:path=/bus,guid=1\nIBUS_DAEMON_PID=2\n"
        )
        for patcher in (
            patch("emote.config.is_wayland", True),
            patch("emote.config.is_gnome", True),
            patch("emote.user_data.SHELVE_PATH", directory.name + "/user_data"),
            patch("emote.wayland_paste.TOKEN_PATH", self.directory / "token"),
            patch(
                "emote.ibus_paste.GLib.get_user_config_dir",
                return_value=directory.name,
            ),
            patch.dict("os.environ", WAYLAND_DISPLAY="wayland-0"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def start_paste(self):
        user_data.update_wayland_auto_paste_choice(True)
        application = SimpleNamespace(
            wayland_paste=None,
            picker_window=None,
            on_wayland_paste_ready=Mock(),
            on_wayland_paste_unavailable=Mock(),
        )
        with patch("emote.WaylandPaste") as portal:
            EmoteApplication.maybe_start_wayland_paste(application)
        return application, portal

    def test_gnome_uses_ibus_without_asking_for_permission(self):
        self.assertEqual(ibus_paste.find_address(), "unix:path=/bus,guid=1")

        application, portal = self.start_paste()

        self.assertIsInstance(application.wayland_paste, IBusPaste)
        application.on_wayland_paste_ready.assert_called_once_with(
            application.wayland_paste
        )
        portal.assert_not_called()

    def test_existing_permission_keeps_using_the_portal(self):
        (self.directory / "token").write_text("token")

        _application, portal = self.start_paste()

        portal.assert_called_once()

    def test_other_desktops_and_unreachable_ibus_use_the_portal(self):
        with patch("emote.config.is_gnome", False):
            self.assertFalse(ibus_paste.should_use_ibus())
        with patch.dict("os.environ", WAYLAND_DISPLAY="wayland-1"):
            self.assertFalse(ibus_paste.should_use_ibus())


class InsertionTests(TestCase):
    def setUp(self):
        self.control_bus = Mock()
        self.engine_bus = Mock()
        patcher = patch.object(
            Insertion, "_connect", side_effect=[self.control_bus, self.engine_bus]
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.insertion = Insertion("address", "🎉")

    def set_context(self, path):
        engine = ("IBusEngineDesc", {}, "xkb:us::eng")
        values = {"CurrentInputContext": path, "GlobalEngine": engine}
        self.insertion._get = values.__getitem__

    @patch("emote.ibus_paste.GLib.timeout_add")
    def test_gives_up_without_changing_the_engine_when_nothing_is_focused(
        self, _timeout_add
    ):
        self.set_context(UNFOCUSED_CONTEXT)

        with patch("emote.ibus_paste.GLib.source_remove"):
            for _ in range(ibus_paste.FOCUS_ATTEMPTS):
                self.assertEqual(self.insertion.start(), GLib.SOURCE_REMOVE)

        self.control_bus.call.assert_not_called()
        self.control_bus.close.assert_called_once()

    @patch("emote.ibus_paste.GLib.source_remove")
    @patch("emote.ibus_paste.GLib.timeout_add")
    @patch("emote.ibus_paste.Gio.bus_unwatch_name")
    @patch("emote.ibus_paste.Gio.bus_watch_name_on_connection")
    def test_commits_once_and_restores_engine_after_disconnecting(
        self, watch_name, _unwatch, _timeout_add, _source_remove
    ):
        self.set_context("/org/freedesktop/IBus/InputContext_7")
        self.insertion.start()

        for _ in range(2):
            self.insertion._on_method_call(
                self.engine_bus, None, None, None, "FocusIn", None, Mock()
            )
        self.engine_bus.emit_signal.assert_called_once()
        signal = self.engine_bus.emit_signal.call_args.args
        self.assertEqual(signal[3], "CommitText")
        self.assertEqual(signal[4].unpack()[0][2], "🎉")
        self.engine_bus.close.assert_not_called()

        self.engine_bus.call.call_args.args[-1](self.engine_bus, None)
        self.engine_bus.close.assert_called_once()
        self.assertEqual(self.control_bus.call.call_count, 1)

        watch_name.call_args.args[-1](self.control_bus, "name")
        self.assertEqual(
            self.control_bus.call.call_args.args[4].unpack(), ("xkb:us::eng",)
        )
