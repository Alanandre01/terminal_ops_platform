"""Mise en forme française des nombres et des tableaux Markdown (caractères ASCII et espaces simples)."""

from __future__ import annotations


def fmt_int(n: int | float) -> str:
    """1234567 donne `1 234 567`."""
    return f"{int(n):,}".replace(",", " ")


def fmt_pct(part: int | float, whole: int | float) -> str:
    """Part en pourcentage, virgule décimale : `12,3 %`, `0 %`, `< 0,1 %`."""
    if whole == 0 or part == 0:
        return "0 %"
    value = 100 * part / whole
    if value < 0.1:
        return "< 0,1 %"
    return f"{value:.1f}".replace(".", ",") + " %" if value < 99.95 else "100 %"


def fmt_number(x: float) -> str:
    """Entier sans décimale, sinon 3 décimales au plus sans zéro final."""
    if float(x).is_integer():
        return str(int(x))
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def cell(text) -> str:
    """Texte sûr dans une cellule de tableau Markdown."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)
