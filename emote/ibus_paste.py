"""Insert emojis through IBus on GNOME Wayland, without Remote Interaction.

GNOME Shell runs IBus for its text fields. For each insertion, Emote briefly
becomes the active input method, commits the text, and switches back.
"""

import os
from pathlib import Path

from gi.repository import Gio, GLib

from emote import config
from emote.wayland_paste import load_restore_token

IBUS_NAME = "org.freedesktop.IBus"
IBUS_PATH = "/org/freedesktop/IBus"
FACTORY_PATH = "/org/freedesktop/IBus/Factory"
ENGINE_PATH = "/org/freedesktop/IBus/Engine/Emote"
ENGINE_INTERFACE = "org.freedesktop.IBus.Engine"
ENGINE_NAME = "emote"
# IBus creates this placeholder first and focuses it when no text field has focus.
UNFOCUSED_CONTEXT = "/org/freedesktop/IBus/InputContext_1"
CALL_TIMEOUT_MS = 1000
FOCUS_ATTEMPTS = 10
FOCUS_RETRY_MS = 50

# Leave FocusId undeclared: IBus caches it by engine name beyond the engine's life.
FACTORY, ENGINE = Gio.DBusNodeInfo.new_for_xml("""
<node>
  <interface name="org.freedesktop.IBus.Factory">
    <method name="CreateEngine">
      <arg direction="in" type="s"/>
      <arg direction="out" type="o"/>
    </method>
  </interface>
  <interface name="org.freedesktop.IBus.Engine">
    <method name="ProcessKeyEvent">
      <arg direction="in" type="u"/>
      <arg direction="in" type="u"/>
      <arg direction="in" type="u"/>
      <arg direction="out" type="b"/>
    </method>
    <method name="FocusIn"/>
  </interface>
</node>
""").interfaces


