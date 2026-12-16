"""Époques utilisées pour les courbes ELO moyennes (par âge, par expérience).

Pionniers : 1950-1960 (pilotes nettement plus âgés, Indy 500 au championnat).
Ère moderne : à partir de 1961 (âge moyen stabilisé autour de 30 ans).
"""

from __future__ import annotations

MODERN_FROM = 1961
MIN_DRIVERS = 5
ERAS = ("pionniers", "moderne")


def era_of(year: int, modern_from: int = MODERN_FROM) -> str:
    return "moderne" if year >= modern_from else "pionniers"
