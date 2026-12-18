import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

from emote import config, user_data

MODIFIER_KEYS = {
    Gdk.KEY_Shift_L,
    Gdk.KEY_Shift_R,
    Gdk.KEY_Shift_Lock,
    Gdk.KEY_Control_L,
    Gdk.KEY_Control_R,
    Gdk.KEY_Alt_L,
    Gdk.KEY_Alt_R,
    Gdk.KEY_Meta_L,
    Gdk.KEY_Meta_R,
    Gdk.KEY_Super_L,
    Gdk.KEY_Super_R,
    Gdk.KEY_Hyper_L,
    Gdk.KEY_Hyper_R,
    Gdk.KEY_ISO_Level3_Shift,
    Gdk.KEY_ISO_Level3_Latch,
    Gdk.KEY_ISO_Level3_Lock,
}


def parse_shortcut_accelerator(label):
    label = label.removeprefix("Press ")
    valid, keyval, modifiers = Gtk.accelerator_parse(label)
    if not valid and "+" in label:
        # Portal descriptions may use human-readable notation instead of GTK's.
        *parts, key = label.split("+")
        modifier_names = {
            "Ctrl": "Control",
            "Control": "Control",
            "Alt": "Alt",
            "Shift": "Shift",
            "Super": "Super",
            "Meta": "Meta",
        }
        if not all(part in modifier_names for part in parts):
            return None
        key = {"Enter": "Return", "Space": "space"}.get(key, key)
        accelerator = "".join(f"<{modifier_names[part]}>" for part in parts) + key
        valid, keyval, modifiers = Gtk.accelerator_parse(accelerator)
    if valid and keyval:
        return Gtk.accelerator_name(keyval, modifiers)
    return None


class ShortcutLabel(Gtk.Box):
    """Native keycaps with a text fallback for desktop-provided descriptions."""

    def __init__(self, label="", accelerator=None):
        super().__init__(valign=Gtk.Align.CENTER)
        # Older supported desktops predate libadwaita 1.8.
        label_type = getattr(Adw, "ShortcutLabel", Gtk.ShortcutLabel)
        self.keycaps = label_type()
        self.text = Gtk.Label()
        self.text.add_css_class("dim-label")
        self.append(self.keycaps)
        self.append(self.text)
        self.set_label(label, accelerator)

    def set_label(self, label, accelerator=None):
        accelerator = parse_shortcut_accelerator(
            label if accelerator is None else accelerator
        )
        self.keycaps.set_accelerator(accelerator or "")
        self.keycaps.set_visible(accelerator is not None)
        self.text.set_label(label)
        self.text.set_visible(accelerator is None)


class KeyboardShortcuts(Adw.Dialog):
    def __init__(self, picker, update_accelerator):
        super().__init__(title=_("Keyboard Shortcuts"))
        self.picker = picker
        self.update_accelerator = update_accelerator
        self.recording = False
        self.set_content_width(400)
        self.set_content_height(420)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(box)
        toolbar.set_content(scroller)
        self.set_child(toolbar)

        if config.is_wayland:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.append(Gtk.Label(label=_("Open Emote"), xalign=0, hexpand=True))
            self.global_shortcut_button = Gtk.Button(valign=Gtk.Align.CENTER)
            self.global_shortcut_button.connect(
                "clicked", self.setup_wayland_global_shortcut
            )
            self.global_shortcut_value = ShortcutLabel()
            row.append(self.global_shortcut_button)
            row.append(self.global_shortcut_value)
            box.append(row)
            self.refresh_wayland_global_shortcut()
        else:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.append(Gtk.Label(label=_("Open Emote"), xalign=0, hexpand=True))
            accelerator, label = user_data.load_accelerator()
            if not accelerator:
                label = _("Unassigned")
            self.record_button = Gtk.Button(child=ShortcutLabel(label, accelerator))
            self.record_button.connect("clicked", self.start_recording)
            row.append(self.record_button)
            box.append(row)

        box.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        for label, binding in (
            (_("Select Emoji"), "Return"),
            (_("Add to Selection"), "<Shift>Return"),
            (_("Next Category"), "<Control>Tab"),
            (_("Previous Category"), "<Control><Shift>Tab"),
        ):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.append(Gtk.Label(label=label, xalign=0, hexpand=True))
            shortcut = ShortcutLabel(accelerator=binding)
            row.append(shortcut)
            box.append(row)

        keys = Gtk.EventControllerKey.new()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key_pressed)
        self.add_controller(keys)

    def setup_wayland_global_shortcut(self, _button):
        application = self.picker.get_application()
        if user_data.load_wayland_global_shortcut_choice() is True:
            return
        started = application.set_wayland_global_shortcut()
        if started:
            self.global_shortcut_button.set_label(_("Opening…"))
            self.global_shortcut_button.set_sensitive(False)
        else:
            self.refresh_wayland_global_shortcut()

    def refresh_wayland_global_shortcut(self):
        is_set = user_data.load_wayland_global_shortcut_choice() is True
        if is_set:
            shortcut_label = user_data.load_wayland_global_shortcut_label()
            self.global_shortcut_value.set_label(shortcut_label)
            self.global_shortcut_value.set_visible(True)
            self.global_shortcut_button.set_visible(False)
        else:
            registered = self.picker.get_application().is_wayland_shortcut_registered()
            self.global_shortcut_button.set_label(
                _("Details…") if registered else _("Set up…")
            )
            self.global_shortcut_button.set_tooltip_text(
                _("About the disabled shortcut") if registered else _("Set up shortcut")
            )
            self.global_shortcut_button.set_sensitive(True)
            self.global_shortcut_button.set_visible(True)
            self.global_shortcut_value.set_label(_("Disabled") if registered else "")
            self.global_shortcut_value.set_visible(registered)

    def start_recording(self, _button):
        self.recording = True
        self.record_button.get_child().set_label(_("Press a shortcut…"))

    def on_key_pressed(self, _controller, keyval, _keycode, state):
        if not self.recording:
            return False
        if keyval == Gdk.KEY_Escape:
            accelerator, label = user_data.load_accelerator()
            if not accelerator:
                label = _("Unassigned")
            self.record_button.get_child().set_label(label, accelerator)
            self.recording = False
            return True
        if keyval == Gdk.KEY_BackSpace:
            self.update_accelerator("", "Unassigned")
            self.record_button.get_child().set_label(_("Unassigned"), "")
            self.recording = False
            return True

        if keyval in MODIFIER_KEYS:
            return True
        modifiers = state & Gtk.accelerator_get_default_mod_mask()
        if not modifiers & (
            Gdk.ModifierType.CONTROL_MASK
            | Gdk.ModifierType.ALT_MASK
            | Gdk.ModifierType.SUPER_MASK
        ):
            self.record_button.get_child().set_label(_("Include Ctrl, Alt, or Super"))
            return True
        accelerator = Gtk.accelerator_name(keyval, modifiers)
        label = Gtk.accelerator_get_label(keyval, modifiers)
        self.update_accelerator(accelerator, label)
        self.record_button.get_child().set_label(label, accelerator)
        self.recording = False
        return True
