"""Faux module legacy_quirks pour tester l'interface, sans aucune règle de l'ancien reporting.

Il renvoie des lignes de forme valide (valeurs constantes ou tirées au hasard), pour vérifier le
contrôle de l'interface, l'écriture des fichiers et le déterminisme. Il ne dit rien des valeurs
que produira le vrai module.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from legacy_interface import CATEGORIES, EQUIPMENT_TYPES, LegacyContext, TerminalWorld


def build_extracts(world: TerminalWorld, context: LegacyContext):
    rng = context.rng
    output = {}
    day = world.period_first
    while day <= world.period_last:
        when = world.vessel_calls[0].eta
        output[(day, "moves_daily")] = [(world.terminal, day, category, rng.randint(0, 9)) for category in CATEGORIES]
        output[(day, "qc_productivity")] = [(world.terminal, day, "X;1", "Q1", 1, Decimal("1.50"), Decimal("0.67"))]
        output[(day, "berth_time")] = [(world.terminal, day, "X1", when, when + timedelta(hours=3), Decimal("3.00"))]
        output[(day, "yard_occupancy")] = [(world.terminal, day, Decimal("10.25"), world.capacity_teu,
                                            Decimal(rng.randint(0, 1000)) / 10)]
        if day.day % 2:
            output[(day, "equipment_availability")] = [
                (world.terminal, day, kind, Decimal("0"), Decimal("24.00"), Decimal("100.0"))
                for kind in EQUIPMENT_TYPES]
        day += timedelta(days=1)
    return output
