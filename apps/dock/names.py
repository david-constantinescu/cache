"""Give every desktop entry HeapOS's short lower-case name, so the bar, the app grid and search agree.

    names.py FOLDER [OUTPUT]    rewrite the .desktop files of FOLDER, into OUTPUT if given

Used while the system is built. No gi imports.
"""
import os
import sys

from docklib import simple_name


def rename(text, app_id):
    """The text of a .desktop file with its Name keys simplified."""
    lines, inside, english = [], False, ""
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip() == "[Desktop Entry]"
        elif inside and line.startswith("Name="):
            english = line[5:].strip()
    inside = False
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip() == "[Desktop Entry]"
        elif inside and line.startswith("Name="):
            line = "Name=" + simple_name(app_id, english)
        elif inside and line.startswith("Name["):
            continue  # one short name in every language
        lines.append(line)
    return "\n".join(lines) + "\n"


def main(folder, output=None):
    output = output or folder
    os.makedirs(output, exist_ok=True)
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not name.endswith(".desktop") or not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        new = rename(text, name[:-len(".desktop")])
        target = os.path.join(output, name)
        if target == path and new == text:
            continue
        if os.path.islink(target) or os.path.exists(target):
            os.remove(target)  # it may be a link into a read-only store
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(new)


if __name__ == "__main__":
    main(*sys.argv[1:3])
