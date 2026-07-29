# Tutorial — lcert-build

Turn whatever your analysis produces into a certificate a stranger can re-derive.

## Install

```bash
pip install "lcert-build @ git+https://github.com/nickharris808/lcert-build.git@main"
lcert-build demo
```

## 1. The shape of a certificate

You supply, per locus, an **interval** that provably contains the real value; a threshold; and
which side of it is safe. `lcert-build` derives the admission verdict from those and assembles the
commitment spine around them.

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
```

Nothing about this is lithography-specific. Thermal, timing, DRC, an ML evaluation — if your
analysis produces bounds, it can emit certificates.

## 2. Round outward. This is the part you cannot delegate

An interval that is tight and wrong produces a certificate that **verifies and is still wrong**.
No verifier can tell, and none claim to. What a certificate proves is that the verdict follows
from the numbers — not that the numbers describe reality.

If your solver reports a value with an error estimate, widen by the estimate and then by a margin
for the arithmetic. If it reports samples, you do not have an enclosure and you should say so
rather than manufacture one.

## 3. Preregister, and attach the evidence

```python
Bundle("out/run")
    .preregister({"criteria": criteria, "declared": "before the solver ran"})
    .bound(...)
    .evidence("solver.log")
    .kpi("mesh_cells", 1_284_000)
    .build()
```

The preregistration is manifest-covered, so criteria cannot be edited afterwards without
detection. Evidence files are covered by the Merkle root — nobody re-derives anything *from* them,
but a human investigating has the trail and cannot be handed a swapped one.

KPIs are **reported, not certified**: committed so they cannot be edited, carrying no proof
obligation. Nothing is admitted on the strength of one.

## 4. What it refuses

| You did | What happens |
|---|---|
| Forgot to preregister | **Refused.** Criteria written after the result mean nothing. Pass `{}` if you truly had none — but say so. |
| Added no certificates | **Refused** as vacuous. `allow_vacuous=True` if intended. |
| Wrote a bundle that does not verify | **Raised at build time.** `build()` verifies what it wrote. |
| Reused a certificate name | **Refused.** Duplicates make failures unattributable. |
| Gave an interval with `lo > hi` | **Refused.** It encloses nothing. |

## 5. Publish the anchor apart from the bundle

`build()` returns `(path, anchor)`. **Publish the anchor somewhere the bundle is not** — a signed
report, a repository variable, a separate channel. A bundle carrying its own fingerprint proves
nothing, because anyone who edits the bundle recomputes it.

```bash
lcert-verify out/thermal $ANCHOR    # VERIFIED
lcert-verify out/thermal            # UNVERIFIED — abstains, exit 4
```

## 6. It computes nothing, and that is a test

```bash
lcert-build boundary
# clean: lcert-build records analysis, it does not perform it
```

`scan()` walks this package's own source and fails on an import of `numpy`, `scipy`, `torch` and
friends, or a function named like a physical model. A test runs it on every commit, and another
asserts the guard can actually fail.

Producing a physically meaningful bound is the hard part, and it stays yours.

---

*See [CLI.md](CLI.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md), and
[certified-oss](https://github.com/nickharris808/certified-oss).*
