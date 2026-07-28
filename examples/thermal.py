"""Certify a thermal margin, then verify it as a stranger would.

Run it:  python examples/thermal.py

The intervals below stand in for whatever your analysis produces. Nothing in
lcert-build computed them — that is the point.
"""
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
