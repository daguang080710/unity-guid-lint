import argparse
import json
import os
import sys

from . import __version__
from . import scan as core


def build_parser():
    p = argparse.ArgumentParser(
        prog='guidlint',
        description='Report guid references that no .meta file declares.')
    p.add_argument('root', nargs='?', default='.',
                   help='Unity project folder (default: .)')
    p.add_argument('--also', action='append', default=[], metavar='DIR',
                   help='also collect .meta files under DIR (repeatable), '
                        'e.g. Library/PackageCache')
    p.add_argument('--ignore-file', metavar='FILE',
                   help='guids to skip, one per line (default: <root>/.guidignore)')
    p.add_argument('--json', action='store_true',
                   help='print JSON instead of a table')
    p.add_argument('--no-fail', action='store_true',
                   help='exit 0 even when something is missing')
    p.add_argument('--version', action='version',
                   version='guidlint ' + __version__)
    return p


def rel(path, root):
    try:
        out = os.path.relpath(path, root)
    except ValueError:
        return path.replace(os.sep, '/')
    return out.replace(os.sep, '/')


def print_report(root, res, out):
    out.write('%d guids declared by .meta files\n' % res.declared)
    out.write('%d references in %d text assets\n' % (res.references, res.files))
    if not res.missing:
        out.write('\nnothing missing\n')
        return
    n = len(res.missing)
    out.write('\nmissing: %d %s referenced but never declared:\n' % (
        n, 'guid' if n == 1 else 'guids'))
    for guid in sorted(res.missing):
        out.write('\n  %s\n' % guid)
        for path, lineno in res.missing[guid]:
            out.write('    %s:%d\n' % (rel(path, root), lineno))


def main(argv=None):
    args = build_parser().parse_args(argv)
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        sys.stderr.write('guidlint: not a directory: %s\n' % args.root)
        return 2

    ignore_file = args.ignore_file or os.path.join(root, '.guidignore')
    ignore = core.load_ignore(ignore_file)

    extra = [os.path.abspath(p) for p in args.also]
    for path in extra:
        if not os.path.isdir(path):
            sys.stderr.write('guidlint: --also is not a directory: %s\n' % path)
            return 2

    res = core.scan(root, extra, ignore)

    if args.json:
        payload = {
            'declared': res.declared,
            'references': res.references,
            'files': res.files,
            'missing': {
                guid: ['%s:%d' % (rel(path, root), lineno)
                       for path, lineno in places]
                for guid, places in res.missing.items()
            },
        }
        sys.stdout.write(json.dumps(payload, indent=2, sort_keys=True) + '\n')
    else:
        print_report(root, res, sys.stdout)

    if res.missing and not args.no_fail:
        return 1
    return 0
