# unity-guid-lint

Find guid references in a Unity project that no `.meta` file declares.

```
$ python -m guidlint .
412 guids declared by .meta files
1873 references in 64 text assets

missing: 1 guid referenced but never declared:

  5f0c1f9a0a3c4a26a4e0f2f9bd1d6a11
    Assets/Scenes/Main.unity:1184
    Assets/Scenes/Main.unity:1192
```

Exit code is 1 when something is missing, so it can go into a pre-commit hook or a CI
step as it is.

## Why this exists

I get scenes and prefabs from people who delete a script folder "to tidy up". The
inspector then says `Missing (Mono Script)` and nothing else. The only trace left in
the file is a guid:

```yaml
m_Script: {fileID: 11500000, guid: 5f0c1f9a0a3c4a26a4e0f2f9bd1d6a11, type: 3}
```

Grepping for that guid tells you which prefab it is in, but not which object, and on a
scene with four hundred objects that means clicking through the hierarchy until
something looks broken. This does the grep over the whole project in one pass and
prints every place that points at nothing, before the editor is even open.

## What it does

- reads the `guid:` line of every `*.meta` file under the root
- scans text assets (`*.unity`, `*.prefab`, `*.asset`, `*.mat`, `*.controller`,
  `*.anim`, ...) for `guid: <32 hex>`
- reports guids that are referenced but not declared, grouped by guid, with file and line
- skips Unity's two built-in guids (`0000000000000000e000000000000000`,
  `0000000000000000f000000000000000`)
- `--also DIR` adds `.meta` files from outside the tree - in practice
  `Library/PackageCache`, where package scripts live
- `.guidignore` in the root (one guid per line, `#` comments) marks guids as known
- `--json` for a machine reading the result, `--no-fail` to always exit 0

## What it does not do

- it does not fix anything. No file is ever written.
- it does not resolve `fileID`, so it cannot tell you which object holds the reference,
  only the file and the line.
- text assets only. A project that still serializes to binary has nothing to scan.
- `Library/`, `Temp/`, `obj/` and `Logs/` are skipped. Scripts that come from a package
  therefore look missing until `--also Library/PackageCache` is passed.
- a guid declared outside the walked roots is a false positive. That is what `--also`
  and `.guidignore` are for.
- two `.meta` files with the same guid (it happens after a bad merge) are not reported.
  The last one walked wins silently, and the tool does not warn about the duplicate.
- no Addressables, no asset bundle layout, no reference counts. It is grep with a little
  bookkeeping around it.

## Usage

No dependencies, Python 3.6+.

```
python -m guidlint [root]
python -m guidlint . --also Library/PackageCache
python -m guidlint . --json --no-fail
python -m guidlint . --ignore-file .guidignore
```

## Tests

```
python -m unittest discover -s tests -v
```

Sixteen tests, no fixtures checked in - each one writes a tiny project into a temp
folder and scans it.

## License

MIT
