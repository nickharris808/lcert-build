"""The adversarial suite for lcert-build.

Oracle: the producer must never write a bundle that does not verify, never accept
an input that would make a certificate meaningless, and never grow the ability to
compute the thing it is recording.
"""
from __future__ import annotations

import json

import lcert_verify as V
import pytest

from lcert_build import Bundle, BuildError, VacuousBundle, scan


# ============================================================ 1. MALFORMED INPUT

@pytest.mark.parametrize("loci", [
    [(1.0, 0.0)], [(0.0, 1.0), (2.0, 1.0)], [("a", "b")], [(None, 1.0)],
    [(0.0,)], [()], [(0.0, 1.0, 2.0, 3.0)],
])
def test_a_malformed_locus_is_refused_at_the_call_site(tmp_path, loci):
    with pytest.raises((ValueError, TypeError, IndexError)):
        Bundle(tmp_path / "b").preregister({}).bound(
            "x", quantity="q", unit="u", threshold=1.0, direction="below", loci=loci)


@pytest.mark.parametrize("direction", ["", "BELOW", "under", None, 5, "below "])
def test_an_unknown_direction_is_refused(tmp_path, direction):
    with pytest.raises((ValueError, TypeError)):
        Bundle(tmp_path / "b").preregister({}).bound(
            "x", quantity="q", unit="u", threshold=1.0, direction=direction,
            loci=[(0.0, 0.5)])


@pytest.mark.parametrize("criteria", [
    None, [], "a string", 5, {"x": object()}, {"x": float("nan")},
    {"x": float("inf")},
])
def test_unusable_criteria_are_refused_at_declaration(tmp_path, criteria):
    with pytest.raises(BuildError):
        Bundle(tmp_path / "b").preregister(criteria)


@pytest.mark.parametrize("name", ["", " ", "\n", "\t", None])
def test_an_anonymous_certificate_is_refused(tmp_path, name):
    with pytest.raises((BuildError, TypeError, AttributeError)):
        Bundle(tmp_path / "b").preregister({}).bound(
            name, quantity="q", unit="u", threshold=1.0, direction="below",
            loci=[(0.0, 0.5)])


# ============================================================ 2. EMPTY / DEGENERATE

def test_a_bundle_certifying_nothing_is_refused(tmp_path):
    with pytest.raises(VacuousBundle):
        Bundle(tmp_path / "b").preregister({}).build()


def test_building_without_preregistering_is_refused(tmp_path):
    with pytest.raises(BuildError, match="no preregistration"):
        Bundle(tmp_path / "b").bound(
            "x", quantity="q", unit="u", threshold=1.0, direction="below",
            loci=[(0.0, 0.5)]).build()


def test_a_certificate_with_no_loci_does_not_admit(tmp_path):
    path, anchor = (Bundle(tmp_path / "b").preregister({})
                    .bound("x", quantity="q", unit="u", threshold=1.0,
                           direction="below", loci=[])
                    .build(expect="VERIFIED-VACUOUS"))
    doc = json.loads((path / "bundle.json").read_text())
    assert doc["interval_bound_certs"][0]["recorded"]["admit"] is False


# ============================================================ 3. ENORMOUS

def test_a_large_certificate_still_verifies(tmp_path):
    loci = [(0.0, 0.5 + i * 1e-9) for i in range(50_000)]
    path, anchor = (Bundle(tmp_path / "b").preregister({"n": len(loci)})
                    .bound("big", quantity="q", unit="u", threshold=1.0,
                           direction="below", loci=loci).build())
    assert V.verify_bundle(path, anchor)["n_gated_loci"] == 50_000


def test_many_certificates_still_verify(tmp_path):
    b = Bundle(tmp_path / "b").preregister({})
    for i in range(300):
        b = b.bound(f"c{i}", quantity="q", unit="u", threshold=1.0,
                    direction="below", loci=[(0.0, 0.5)])
    path, anchor = b.build()
    assert V.verify_bundle(path, anchor)["n_certificates"] == 300


# ============================================================ 4. OUT OF DISTRIBUTION

@pytest.mark.parametrize("threshold,lo,hi,admit", [
    (1.0, 0.0, 1.0, False),                       # exactly on it
    (1.0, 0.0, 0.9999999999999999, True),         # one ULP inside
    (0.0, -1.0, -1e-300, True),
    (-1.0, -5.0, -2.0, True),
    (1e308, 0.0, 1e307, True),
    (0.0, 0.0, 0.0, False),                       # zero width, zero margin
])
def test_boundary_arithmetic_is_recorded_exactly(tmp_path, threshold, lo, hi, admit):
    path, anchor = (Bundle(tmp_path / "b").preregister({})
                    .bound("edge", quantity="q", unit="u", threshold=threshold,
                           direction="below", loci=[(lo, hi)]).build())
    doc = json.loads((path / "bundle.json").read_text())
    assert doc["interval_bound_certs"][0]["recorded"]["admit"] is admit
    assert V.verify_bundle(path, anchor)["verdict"] == "VERIFIED"


