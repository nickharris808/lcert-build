# Contributing to lcert-build

This package is part of [certified-oss][p]. **The portfolio-wide guide is
[CONTRIBUTING.md][c] and it is the one to read** — it covers the rules that are not negotiable,
how to install packages that depend on each other, and what kind of contribution is most wanted
(a forgery this project fails to catch).

What is specific to this package:

- **This package must not compute anything.** `lcert-build boundary` walks its own source and
  fails on an import of numpy/scipy/torch or a function named like a physical model. If your change
  trips it, rename rather than widening the guard.
- **`build()` must keep verifying what it wrote.** Writing a bundle that does not verify is always
  a bug, and finding out at the consumer is too late.

## Working on it

```bash
pip install -e ".[test]"
pytest -q
ruff check .
```

## Licence

Apache-2.0. By contributing you agree your contribution is licensed the same way.

[p]: https://github.com/nickharris808/certified-oss
[c]: https://github.com/nickharris808/certified-oss/blob/main/CONTRIBUTING.md
