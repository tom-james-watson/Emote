import os
from pathlib import Path
import shelve

from emote import emojis, config

DATA_DIR = (
    os.path.join(Path.home(), ".local/share/Emote")
    if not config.is_flatpak
    else os.path.join(Path.home(), f".var/app/{config.app_id}/data")
)
SHELVE_PATH = os.path.join(DATA_DIR, "user_data")

RECENT_EMOJIS = "recent_emojis"
DEFAULT_RECENT_EMOJIS = ["🙂", "😄", "❤️", "👍", "🤞", "🔥", "🤣", "😍", "😭"]
MAX_RECENT_EMOJIS = 60
RECENT_ROWS = "recent_rows"
DEFAULT_RECENT_ROWS = 2
RECENT_ROW_OPTIONS = tuple(range(1, 11))
EMOJI_USAGE_COUNTS = "emoji_usage_counts"

ACCELERATOR_STRING = "accelerator_string"
DEFAULT_ACCELERATOR_STRING = "<Primary><Alt>e"

ACCELERATOR_LABEL = "accelerator_label"
DEFAULT_ACCELERATOR_LABEL = "Ctrl+Alt+E"

WAYLAND_AUTO_PASTE = "wayland_auto_paste"
X11_AUTO_PASTE = "x11_auto_paste"
RESTORE_CLIPBOARD = "restore_clipboard"
WAYLAND_GLOBAL_SHORTCUT = "wayland_global_shortcut"
WAYLAND_GLOBAL_SHORTCUT_LABEL = "wayland_global_shortcut_label"
SHOWN_WELCOME = "shown_welcome"

SKINTONE_INDEX = "skintone_index"
DEFAULT_SKINTONE_INDEX = 0
SKINTONES = ["✋", "✋🏻", "✋🏼", "✋🏽", "✋🏾", "✋🏿"]

PICKER_SIZE = "picker_size"
DEFAULT_PICKER_SIZE = (515, 500)
MIN_PICKER_SIZE = (356, 300)

EMOJI_SIZE = "emoji_size"
DEFAULT_EMOJI_SIZE = 28
EMOJI_SIZES = (20, 24, 28, 32, 36)
EMOJI_SIZE_LABELS = (
    "Small (20 px)",
    "Compact (24 px)",
    "Default (28 px)",
    "Large (32 px)",
    "Extra large (36 px)",
)

EMOJI_FONT = "emoji_font"
EMOJI_FONTS = ("noto", "system")
EMOJI_FONT_LABELS = ("Noto", "System")


# Ensure the data dir exists
os.makedirs(DATA_DIR, exist_ok=True)


def load_recent_emojis():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(RECENT_EMOJIS, DEFAULT_RECENT_EMOJIS)


def normalize_recent_rows(rows):
    try:
        return max(RECENT_ROW_OPTIONS[0], min(RECENT_ROW_OPTIONS[-1], int(rows)))
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_RECENT_ROWS


def load_recent_rows():
    with shelve.open(SHELVE_PATH) as db:
        return normalize_recent_rows(db.get(RECENT_ROWS, DEFAULT_RECENT_ROWS))


def update_recent_rows(rows):
    with shelve.open(SHELVE_PATH) as db:
        db[RECENT_ROWS] = normalize_recent_rows(rows)


def load_emoji_usage_counts():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(EMOJI_USAGE_COUNTS, {})


def update_recent_emojis(char):
    char = emojis.strip_char_skintone(char)
    recent_emojis = load_recent_emojis()

    if char in recent_emojis:
        recent_emojis.remove(char)
        new_recent_emojis = [char] + recent_emojis[: MAX_RECENT_EMOJIS - 2]
    else:
        new_recent_emojis = [char] + recent_emojis[: MAX_RECENT_EMOJIS - 1]

    with shelve.open(SHELVE_PATH) as db:
        db[RECENT_EMOJIS] = new_recent_emojis
        counts = db.get(EMOJI_USAGE_COUNTS, {})
        usage_key = emojis.strip_qualified_variant(char)
        counts[usage_key] = counts.get(usage_key, 0) + 1
        db[EMOJI_USAGE_COUNTS] = counts


