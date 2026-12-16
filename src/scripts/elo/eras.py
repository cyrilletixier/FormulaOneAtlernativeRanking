"""Époques utilisées pour les courbes ELO moyennes (par âge, par expérience).

Pionniers : 1950-1979.
Ère moderne : à partir de 1980.
"""

from __future__ import annotations

MODERN_FROM = 1980
MIN_DRIVERS = 5
ERAS = ("pionniers", "moderne")


def era_of(year: int, modern_from: int = MODERN_FROM) -> str:
    return "moderne" if year >= modern_from else "pionniers"
