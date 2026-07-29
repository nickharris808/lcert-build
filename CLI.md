# CLI reference — `lcert-build`

**The command listings below are generated.** Run `python gen_cli_docs.py` after changing any
argument; a test fails if they are stale.

## Top level

```
usage: lcert-build [-h] {demo,boundary} ...

Produce LCERT-1 certificate bundles from your own analysis.

positional arguments:
  {demo,boundary}
    demo           build and verify a thermal-margin bundle
    boundary       check this package computes nothing (the moat boundary)

options:
  -h, --help       show this help message and exit
```

## `lcert-build demo`

```
usage: lcert-build demo [-h] [out]

positional arguments:
  out

options:
  -h, --help  show this help message and exit
```

## `lcert-build boundary`

```
usage: lcert-build boundary [-h]

options:
  -h, --help  show this help message and exit
```

## Exit codes

Every command in this toolkit uses the same taxonomy, so a caller can branch on it:

| Code | Meaning |
|---|---|
| `0` | verified / sealed / equivalent — the check was made and it stood |
| `1` | refuted by re-derivation |
| `2` | refuted on integrity: fingerprint, manifest, root, commitment |
| `3` | vacuous — nothing was certified |
| `4` | **abstained** — the evidence for an assertion is absent |
| `5` | usage error — not a verdict at all |

`4` is the one worth wiring up. It is not a failure of the artifact; it means nothing was
established, and treating it as a pass is the failure this toolkit exists to prevent.

---

*Part of [certified-oss](https://github.com/nickharris808/certified-oss).*
