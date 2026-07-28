"""``lcert-build demo|boundary``."""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from .boundary import scan
from .bundle import Bundle


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="lcert-build",
        description="Produce LCERT-1 certificate bundles from your own analysis.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="build and verify a thermal-margin bundle")
    d.add_argument("out", nargs="?", default="")

    sub.add_parser("boundary",
                   help="check this package computes nothing (the moat boundary)")

    a = ap.parse_args(argv if argv is not None else sys.argv[1:])

    if a.cmd == "boundary":
        problems = scan(Path(__file__).resolve().parent)
        if problems:
            for p in problems:
                print(f"  {p}", file=sys.stderr)
            print("lcert-build has grown a numerical model.", file=sys.stderr)
            return 1
        print("clean: lcert-build records analysis, it does not perform it")
        return 0

    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="lcert-")) / "demo"
    path, fingerprint = (
        Bundle(out)
        .preregister({"criterion": "junction temperature stays below 85 C",
                      "declared": "before the solver ran"})
        .bound("hotspots", quantity="junction temperature", unit="K",
               threshold=358.15, direction="below",
               loci=[(340.0, 351.2), (338.4, 349.9), (344.1, 355.0)],
               evidence="thermal solver, outward-rounded")
        .kpi("mesh_cells", 1_284_000)
        .build())
    print(f"wrote    {path}")
    print(f"anchor   {fingerprint}")
    print("verify   lcert-verify " + str(path) + " " + fingerprint)
    print()
    print("Publish the anchor somewhere the bundle is not. A bundle carrying its")
    print("own anchor proves nothing.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
