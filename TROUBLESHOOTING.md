# Troubleshooting — lcert-build

## `BuildError: no preregistration`

Call `.preregister({...})` with the criteria you declared before measuring. Pass `{}` if you truly
had none — the point is that it is explicit rather than absent.

## `VacuousBundle: this bundle certifies nothing`

No certificates were added, so there is no claim to check. `build(allow_vacuous=True)` if a bundle
that certifies nothing is genuinely what you want; the verdict is then `VERIFIED-VACUOUS`, which
says so.

## `BuildError: the bundle just written verifies as REFUTED, not VERIFIED`

`build()` verifies what it wrote. This is a bug in the producer — either yours or this package's —
and the verifier's errors are appended to the message. Finding out at the consumer would be too
late.

If you are *deliberately* producing a failing bundle for a test, pass `expect="REFUTED"`.

## `ValueError: locus 3: lo 2.0 > hi 1.0 encloses nothing`

An inverted interval. Usually the arguments are the wrong way round, or a subtraction produced a
negative width.

## The bundle verifies but `admit` is False and I expected True

Then a locus does not clear the threshold, which is a result and not an error. The bundle is
*honest* about non-admission and still verifies — a certificate recording a rejection is a valid
certificate.

`lcert-verify <bundle> <anchor> --explain` shows which loci and by how much.

## A locus exactly on the threshold is counted as violating

Deliberate. Zero margin is not margin; the comparison is `<= 0`.

## `lcert-build boundary` fails

This package has grown a numerical model — an import of numpy/scipy/torch, or a function named
like one. That is the moat boundary and it is meant to fail loudly. If the flagged name is a false
positive, the honest fix is to rename it, not to widen the guard.

## `AttributeError: module 'lcert_verify' has no attribute 'interval_bound_cert'`

An old `lcert-verify` is installed. Dependencies are pinned to `@main` by direct reference, so:

```bash
pip install --upgrade --force-reinstall \
  "lcert-verify @ git+https://github.com/nickharris808/lcert-verify.git@main"
```

## `ResolutionImpossible` installing alongside another package here

Two packages pinning the same dependency with URLs that differ at all — even by a `.git` — are two
sources for one name as far as pip is concerned. Every direct reference in this portfolio must be
exactly `git+https://github.com/nickharris808/<name>.git@main`.

---

*Still stuck? Open an issue with the traceback and the `Bundle(...)` chain.*
