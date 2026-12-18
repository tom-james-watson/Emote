# Development

[Back to the README](../README.md)

## Running from source

Emote requires GTK4, libadwaita 1.5 or newer, PyGObject, and Pipenv. It uses libei for Wayland keyboard input and xdotool for X11 paste.

On Ubuntu or Debian, install the system dependencies:

```bash
sudo apt install gir1.2-adw-1 gir1.2-gtk-4.0 python3-gi python3-venv pipenv xdotool librsvg2-common libei1 desktop-file-utils
```

On Fedora:

```bash
sudo dnf install libadwaita gtk4 python3-gobject pipenv xdotool rsvg-pixbuf-loader libei desktop-file-utils
```

If your distribution has an older version of libadwaita, you can build with the project's Flatpak runtime instead; see [Building a Flatpak](releasing.md#building-a-flatpak).

From the repository root:

```bash
make install
make dev
```

`make install` creates the Pipenv environment with access to system Python packages. `make dev` installs hidden desktop metadata under the separate development ID `com.tomjwatson.Emote.Devel` and runs the application in the foreground. The metadata lets desktop portals identify the development build without hiding an installed Flatpak from the app menu. Development and installed builds have separate portal shortcut permissions.

Leave that terminal open, then run `make dev` in a second terminal to show the picker. On X11, you can also use `Ctrl+Alt+E` after the application starts. See [Desktop integration](../README.md#desktop-integration) for shortcut and automatic-paste setup.

The source checkout stores settings and recently used emojis in `~/.local/share/Emote` by default.

## Running automated tests

After `make install`, run the Python unit tests from the repository root:

```bash
make test
```

These tests use the GTK and libadwaita system packages listed above, but do not need a running desktop session. To run one test module, for example:

```bash
pipenv run python -m unittest tests.test_wayland_shortcut -v
```

## Translations

UI text is wrapped in `_()` and translated through gettext. `po/fr.po` holds
the French translation; `po/POTFILES.in` lists the files to scan and
`po/LINGUAS` the languages to build. Packaged builds (Flatpak, Snap) compile
and install the catalog automatically through meson, and the app picks the
right language from the desktop's locale at startup, with no setting to
toggle.

To see translations with `make dev` (which runs from source, outside the
meson/Flatpak build), compile the catalog once:

```bash
make translations
```

After changing a translatable string, regenerate `po/emote.pot` to see the
current set of strings (requires `meson`/`ninja`, set up for a Flatpak build
per [the release guide](releasing.md#building-a-flatpak)):

```bash
ninja -C build emote-pot
```

Then update `po/fr.po` by hand, or merge it against the new template with
`msgmerge --update po/fr.po po/emote.pot`.

## Testing in desktop VMs

For native desktop, compositor and packaged-app checks, see
[Testing in desktop VMs](vm-testing.md). It covers creating or reusing the test
VMs, X11/Wayland sessions, package checks and screenshots, and how coding agents
share the VMs when testing changes in parallel.

## Debugging with GtkInspector

Launch Emote with the interactive inspector:

```bash
make dev-debug
```

To enable GTK's inspector keybinding:

```bash
gsettings set org.gtk.Settings.Debug enable-inspector-keybinding true
```

## Testing first-run setup and upgrades

To stop Emote and reset its local settings, automatic-paste restore token, and portal shortcut registration:

```bash
make dev-reset
make dev
```

**This also resets portal permissions for an installed Emote build**, because development and packaged builds share the same application ID. The next launch behaves like a clean install.

To clear saved data for installed Emote builds without uninstalling them, run:

```bash
make prod-reset
```

This removes settings, recent emojis, and the automatic-paste restore token for native/Snap and Flatpak installs, and resets Emote's portal shortcut permissions. The next launch runs the first-start setup again.

To test an upgrade with an existing manual shortcut, leave that shortcut in your desktop settings, reset Emote, and launch it again. Check that:

- An existing manual shortcut still opens Emote after accepting or skipping native shortcut setup.
- Skipping setup does not prompt again on subsequent launches.
- Setup remains available in **Keyboard Shortcuts**.

## Testing the setup UI with Broadway

GTK's Broadway backend displays real GTK windows in a browser. Start the server:

```bash
gtk4-broadwayd --address=127.0.0.1 --port=8085 :5
```

In another terminal, run the UI harness from the repository root:

```bash
GDK_BACKEND=broadway BROADWAY_DISPLAY=:5 pipenv run python tools/shortcut_ui.py
```

Open <http://127.0.0.1:8085>. Add `--scenario=disabled` or `--scenario=cancel` to test setup with a disabled shortcut or a cancelled request.

The controls window simulates native shortcut signals and legacy app launches. The harness uses temporary Emote data and does not change desktop shortcuts or portal permissions. It tests the GTK dialogs; GNOME's portal dialogs, key conflicts, and compositor focus behavior still need testing in a desktop session.

## Updating emoji data

To refresh the bundled emoji catalogue from [OpenMoji](https://openmoji.org/):

```bash
make update-emojis
```

The source is OpenMoji's [emoji data CSV](https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/data/openmoji.csv). The updater includes emoji through Unicode 18.0, supported by the bundled Noto Color Emoji font.

## Formatting

```bash
make format
```

This runs Black on the `emote` package.

## Packaging

See the [release guide](releasing.md) for local Flatpak and Snap builds, package debugging, and publishing.