def find_address():
    """Return the address of GNOME's IBus daemon, or None if it is unreachable."""
    if not (config.is_wayland and config.is_gnome):
        return None
    display = os.path.basename(os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
    directory = Path(GLib.get_user_config_dir()) / "ibus" / "bus"
    try:
        for path in directory.glob(f"*-unix-{display}"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("IBUS_ADDRESS="):
                    return line.partition("=")[2]
    except OSError as exc:
        print("Failed to read the IBus address:", exc)
    return None


def should_use_ibus():
    # Keep using Remote Interaction for anyone who has already granted it.
    return load_restore_token() is None and find_address() is not None


def component():
    engine = GLib.Variant(
        "(sa{sv}ssssssssusssssss)",
        ("IBusEngineDesc", {}, ENGINE_NAME, "Emote", "", "other", "", "", "")
        + ("default", 0, "", "", "", "", "", "", ""),
    )
    return GLib.Variant(
        "(sa{sv}ssssssssavav)",
        ("IBusComponent", {}, "com.tomjwatson.Emote.IBus", "Emote")
        + ("", "", "", "", "", "", [], [engine]),
    )


def ibus_text(text):
    attributes = GLib.Variant("(sa{sv}av)", ("IBusAttrList", {}, []))
    return GLib.Variant("(sa{sv}sv)", ("IBusText", {}, text, attributes))


class IBusPaste:
    """Offers the same interface as WaylandPaste."""

    is_ready = True
    clipboard_pending = False

    def __init__(self, on_ready):
        self._on_ready = on_ready
        self._insertion = None

    def ensure_started(self):
        if self._on_ready is not None:
            on_ready, self._on_ready = self._on_ready, None
            on_ready(self)

    def paste(self, clipboard):
        self.close()
        try:
            self._insertion = Insertion(find_address(), clipboard.text)
        except (GLib.Error, TypeError) as exc:
            print("Could not reach IBus; emoji remains on clipboard:", exc)
        else:
            self._insertion.start()
        return True

    def close(self, discard_token=False):
        if self._insertion is not None:
            self._insertion.finish()
            self._insertion = None


class Insertion:
    def __init__(self, address, text):
        self.address = address
        self.text = text
        self.attempts = FOCUS_ATTEMPTS
        self.timer = None
        self.watch = None
        self.previous_engine = None
        self.engine_bus = None
        self.control_bus = self._connect(address)

    @staticmethod
    def _connect(address):
        return Gio.DBusConnection.new_for_address_sync(
            address,
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None,
            None,
        )

    def _call(self, bus, interface, method, parameters):
        return bus.call_sync(
            IBUS_NAME,
            IBUS_PATH,
            interface,
            method,
            parameters,
            None,
            Gio.DBusCallFlags.NONE,
            CALL_TIMEOUT_MS,
            None,
        )

    def _get(self, name):
        return self._call(
            self.control_bus,
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", (IBUS_NAME, name)),
        ).unpack()[0]

    def start(self):
        """Wait for the previous app's text field, then become its input method."""
        self.timer = None
        try:
            self._start()
        except GLib.Error as exc:
            print("IBus paste failed; emoji remains on clipboard:", exc)
            self.finish()
        return GLib.SOURCE_REMOVE

    def _start(self):
        if self._get("CurrentInputContext") == UNFOCUSED_CONTEXT:
            self.attempts -= 1
            if self.attempts:
                self.timer = GLib.timeout_add(FOCUS_RETRY_MS, self.start)
            else:
                print("No text field has focus; emoji remains on clipboard.")
                self.finish()
            return

        self.previous_engine = self._get("GlobalEngine")[2]
        self.engine_bus = self._connect(self.address)
        for path, interface in ((FACTORY_PATH, FACTORY), (ENGINE_PATH, ENGINE)):
            self.engine_bus.register_object(
                path, interface, self._on_method_call, None, None
            )
        self._call(
            self.engine_bus,
            IBUS_NAME,
            "RegisterComponent",
            GLib.Variant("(v)", (component(),)),
        )
        self.timer = GLib.timeout_add(CALL_TIMEOUT_MS, self.finish)
        self._set_global_engine(ENGINE_NAME)

    def _set_global_engine(self, name, callback=None):
        # IBus calls back into this process before replying, so do not block.
        self.control_bus.call(
            IBUS_NAME,
            IBUS_PATH,
            IBUS_NAME,
            "SetGlobalEngine",
            GLib.Variant("(s)", (name,)),
            None,
            Gio.DBusCallFlags.NONE,
            CALL_TIMEOUT_MS,
            None,
            callback,
        )

    def _on_method_call(
        self, bus, _sender, _path, _interface, method, _parameters, invocation
    ):
        if method == "CreateEngine":
            invocation.return_value(GLib.Variant("(o)", (ENGINE_PATH,)))
        elif method == "ProcessKeyEvent":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        elif method == "FocusIn":
            invocation.return_value(None)
            if self.text is not None:
                text, self.text = self.text, None
                bus.emit_signal(
                    None,
                    ENGINE_PATH,
                    ENGINE_INTERFACE,
                    "CommitText",
                    GLib.Variant("(v)", (ibus_text(text),)),
                )
                # Closing discards unsent messages: wait for IBus to catch up.
                bus.call(
                    IBUS_NAME,
                    IBUS_PATH,
                    "org.freedesktop.DBus.Properties",
                    "Get",
                    GLib.Variant("(ss)", (IBUS_NAME, "GlobalEngine")),
                    None,
                    Gio.DBusCallFlags.NONE,
                    CALL_TIMEOUT_MS,
                    None,
                    lambda _bus, _result: self.finish(),
                )

    def finish(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.engine_bus is None:
            self.control_bus.close(None, None)
        elif self.watch is None:
            # IBus drops a built-in active engine when another engine disconnects.
            # Restore the previous engine only after ours has gone.
            self.watch = Gio.bus_watch_name_on_connection(
                self.control_bus,
                self.engine_bus.get_unique_name(),
                Gio.BusNameWatcherFlags.NONE,
                None,
                self._on_engine_gone,
            )
            self.engine_bus.close(None, None)
        return GLib.SOURCE_REMOVE

    def _on_engine_gone(self, _bus, _name):
        Gio.bus_unwatch_name(self.watch)
        self._set_global_engine(
            self.previous_engine, lambda bus, _result: bus.close(None, None)
        )
