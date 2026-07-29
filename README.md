# lcert-build

[![ci](https://github.com/nickharris808/lcert-build/actions/workflows/ci.yml/badge.svg)](https://github.com/nickharris808/lcert-build/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.9+-blue)
![tests](https://img.shields.io/badge/tests-85%20passing-brightgreen)

**Produce certificates from your own analysis.** The rest of this toolkit checks
certificates; this is the part that makes one.

A tool that computes a bound and writes down `PASS` has produced a string. `lcert-build`
assembles that same result into an [LCERT-1](https://github.com/nickharris808/lcert-verify) bundle:
the numbers, the threshold, the criteria you declared beforehand, your evidence, and a commitment
spine over all of it — so a third party re-derives the verdict instead of believing it.

Nothing in it is lithography-specific. If your analysis produces intervals — thermal, timing,
DRC, a model evaluation, a numerical bound of any kind — it can emit certificates.

## Install

```bash
pip install "lcert-build @ git+https://github.com/nickharris808/lcert-build.git@main"
```

Not on PyPI yet, so installs use a PEP 508 direct reference. It works today.

## 30-second quickstart

```python
from lcert_build import Bundle

path, anchor = (
    Bundle("out/thermal")
    .preregister({"criterion": "junction temperature stays below 85 C"})
    .bound("hotspots", quantity="junction temperature", unit="K",
           threshold=358.15, direction="below",
           loci=[(340.0, 351.2), (338.4, 349.9)])
    .build()
)
print(anchor)     # publish this somewhere the bundle is not
```

```bash
lcert-verify out/thermal $ANCHOR      # VERDICT: VERIFIED
```

## Worked example

```python
from pathlib import Path
from tempfile import mkdtemp

import lcert_verify as V

from lcert_build import Bundle

out = Path(mkdtemp()) / "thermal"

# Your solver produced these. Round them OUTWARD: a bound that is not sound is a
# certificate that verifies and is still wrong, and no verifier can tell.
hotspots = [(340.0, 351.2), (338.4, 349.9), (344.1, 355.0)]

path, anchor = (
    Bundle(out)
    .preregister({"criterion": "junction temperature stays below 85 C",
                  "declared": "before the solver ran"})
    .bound("hotspots", quantity="junction temperature", unit="K",
           threshold=358.15, direction="below", loci=hotspots)
    .kpi("mesh_cells", 1_284_000)
    .build()
)

# Now be the consumer: nothing above is trusted, only the bytes and the anchor.
res = V.verify_bundle(path, anchor)
print(f"verdict      : {res['verdict']}")
print(f"certificates : {res['n_certificates']}")
print(f"gated loci   : {res['n_gated_loci']}")

# Without the anchor there is nothing to assert, so it abstains.
print(f"no anchor    : {V.verify_bundle(path)['verdict']}")
```

```
verdict      : VERIFIED
certificates : 1
gated loci   : 3
no anchor    : UNVERIFIED
```

That is [`examples/thermal.py`](examples/thermal.py) verbatim; a test runs it and checks this
output, so it cannot rot.

## What it will not let you do

| You did | What happens |
|---|---|
| Forgot to preregister | **Refused.** Criteria written after the result mean nothing. Pass `{}` if you truly had none — but say so. |
| Added no certificates | **Refused** as vacuous. Pass `allow_vacuous=True` if certifying nothing is intended. |
| Wrote a bundle that does not verify | **Raised at build time.** `build()` verifies what it just wrote. Finding out at the consumer is too late. |
| Reused a certificate name | **Refused.** Duplicate names make failures unattributable. |
| Gave an interval with `lo > hi` | **Refused.** It encloses nothing. |

## Honest scope — what this proves, and what it does not

**Rounding outward is your job, and it is the load-bearing one.** If your intervals are not a
sound enclosure of the real quantity, this produces a certificate that verifies and is still
wrong. No verifier can tell, and none of them claim to. What a certificate proves is that *the
verdict follows from the numbers* — not that the numbers describe reality.

That is the honest limit of the whole idea, and it is worth being blunt about rather than
letting a green check mark imply otherwise.

| | |
|---|---|
| **Proves** | the bundle is well formed, the recorded verdict follows from the recorded numbers, and the criteria were declared before the result |
| **Does NOT prove** | that your intervals are a sound enclosure of the real quantity — that is your analysis, your model and your instruments, and no verifier can check it |
| **Does NOT do** | any physics. It records analysis; it does not perform it, and `lcert-build boundary` fails the build if that ever changes |

## It computes nothing, and that is a test

This package records analysis; it does not perform it. Producing a physically meaningful bound is
the hard part and it stays yours.

```bash
lcert-build boundary
# clean: lcert-build records analysis, it does not perform it
```

`lcert_build.scan()` walks this package's own source and fails on an import of `numpy`, `scipy`,
`torch` and friends, or on a function named like a physical model. `test_this_package_computes_nothing`
runs it on every commit, and `test_the_boundary_check_has_teeth` asserts the guard can actually
fail. The boundary is enforced, not remembered.

## The certificate kind

`bound()` emits **LCERT-BOUND-1**, the domain-agnostic kind: per-locus intervals, a threshold, and
which side of it is safe. The verifier recomputes admission from those numbers and rejects any
recorded claim more favourable than the re-derivation — overstating your margin is caught, and
understating it is allowed, because conservatism is not a lie.

`gate()` emits the lithography stochastic-gate kind, for callers who want it.

Both are re-derived by [lcert-verify](https://github.com/nickharris808/lcert-verify) in Python and
by [lcert-verify-web](https://github.com/nickharris808/lcert-verify-web) in JavaScript, and a
conformance suite checks the two agree.

## Licence

Apache-2.0.

## Licence, citation, contributing

Apache-2.0 — see [LICENSE](LICENSE). If you use this, please cite it:
[CITATION.cff](CITATION.cff).

The most valuable contribution is **a forgery this project fails to catch** —
see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[portfolio-wide guide](https://github.com/nickharris808/certified-oss/blob/main/CONTRIBUTING.md).

---

**A recorded verdict is a claim to be checked, never an input to be trusted.** Nine repositories are built on it.

The whole story, and the objections answered, live at
**[certified-oss](https://github.com/nickharris808/certified-oss)**.

## Documentation

- **[TUTORIAL.md](TUTORIAL.md)** — a worked walkthrough
- **[CLI.md](CLI.md)** — every flag, generated from the parser
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** — the errors you will actually hit
- **[PERFORMANCE.md](PERFORMANCE.md)** — measured, including what was not optimised
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — Contributing

Portfolio-wide: **[Tutorial](https://github.com/nickharris808/certified-oss/blob/main/TUTORIAL.md)**
· **[Concepts](https://github.com/nickharris808/certified-oss/blob/main/CONCEPTS.md)**
· **[FAQ](https://github.com/nickharris808/certified-oss/blob/main/FAQ.md)**
· **[Architecture](https://github.com/nickharris808/certified-oss/blob/main/ARCHITECTURE.md)**
· **[API reference](https://nickharris808.github.io/certified-oss/api/)**

## Licence, citation, contributing

Apache-2.0 — see [LICENSE](LICENSE). If you use this, please cite it:
[CITATION.cff](CITATION.cff).

The most valuable contribution is **a forgery this project fails to catch** —
see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[portfolio-wide guide](https://github.com/nickharris808/certified-oss/blob/main/CONTRIBUTING.md).

---

**A recorded verdict is a claim to be checked, never an input to be trusted.**

`lcert-build` is one of nine repositories built on that. The whole story, and the objections answered,
live at **[certified-oss](https://github.com/nickharris808/certified-oss)** — start there if this
is the first one you have opened.
