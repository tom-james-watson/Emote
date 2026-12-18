import os

# Force the C locale so a translated UI string never leaks into a test that
# asserts the original English text, regardless of the host's locale or
# whether a compiled po/mo/<lang> catalog is present on disk.
for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
    os.environ[name] = "C"
