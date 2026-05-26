from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HuboMetrics:
    instance: str
    var_type: str
    n_vars: int
    n_terms: int
    max_degree: int
    avg_degree: float
    density: float
    n_linear: int
    n_quadratic: int
    n_higher: int
    coeff_min: float
    coeff_max: float
    coeff_mean_abs: float


def _clean_lines(path: Path) -> list[str]:
    lines: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def parse_hubo_metrics(path: str | Path) -> HuboMetrics:
    p = Path(path)
    lines = _clean_lines(p)

    var_type = "UNKNOWN"
    n_vars = 0
    n_terms_declared = 0

    degrees: list[int] = []
    coeffs: list[float] = []

    for line in lines:
        if line.startswith("VAR_TYPE "):
            var_type = line.split(maxsplit=1)[1].strip().upper()
            continue

        if line.startswith("N "):
            n_vars = int(line.split(maxsplit=1)[1])
            continue

        if line.startswith("M "):
            n_terms_declared = int(line.split(maxsplit=1)[1])
            continue

        if line.startswith(("HUBO", "HUSO", "OFFSET", "META ")):
            continue

        parts = line.split()
        if len(parts) < 2:
            continue

        coeff = float(parts[-1])
        degree = len(parts) - 1
        coeffs.append(coeff)
        degrees.append(degree)

    n_terms = len(degrees)
    if n_terms_declared > 0:
        n_terms = n_terms_declared

    max_degree = max(degrees) if degrees else 0
    avg_degree = (sum(degrees) / len(degrees)) if degrees else 0.0

    if n_vars > 0:
        possible_linear = n_vars
        possible_quadratic = (n_vars * (n_vars - 1)) / 2
        possible_higher = max((2**n_vars) - 1 - possible_linear - possible_quadratic, 1)
        n_linear = sum(1 for d in degrees if d == 1)
        n_quadratic = sum(1 for d in degrees if d == 2)
        n_higher = sum(1 for d in degrees if d >= 3)

        if max_degree <= 1:
            density = n_linear / max(possible_linear, 1)
        elif max_degree == 2:
            density = (n_linear + n_quadratic) / max(possible_linear + possible_quadratic, 1)
        else:
            density = (n_linear + n_quadratic + n_higher) / max(
                possible_linear + possible_quadratic + possible_higher,
                1,
            )
    else:
        n_linear = 0
        n_quadratic = 0
        n_higher = 0
        density = 0.0

    coeff_min = min(coeffs) if coeffs else 0.0
    coeff_max = max(coeffs) if coeffs else 0.0
    coeff_mean_abs = (sum(abs(c) for c in coeffs) / len(coeffs)) if coeffs else 0.0

    return HuboMetrics(
        instance=p.name,
        var_type=var_type,
        n_vars=n_vars,
        n_terms=n_terms,
        max_degree=max_degree,
        avg_degree=avg_degree,
        density=density,
        n_linear=n_linear,
        n_quadratic=n_quadratic,
        n_higher=n_higher,
        coeff_min=coeff_min,
        coeff_max=coeff_max,
        coeff_mean_abs=coeff_mean_abs,
    )
