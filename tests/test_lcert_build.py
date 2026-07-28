"""lcert-build: the producer must not be able to write a bundle that lies.

Two properties carry this package. A bundle that does not verify is never
written silently, and the package cannot grow into an analysis tool without a
test going red.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import lcert_verify as V
import pytest

from lcert_build import ANALYSIS_MODULES, Bundle, BuildError, VacuousBundle, scan

HOTSPOTS = [(340.0, 351.2), (338.4, 349.9)]


def _built(tmp_path, **kw):
    return (Bundle(tmp_path / "b")
            .preregister({"criterion": "Tj below 85 C"})
            .bound("hotspots", quantity="junction temperature", unit="K",
                   threshold=358.15, direction="below", loci=HOTSPOTS, **kw)
            .build())


# ---------------------------------------------------------------- the happy path

def test_a_built_bundle_verifies_for_a_stranger(tmp_path):
    path, anchor = _built(tmp_path)
    res = V.verify_bundle(path, anchor)
    assert res["verdict"] == "VERIFIED"
    assert res["n_certificates"] == 1 and res["n_gated_loci"] == 2


def test_the_anchor_is_the_fingerprint_of_what_was_written(tmp_path):
    path, anchor = _built(tmp_path)
    assert anchor == V.bundle_fingerprint(path)
    assert V.verify_bundle(path, "ab" * 32)["verdict"] == "REFUTED"


def test_without_the_anchor_it_abstains(tmp_path):
    path, _ = _built(tmp_path)
    assert V.verify_bundle(path)["verdict"] == "UNVERIFIED"


def test_kpis_and_evidence_are_committed(tmp_path):
    log = tmp_path / "solver.log"
    log.write_text("iterations: 412\n")
    path, anchor = (Bundle(tmp_path / "b")
                    .preregister({"c": 1})
                    .bound("h", quantity="q", unit="u", threshold=1.0,
                           direction="below", loci=[(0.0, 0.5)])
                    .kpi("mesh_cells", 1284000)
                    .evidence(log)
                    .build())
    b = json.loads((path / "bundle.json").read_text())
    assert {"key": "mesh_cells", "value": 1284000} in b["kpis"]
    assert "evidence/solver.log" in b["manifest"]
    # and editing the evidence breaks the bundle
    (path / "evidence" / "solver.log").write_text("iterations: 999\n")
    assert V.verify_bundle(path, anchor)["verdict"] == "REFUTED"


def test_a_violating_bound_is_reported_not_hidden(tmp_path):
    with pytest.raises(BuildError, match="verifies as VERIFIED, not REFUTED"):
        (Bundle(tmp_path / "x").preregister({})
         .bound("h", quantity="q", unit="u", threshold=1.0, direction="below",
                loci=[(2.0, 3.0)])
         .build(expect="REFUTED"))
    # the bundle is honest: it records non-admission, and still verifies
    path, anchor = (Bundle(tmp_path / "y").preregister({})
                    .bound("h", quantity="q", unit="u", threshold=1.0,
                           direction="below", loci=[(2.0, 3.0)])
                    .build())
    b = json.loads((path / "bundle.json").read_text())
    assert b["interval_bound_certs"][0]["recorded"]["admit"] is False
    assert V.verify_bundle(path, anchor)["verdict"] == "VERIFIED"


# ---------------------------------------------------------------- refusals

def test_a_bundle_certifying_nothing_is_refused(tmp_path):
    with pytest.raises(VacuousBundle, match="certifies nothing"):
        Bundle(tmp_path / "b").preregister({}).build()


def test_a_vacuous_bundle_is_allowed_when_asked_for(tmp_path):
    path, anchor = Bundle(tmp_path / "b").preregister({}).build(
        allow_vacuous=True, expect="VERIFIED-VACUOUS")
    assert V.verify_bundle(path, anchor, require_certs=False)["ok"]


def test_building_without_preregistering_is_refused(tmp_path):
    with pytest.raises(BuildError, match="no preregistration"):
        (Bundle(tmp_path / "b")
         .bound("h", quantity="q", unit="u", threshold=1.0, direction="below",
                loci=[(0.0, 0.5)])
         .build())


def test_preregistering_twice_is_refused(tmp_path):
    b = Bundle(tmp_path / "b").preregister({"a": 1})
    with pytest.raises(BuildError, match="already called"):
        b.preregister({"a": 2})


def test_unserialisable_criteria_are_refused_at_declaration(tmp_path):
    with pytest.raises(BuildError, match="not JSON-serialisable"):
        Bundle(tmp_path / "b").preregister({"when": object()})
    with pytest.raises(BuildError, match="not JSON-serialisable"):
        Bundle(tmp_path / "c").preregister({"x": float("nan")})


def test_duplicate_certificate_names_are_refused(tmp_path):
    b = Bundle(tmp_path / "b").preregister({}).bound(
        "h", quantity="q", unit="u", threshold=1.0, direction="below", loci=[(0.0, 0.5)])
    with pytest.raises(BuildError, match="already used"):
        b.bound("h", quantity="q", unit="u", threshold=1.0, direction="below",
                loci=[(0.0, 0.5)])


def test_an_anonymous_certificate_is_refused(tmp_path):
    with pytest.raises(BuildError, match="needs a name"):
        Bundle(tmp_path / "b").preregister({}).bound(
            "  ", quantity="q", unit="u", threshold=1.0, direction="below",
            loci=[(0.0, 0.5)])


def test_missing_evidence_is_reported_at_the_call_site(tmp_path):
    with pytest.raises(BuildError, match="evidence file not found"):
        Bundle(tmp_path / "b").evidence(tmp_path / "nope.log")


def test_colliding_evidence_paths_are_refused(tmp_path):
    a, b = tmp_path / "a.log", tmp_path / "b.log"
    a.write_text("x")
    b.write_text("y")
    bundle = Bundle(tmp_path / "out").evidence(a, "e/log")
    with pytest.raises(BuildError, match="claim the path"):
        bundle.evidence(b, "e/log")


def test_an_unsound_interval_is_refused_at_source(tmp_path):
    with pytest.raises(ValueError, match="encloses nothing"):
        Bundle(tmp_path / "b").preregister({}).bound(
            "h", quantity="q", unit="u", threshold=1.0, direction="below",
            loci=[(3.0, 1.0)])


# ---------------------------------------------------------------- the boundary

def test_this_package_computes_nothing():
    """The moat boundary, enforced rather than promised."""
    import lcert_build
    assert scan(Path(lcert_build.__file__).parent) == []


def test_the_boundary_check_has_teeth(tmp_path):
    """A guard that cannot fail is not a guard."""
    fake = tmp_path / "pkg"
    fake.mkdir()
    (fake / "m.py").write_text("import numpy\n\n\ndef convolve():\n    pass\n")
    problems = scan(fake)
    assert any("numpy" in p for p in problems)
    assert any("convolve" in p for p in problems)


def test_the_forbidden_list_covers_the_obvious_suspects():
    for m in ("numpy", "scipy", "torch"):
        assert m in ANALYSIS_MODULES


# ---------------------------------------------------------------- CLI + example

def test_cli_demo_builds_something_that_verifies(tmp_path):
    out = tmp_path / "demo"
    r = subprocess.run([sys.executable, "-m", "lcert_build.cli", "demo", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    anchor = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("anchor")][0]
    assert V.verify_bundle(out, anchor)["verdict"] == "VERIFIED"


def test_cli_boundary_reports_clean():
    r = subprocess.run([sys.executable, "-m", "lcert_build.cli", "boundary"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "does not perform it" in r.stdout


def test_the_readme_example_runs_and_prints_what_the_readme_says():
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(root / "examples" / "thermal.py")],
                       capture_output=True, text=True, cwd=root)
    assert r.returncode == 0, r.stderr
    readme = (root / "README.md").read_text()
    for line in ("verdict      : VERIFIED", "certificates : 1",
                 "gated loci   : 3", "no anchor    : UNVERIFIED"):
        assert line in r.stdout, r.stdout
        assert line in readme, f"README does not show: {line}"


def test_the_readme_shows_the_example_verbatim():
    root = Path(__file__).resolve().parents[1]
    body = (root / "examples" / "thermal.py").read_text().split('"""\n', 2)[-1].strip()
    assert body in (root / "README.md").read_text()
