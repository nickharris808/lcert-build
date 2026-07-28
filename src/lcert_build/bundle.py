"""Build LCERT-1 certificate bundles from your own analysis.

Everything else in this toolkit *consumes* certificates. This produces them, so
that a checker you already have — thermal, timing, DRC, model evaluation,
anything that computes a bound — can emit results a third party re-derives
without trusting you.

**What this does not do, on purpose.** It computes no physics and no bounds. You
supply the intervals; this assembles the commitment spine around them and derives
the admission verdict from your numbers. That boundary is not a promise, it is
:func:`lcert_build.assert_no_analysis` and a test that runs it over this package.

The one opinionated behaviour: :meth:`Bundle.build` **verifies what it just
wrote** and raises if the result is not what you asked for. Writing a bundle that
does not verify is always a bug, and finding out at the consumer is too late.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import lcert_verify as L

__all__ = ["Bundle", "BuildError", "VacuousBundle"]


class BuildError(RuntimeError):
    """The bundle could not be built, or did not verify once built."""


class VacuousBundle(BuildError):
    """The bundle certifies nothing, and that was not declared as intended."""


class Bundle:
    """A bundle under construction.

    ::

        Bundle("out/thermal")
            .preregister({"criterion": "Tj stays below 85 C"})
            .bound("hotspots", quantity="junction temperature", unit="K",
                   threshold=358.15, direction="below", loci=intervals)
            .evidence("solver.log")
            .build()
    """

    def __init__(self, path, *, seed: int = 149):
        self.path = Path(path)
        self.seed = int(seed)
        self._prereg: Optional[Dict[str, Any]] = None
        self._bounds: List[Dict] = []
        self._gates: List[Dict] = []
        self._kpis: List[Dict] = []
        self._files: Dict[str, Path] = {}
        self._names: set = set()

    # -- declaration ----------------------------------------------------------

    def preregister(self, criteria: Dict[str, Any]) -> "Bundle":
        """Record what you declared *before* measuring.

        Not decoration. A bundle whose acceptance criteria were written after the
        result is a bundle whose criteria mean nothing, and the preregistration is
        manifest-covered so it cannot be edited afterwards without detection.
        """
        if self._prereg is not None:
            raise BuildError("preregister() was already called; declaring the "
                             "criteria twice defeats the point of declaring them")
        if not isinstance(criteria, dict):
            raise BuildError("preregistration must be a JSON object")
        try:
            json.dumps(criteria, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise BuildError(f"preregistration is not JSON-serialisable: {exc}") from exc
        self._prereg = dict(criteria)
        return self

    def bound(self, name: str, *, quantity: str, unit: str, threshold: float,
              direction: str, loci: Iterable[Sequence[float]],
              evidence: str = "") -> "Bundle":
        """Add an interval-bound certificate.

        ``loci`` is an iterable of ``(lo, hi)`` pairs: **your** outward-rounded
        enclosure of ``quantity`` at each locus. ``direction`` is ``"below"`` or
        ``"above"``.

        If your intervals are not a sound enclosure, this produces a certificate
        that verifies and is still wrong — no verifier can tell, and none claims
        to. Rounding outward is your job and it is the load-bearing one.
        """
        self._claim_name(name)
        pairs = [(float(a), float(b)) for a, b in loci]
        self._bounds.append(L.interval_bound_cert(
            name, quantity=quantity, unit=unit, threshold=float(threshold),
            direction=direction, loci=pairs, evidence=evidence))
        return self

    def gate(self, name: str, **kw) -> "Bundle":
        """Add a lithography stochastic-gate certificate (LCERT-GATE)."""
        self._claim_name(name)
        self._gates.append(L.gate_cert(name, **kw))
        return self

    def kpi(self, key: str, value: Any) -> "Bundle":
        """Record a number that is *reported*, not certified.

        KPIs are committed so they cannot be edited after the fact, but they carry
        no proof obligation. Nothing is admitted on the strength of one.
        """
        self._kpis.append({"key": str(key), "value": value})
        return self

    def evidence(self, src, name: str = "") -> "Bundle":
        """Attach a file — a log, a mesh, a model — under the manifest.

        The bytes are covered by the Merkle root, so the evidence cannot be
        swapped after the fact. Nobody re-derives anything *from* it; it is there
        so a human investigating a certificate has the trail.
        """
        src = Path(src)
        if not src.is_file():
            raise BuildError(f"evidence file not found: {src}")
        rel = name or f"evidence/{src.name}"
        if rel in self._files:
            raise BuildError(f"two evidence files claim the path {rel!r}")
        self._files[rel] = src
        return self

    # -- construction ---------------------------------------------------------

    def build(self, *, allow_vacuous: bool = False,
              expect: str = "VERIFIED") -> Tuple[Path, str]:
        """Write the bundle, verify it, and return ``(path, fingerprint)``.

        The fingerprint is the trust anchor: publish it somewhere the bundle is
        not, because a bundle that carries its own anchor proves nothing.

        Raises unless the verdict is ``expect``. Pass ``expect="REFUTED"`` if you
        are deliberately producing a failing bundle — for a test, say — and
        ``allow_vacuous=True`` if certifying nothing is genuinely intended.
        """
        if self._prereg is None:
            raise BuildError(
                "no preregistration. Call preregister({...}) with the criteria "
                "you declared before measuring — an empty dict if you truly had "
                "none, but say so explicitly.")
        n_certs = len(self._bounds) + len(self._gates)
        if n_certs == 0 and not allow_vacuous:
            raise VacuousBundle(
                "this bundle certifies nothing: no certificates were added, so "
                "there is no claim to check. Pass allow_vacuous=True if that is "
                "intended.")

        L.make_bundle(self.path, gate_certs=self._gates,
                      interval_bound_certs=self._bounds, kpis=self._kpis,
                      prereg=self._prereg, seed=self.seed,
                      payload_files={k: str(v) for k, v in self._files.items()})
        fingerprint = L.bundle_fingerprint(self.path)
        res = L.verify_bundle(self.path, fingerprint, require_certs=not allow_vacuous)
        if res["verdict"] != expect:
            raise BuildError(
                f"the bundle just written verifies as {res['verdict']}, not "
                f"{expect}. This is a bug in the producer, not in the consumer.\n"
                + "\n".join(f"  - {e}" for e in res["errors"]))
        return self.path, fingerprint

    def _claim_name(self, name: str) -> None:
        if not name or not str(name).strip():
            raise BuildError("every certificate needs a name; an anonymous "
                             "certificate cannot be pointed at when it fails")
        if name in self._names:
            raise BuildError(f"certificate name {name!r} is already used — "
                             f"duplicate names make failures unattributable")
        self._names.add(name)
