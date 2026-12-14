import argparse
import os
import sys

from . import scan as core


def build_parser():
    p = argparse.ArgumentParser(
        prog='guidlint',
        description='Report guid references that no .meta file declares.')
    p.add_argument('root', nargs='?', default='.',
                   help='Unity project folder (default: .)')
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
    res = core.scan(root)
    print_report(root, res, sys.stdout)
    if res.missing:
        return 1
    return 0
