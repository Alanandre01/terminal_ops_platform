"""Préparation de l'entrée de legacy_quirks et écriture des extraits (SPEC.md, section 9)."""

from __future__ import annotations

import csv
import importlib
import io
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import config as C
from feeds import TerminalFeeds
from legacy_interface import (EXTRACTS, ENTRY_POINT, MODULE_NAME, Builder, LegacyContainer, LegacyContext,
                              LegacyDowntime, LegacyEquipment, LegacyMove, LegacyStockItem, LegacyVesselCall,
                              LegacyYardDay, TerminalWorld, validate_extracts)
from model import Container, Move
from rng import derive


def load_builder() -> Builder | None:
    """Fonction build_extracts du module, ou None s'il n'existe pas encore."""
    try:
        module = importlib.import_module(MODULE_NAME)
    except ModuleNotFoundError as error:
        if error.name == MODULE_NAME:
            return None
        raise
    return getattr(module, ENTRY_POINT)


def _dt(ts: int | None, p_end: int) -> datetime | None:
    if ts is None or ts >= p_end:
        return None
    return datetime.fromtimestamp(ts, C.UTC)


def _container(cont: Container | None) -> LegacyContainer | None:
    if cont is None:
        return None
    return LegacyContainer(cont.number, cont.iso, Decimal(str(cont.teu)), cont.weight_kg)


def build_world(feeds: TerminalFeeds) -> TerminalWorld:
    truth = feeds.truth
    p_end = feeds.p_end
    replacement = {move_uid: rep for move_uid, (_f, _w, _c, rep) in feeds.alpha_corr.items()}

    def status(move: Move) -> str:
        if move.cancelled is not None and move.cancelled < p_end:
            return "CANCELLED"
        if move.end is not None and move.end < p_end:
            return "DONE"
        if move.start is not None and move.start < p_end:
            return "IN_PROGRESS"
        return "PLANNED"

    moves = tuple(
        LegacyMove(
            source_id=replacement[m.uid].tos_id if m.uid in replacement else m.tos_id,
            category=m.category, origin=m.origin, destination=m.dest, status=status(m),
            container=_container(m.container), equipment_code=m.che,
            call_code=m.call.code if m.call is not None and m.category in C.QUAY_CATEGORIES else None,
            started_at=_dt(m.start, p_end), ended_at=_dt(m.end, p_end), cancelled_at=_dt(m.cancelled, p_end),
        )
        for m in truth.moves
    )
    calls = tuple(
        LegacyVesselCall(c.code, c.imo, c.vessel_name, c.voyage, datetime.fromtimestamp(c.eta, C.UTC),
                         _dt(c.ata, p_end), _dt(c.berthed, p_end), _dt(c.departed, p_end))
        for c in truth.calls
    )
    equipment = tuple(
        LegacyEquipment(eq.code, eq.kind, eq.in_service_since, tuple(eq.models), eq.active_from, eq.active_until)
        for eq in truth.equipment
    )
    lang = 1 if truth.tos == "gamma" else 0
    downtimes = tuple(
        LegacyDowntime(d.tos_id, d.che, d.kind, datetime.fromtimestamp(d.start, C.UTC), _dt(d.end, p_end),
                       C.REASONS[d.reason][lang])
        for d in truth.downtimes
    )
    stock = tuple(LegacyStockItem(_container(c), datetime.fromtimestamp(c.in_yard_since, C.UTC))
                  for c in truth.initial_stock)
    yard = tuple(LegacyYardDay(day, count, Decimal(f"{teu:.2f}"))
                 for day, (count, teu) in sorted(truth.yard_end_of_day.items()))
    return TerminalWorld(truth.terminal, truth.tos, truth.capacity_teu, C.PERIOD_FIRST, C.PERIOD_LAST,
                         "Europe/Paris", moves, calls, equipment, downtimes, stock, yard)


def _format(value, kind: str, decimals: int | None) -> str:
    if kind == "date":
        return value.strftime("%d/%m/%Y")
    if kind == "datetime":
        return value.astimezone(C.PARIS).strftime("%d/%m/%Y %H:%M")
    if kind == "decimal":
        return f"{value:.{decimals}f}".replace(".", ",")
    return str(value)


def render_extract(extract: str, rows: list[tuple]) -> bytes:
    columns = EXTRACTS[extract]
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([c.name for c in columns])
    for row in rows:
        writer.writerow([_format(v, c.kind, c.decimals) for c, v in zip(columns, row)])
    return buffer.getvalue().encode("utf-8")


def write_legacy(feeds: TerminalFeeds, builder: Builder, root: Path, seed: int, n_days: int) -> int:
    """Appelle le module, vérifie sa sortie et écrit un fichier par extrait et par journée."""
    terminal = feeds.terminal
    world = build_world(feeds)
    context = LegacyContext(seed, terminal, derive(seed, terminal, "legacy"))
    output = builder(world, context)
    validate_extracts(output, terminal, C.PERIOD_FIRST, C.PERIOD_LAST)
    written = 0
    for offset in range(n_days):
        day: date = C.PERIOD_FIRST + timedelta(days=offset)
        target = root / "legacy" / f"terminal={terminal}" / f"date={day.isoformat()}"
        target.mkdir(parents=True, exist_ok=True)
        for extract in EXTRACTS:
            name = f"{terminal}_{extract}_{day.strftime('%Y%m%d')}.csv"
            (target / name).write_bytes(render_extract(extract, output.get((day, extract), [])))
            written += 1
    return written