def load_accelerator():
    with shelve.open(SHELVE_PATH) as db:
        accel_string = db.get(ACCELERATOR_STRING, DEFAULT_ACCELERATOR_STRING)
        accel_label = db.get(ACCELERATOR_LABEL, DEFAULT_ACCELERATOR_LABEL)
    # Emote 4.x stored None for both values when the shortcut was cleared.
    if not accel_string:
        return "", "Unassigned"
    return accel_string, accel_label or accel_string


def update_accelerator(accel_string, accel_label):
    with shelve.open(SHELVE_PATH) as db:
        db[ACCELERATOR_STRING] = accel_string
        db[ACCELERATOR_LABEL] = accel_label


def load_wayland_auto_paste_choice():
    """Return None until the user has chosen a Wayland paste mode."""
    with shelve.open(SHELVE_PATH) as db:
        return db.get(WAYLAND_AUTO_PASTE)


def update_wayland_auto_paste_choice(enabled):
    with shelve.open(SHELVE_PATH) as db:
        db[WAYLAND_AUTO_PASTE] = bool(enabled)


def load_x11_auto_paste_enabled():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(X11_AUTO_PASTE, True)


def update_x11_auto_paste_enabled(enabled):
    with shelve.open(SHELVE_PATH) as db:
        db[X11_AUTO_PASTE] = bool(enabled)


def load_wayland_global_shortcut_choice():
    """Return whether the portal most recently reported Emote's shortcut."""
    with shelve.open(SHELVE_PATH) as db:
        return db.get(WAYLAND_GLOBAL_SHORTCUT)


def load_restore_clipboard_enabled():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(RESTORE_CLIPBOARD, False)


def update_restore_clipboard_enabled(enabled):
    with shelve.open(SHELVE_PATH) as db:
        db[RESTORE_CLIPBOARD] = bool(enabled)


def update_wayland_global_shortcut_choice(enabled):
    with shelve.open(SHELVE_PATH) as db:
        db[WAYLAND_GLOBAL_SHORTCUT] = bool(enabled)


def load_wayland_global_shortcut_label():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(WAYLAND_GLOBAL_SHORTCUT_LABEL, "Ctrl+Alt+E")


def update_wayland_global_shortcut_label(label):
    with shelve.open(SHELVE_PATH) as db:
        db[WAYLAND_GLOBAL_SHORTCUT_LABEL] = str(label)


def load_shown_welcome():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(SHOWN_WELCOME, False)


def update_shown_welcome():
    with shelve.open(SHELVE_PATH) as db:
        db[SHOWN_WELCOME] = True


def normalize_picker_size(size):
    try:
        width, height = size
        return max(MIN_PICKER_SIZE[0], int(width)), max(MIN_PICKER_SIZE[1], int(height))
    except (TypeError, ValueError):
        return DEFAULT_PICKER_SIZE


def load_picker_size():
    with shelve.open(SHELVE_PATH) as db:
        return normalize_picker_size(db.get(PICKER_SIZE, DEFAULT_PICKER_SIZE))


def update_picker_size(width, height):
    with shelve.open(SHELVE_PATH) as db:
        db[PICKER_SIZE] = normalize_picker_size((width, height))


def normalize_emoji_size(size):
    try:
        return min(EMOJI_SIZES, key=lambda option: abs(option - float(size)))
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_EMOJI_SIZE


def load_emoji_size():
    with shelve.open(SHELVE_PATH) as db:
        return normalize_emoji_size(db.get(EMOJI_SIZE, DEFAULT_EMOJI_SIZE))


def update_emoji_size(size):
    with shelve.open(SHELVE_PATH) as db:
        db[EMOJI_SIZE] = normalize_emoji_size(size)


def load_skintone_index():
    with shelve.open(SHELVE_PATH) as db:
        return db.get(SKINTONE_INDEX, DEFAULT_SKINTONE_INDEX)


def load_emoji_font():
    with shelve.open(SHELVE_PATH) as db:
        font = db.get(EMOJI_FONT, "noto")
        return font if font in EMOJI_FONTS else "noto"


def update_emoji_font(font):
    with shelve.open(SHELVE_PATH) as db:
        db[EMOJI_FONT] = font if font in EMOJI_FONTS else "noto"


def update_skintone_index(skintone):
    with shelve.open(SHELVE_PATH) as db:
        db[SKINTONE_INDEX] = skintone
