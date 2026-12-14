"""Walk a Unity project and compare the guids it declares with the ones it uses."""

import os
import re

META_GUID = re.compile(r'^guid:\s*([0-9a-fA-F]{32})\s*$', re.MULTILINE)
REF_GUID = re.compile(r'guid:\s*([0-9a-fA-F]{32})')

# Unity ships these inside the editor; there is no .meta file for them.
BUILTIN_GUIDS = frozenset((
    '0000000000000000e000000000000000',   # unity default resources
    '0000000000000000f000000000000000',   # unity_builtin_extra
))

# Text assets that can hold a {fileID: ..., guid: ..., type: ...} reference.
REFERENCE_EXTS = (
    '.unity', '.prefab', '.asset', '.mat', '.controller', '.anim',
    '.overridecontroller', '.mask', '.playable', '.physicmaterial',
    '.shadervariants', '.guiskin', '.lighting',
)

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


def declared_guids(root, extra_roots=()):
    """Return {guid: path of the .meta that declares it}."""
    out = {}
    for base in [root] + list(extra_roots):
        for path in iter_files(base):
            if path.lower().endswith('.meta'):
                guid = read_meta_guid(path)
                if guid:
                    out[guid] = path
    return out


def iter_references(root, skip=BUILTIN_GUIDS):
    """Yield (guid, path, line number) for every reference in a text asset."""
    for path in iter_files(root):
        low = path.lower()
        if low.endswith('.meta') or not low.endswith(REFERENCE_EXTS):
            continue
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            for lineno, line in enumerate(fh, 1):
                for m in REF_GUID.finditer(line):
                    guid = m.group(1).lower()
                    if guid not in skip:
                        yield guid, path, lineno


def load_ignore(path):
    """Read a .guidignore file: one guid per line, '#' starts a comment."""
    out = set()
    if not os.path.isfile(path):
        return out
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            guid = line.split('#', 1)[0].strip().lower()
            if guid:
                out.add(guid)
    return out


class Result(object):
    def __init__(self, declared, references, files, missing):
        self.declared = declared      # guids declared by .meta files
        self.references = references  # references looked at
        self.files = files            # asset files that had references
        self.missing = missing        # {guid: [(path, lineno), ...]}


def scan(root, extra_roots=(), ignore=()):
    declared = declared_guids(root, extra_roots)
    skip = BUILTIN_GUIDS | frozenset(ignore)
    total = 0
    seen_files = set()
    missing = {}
    for guid, path, lineno in iter_references(root, skip):
        total += 1
        seen_files.add(path)
        if guid not in declared:
            missing.setdefault(guid, []).append((path, lineno))
    return Result(len(declared), total, len(seen_files), missing)
