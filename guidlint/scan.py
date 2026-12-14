"""Walk a Unity project and compare the guids it declares with the ones it uses."""

import os
import re

META_GUID = re.compile(r'^guid:\s*([0-9a-fA-F]{32})\s*$', re.MULTILINE)

# Folders Unity or git regenerates. Walking them is slow and finds nothing
# useful: Library/PackageCache is a copy of the package cache, not your project.
SKIP_DIRS = ('.git', 'Library', 'Temp', 'obj', 'Logs')


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            yield os.path.join(dirpath, name)


def read_meta_guid(path):
    # A .meta file is a few hundred bytes and the guid is always at the top.
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        head = fh.read(4096)
    m = META_GUID.search(head)
    return m.group(1).lower() if m else None


def declared_guids(root):
    """Return {guid: path of the .meta that declares it}."""
    out = {}
    for path in iter_files(root):
        if path.lower().endswith('.meta'):
            guid = read_meta_guid(path)
            if guid:
                out[guid] = path
    return out