def test_a_non_finite_bound_is_refused_before_it_reaches_a_bundle(tmp_path):
    for bad in (float("nan"), float("inf")):
        with pytest.raises((ValueError, BuildError)):
            (Bundle(tmp_path / f"b{bad}").preregister({})
             .bound("x", quantity="q", unit="u", threshold=bad,
                    direction="below", loci=[(0.0, 0.5)]).build())


@pytest.mark.parametrize("name", ["a" * 5000, "<script>", "| pipe", "café",
                                  "\U0001f512", "../escape"])
def test_hostile_names_survive_a_round_trip(tmp_path, name):
    path, anchor = (Bundle(tmp_path / "b").preregister({})
                    .bound(name, quantity=name, unit=name, threshold=1.0,
                           direction="below", loci=[(0.0, 0.5)]).build())
    assert V.verify_bundle(path, anchor)["verdict"] == "VERIFIED"
    doc = json.loads((path / "bundle.json").read_text())
    assert doc["interval_bound_certs"][0]["name"] == name


# ============================================================ 5. THE GUARANTEES

def test_a_bundle_that_would_not_verify_is_never_written_silently(tmp_path, monkeypatch):
    """`build()` verifies what it wrote; a producer bug must not reach a consumer."""
    import lcert_build.bundle as B

    monkeypatch.setattr(B.L, "verify_bundle",
                        lambda *a, **kw: {"verdict": "REFUTED", "errors": ["x"]})
    with pytest.raises(BuildError, match="verifies as REFUTED"):
        (Bundle(tmp_path / "b").preregister({})
         .bound("x", quantity="q", unit="u", threshold=1.0, direction="below",
                loci=[(0.0, 0.5)]).build())


def test_evidence_cannot_be_swapped_after_the_fact(tmp_path):
    log = tmp_path / "s.log"
    log.write_text("original")
    path, anchor = (Bundle(tmp_path / "b").preregister({})
                    .bound("x", quantity="q", unit="u", threshold=1.0,
                           direction="below", loci=[(0.0, 0.5)])
                    .evidence(log).build())
    assert V.verify_bundle(path, anchor)["verdict"] == "VERIFIED"
    (path / "evidence" / "s.log").write_text("swapped")
    assert V.verify_bundle(path, anchor)["verdict"] == "REFUTED"


def test_duplicate_names_are_refused_so_failures_stay_attributable(tmp_path):
    b = Bundle(tmp_path / "b").preregister({}).bound(
        "x", quantity="q", unit="u", threshold=1.0, direction="below",
        loci=[(0.0, 0.5)])
    with pytest.raises(BuildError, match="already used"):
        b.bound("x", quantity="q", unit="u", threshold=1.0, direction="below",
                loci=[(0.0, 0.5)])


def test_the_producer_still_computes_nothing():
    import lcert_build
    from pathlib import Path
    assert scan(Path(lcert_build.__file__).parent) == []


def test_the_boundary_guard_can_actually_fail(tmp_path):
    fake = tmp_path / "pkg"
    fake.mkdir()
    (fake / "m.py").write_text("import numpy\n\n\ndef simulate():\n    pass\n")
    problems = scan(fake)
    assert any("numpy" in p for p in problems)
    assert any("simulate" in p for p in problems)


# ============================================================ 6. DETERMINISM

def test_building_the_same_inputs_twice_gives_the_same_anchor(tmp_path):
    def make(where):
        return (Bundle(where).preregister({"c": 1})
                .bound("x", quantity="q", unit="u", threshold=1.0,
                       direction="below", loci=[(0.0, 0.5)]).build())[1]

    assert make(tmp_path / "a") == make(tmp_path / "b")


def test_certificate_order_is_preserved_not_sorted(tmp_path):
    b = Bundle(tmp_path / "b").preregister({})
    for name in ("z", "a", "m"):
        b = b.bound(name, quantity="q", unit="u", threshold=1.0,
                    direction="below", loci=[(0.0, 0.5)])
    path, _ = b.build()
    doc = json.loads((path / "bundle.json").read_text())
    assert [c["name"] for c in doc["interval_bound_certs"]] == ["z", "a", "m"]
