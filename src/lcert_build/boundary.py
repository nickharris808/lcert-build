"""The moat boundary, expressed as code that runs rather than a paragraph.

This package assembles certificates from numbers you supply. It does not model
anything, and that is the property that makes the whole toolkit safe to publish:
checking is cheap and public; producing a *physically meaningful* bound is the
part that is hard, and it stays yours.

:func:`assert_no_analysis` walks the package's own source and fails if it has
grown a numerical model. A test runs it, so the boundary is enforced on every
commit rather than remembered.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List

#: Modules whose presence would mean this package had started computing rather
#: than recording. Not a security control — an architectural one, aimed at the
#: authors of this package rather than at an attacker.
ANALYSIS_MODULES = {
    "numpy", "scipy", "torch", "jax", "tensorflow", "pandas", "sympy",
    "cv2", "skimage", "sklearn", "numba", "cupy", "opt_einsum",
}

#: Names that would indicate a physical or statistical model in this source.
ANALYSIS_NAMES = {
    "convolve", "fft", "ifft", "eigh", "eigvals", "solve_ivp", "odeint",
    "interpolate", "curve_fit", "regress", "gaussian", "kernel_matrix",
    "aerial_image", "point_spread", "simulate",
}


def scan(package_dir) -> List[str]:
    """Return every violation found in ``package_dir``. Empty means clean."""
    problems: List[str] = []
    for py in sorted(Path(package_dir).rglob("*.py")):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    root = n.name.split(".")[0]
                    if root in ANALYSIS_MODULES:
                        problems.append(f"{py.name}: imports {n.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                if root in ANALYSIS_MODULES:
                    problems.append(f"{py.name}: imports from {node.module}")
            elif isinstance(node, ast.FunctionDef):
                if node.name.lower() in ANALYSIS_NAMES:
                    problems.append(f"{py.name}: defines {node.name}()")
    return problems


def assert_no_analysis(package_dir=None) -> None:
    """Raise if this package has grown a numerical model."""
    package_dir = package_dir or Path(__file__).resolve().parent
    problems = scan(package_dir)
    if problems:
        raise AssertionError(
            "lcert-build is supposed to record analysis, not perform it. Found:\n"
            + "\n".join(f"  - {p}" for p in problems))
