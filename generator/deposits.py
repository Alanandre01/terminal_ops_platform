"""Dépôts, noms de fichiers et manifestes (accord d'interface, sections 3, 5 à 7 ; SPEC.md, section 7)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import config as C
from feeds import Anomaly, TerminalFeeds
from rng import derive
from writers import render

HOUR = 3600


@dataclass
class Deposit:
    terminal: str
    day: date
    version: int
    deposited_at: int
    feeds: list[str]
    rows_version: dict[str, int]  # flux -> version des lignes à écrire
    bad_sha_feed: str | None = None
    files: list[dict] = field(default_factory=list)


def file_name(terminal: str, feed: str, day: date, version: int, tos: str) -> str:
    ext = "json" if feed == "manifest" else C.EXTENSION[tos]
    return f"{terminal}_{feed}_{day.strftime('%Y%m%d')}_v{version:02d}.{ext}"


def deposit_dir(root: Path, tos: str, terminal: str, day: date) -> Path:
    return root / "landing" / f"tos={tos}" / f"terminal={terminal}" / f"date={day.isoformat()}"


def iso_utc(ts: int) -> str:
    return datetime.fromtimestamp(ts, C.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _paris_to_utc(local: datetime) -> int:
    return int(local.replace(tzinfo=C.PARIS).timestamp())


def plan_deposits(terminal: str, day: date, file_keys: list[tuple[str, int]], seed: int) -> list[Deposit]:
    """Dépôts d'une journée : v01, puis rectificatifs ou nouvelle version après un refus."""
    rng = derive(seed, terminal, "deposit", day)
    base_feeds = [feed for feed, version in file_keys if version == 1]
    next_day = day + timedelta(days=1)
    (h0, m0), (h1, m1) = C.NORMAL_DEPOSIT_WINDOW
    deposited = rng.randrange(C.local_time_utc(next_day, h0, m0), C.local_time_utc(next_day, h1, m1))
    for late_terminal, late_day, local in C.LATE_DEPOSITS:
        if (late_terminal, late_day) == (terminal, day):
            deposited = _paris_to_utc(local)
    if (C.LATE_DAY[0], C.LATE_DAY[1]) == (terminal, day):
        deposited = C.local_time_utc(C.LATE_DAY[2], 10) + rng.randrange(-900, 900)
    v01 = Deposit(terminal, day, 1, deposited, base_feeds, {f: 1 for f in base_feeds})
    deposits = [v01]
    if C.REFUSED_DEPOSIT == (terminal, day):
        v01.bad_sha_feed = "moves"
        deposits.append(Deposit(terminal, day, 2, deposited + 2 * HOUR, base_feeds, {f: 1 for f in base_feeds}))
    for rect_terminal, rect_day, feed, version, deposit_day in C.RECTIFICATIONS:
        if (rect_terminal, rect_day) == (terminal, day) and (feed, version) in file_keys:
            h_lo, h_hi = C.RECTIFICATION_DEPOSIT_HOURS
            when = C.local_time_utc(deposit_day, h_lo) + rng.randrange(0, (h_hi - h_lo) * HOUR)
            deposits.append(Deposit(terminal, day, version, when, [feed], {feed: version}))
    return deposits


def write_terminal(feeds: TerminalFeeds, root: Path, seed: int, n_days: int) -> list[Anomaly]:
    """Écrit les dépôts des n_days premières journées et renvoie les anomalies de dépôt."""
    terminal, tos = feeds.terminal, feeds.tos
    extra: list[Anomaly] = []
    effective: dict[tuple[date, str], int] = {}
    for d in range(n_days):
        day_files = feeds.day_files(d)
        day = day_files.day
        rendered: dict[tuple[str, int], bytes] = {}
        for (feed, version), rows in day_files.files.items():
            rendered[(feed, version)] = render(tos, terminal, feed, rows, day, seed)
        target = deposit_dir(root, tos, terminal, day)
        target.mkdir(parents=True, exist_ok=True)
        period_start = C.local_midnight_utc(day)
        period_end = C.local_midnight_utc(day + timedelta(days=1))
        for deposit in plan_deposits(terminal, day, sorted(day_files.files), seed):
            entries = []
            for feed in deposit.feeds:
                content = rendered[(feed, deposit.rows_version[feed])]
                name = file_name(terminal, feed, day, deposit.version, tos)
                (target / name).write_bytes(content)
                sha = hashlib.sha256(content).hexdigest()
                if feed == deposit.bad_sha_feed:
                    sha = hashlib.sha256(b"refused-deposit|" + content).hexdigest()
                row_count = content.count(b"\n") - (0 if tos == "beta" else 1)
                entries.append({"name": name, "feed": feed, "row_count": row_count,
                                "size_bytes": len(content), "sha256": sha})
                effective[(day, feed)] = max(effective.get((day, feed), 0), deposit.version)
            manifest = {
                "tos": tos, "terminal": terminal, "business_date": day.isoformat(), "version": deposit.version,
                "period_start_utc": iso_utc(period_start), "period_end_utc": iso_utc(period_end),
                "deposited_at_utc": iso_utc(deposit.deposited_at), "files": entries,
            }
            text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
            (target / file_name(terminal, "manifest", day, deposit.version, tos)).write_bytes(text.encode("utf-8"))
            deposit_local = datetime.fromtimestamp(deposit.deposited_at, C.PARIS)
            cutoff = C.local_time_utc(day + timedelta(days=1), 4)
            if deposit.version == 1 and deposit.deposited_at > cutoff:
                if (C.LATE_DAY[0], C.LATE_DAY[1]) == (terminal, day):
                    extra.append(Anomaly("late_day", terminal, day, None, 1, "",
                                         f"journée livrée le {deposit_local:%d/%m à %H:%M} (heure de Paris)"))
                else:
                    extra.append(Anomaly("late_deposit", terminal, day, None, 1, "",
                                         f"dépôt à {deposit_local:%H:%M} le {deposit_local:%d/%m}, après 4 h"))
            if deposit.bad_sha_feed:
                extra.append(Anomaly("refused_deposit", terminal, day, None, 1, "",
                                     f"SHA-256 faux pour {deposit.bad_sha_feed} dans le manifeste ; v02 complète 2 h plus tard"))
        seal_from = C.SEAL_FROM.get(terminal)
        if tos == "alpha" and seal_from is not None and day >= seal_from:
            extra.append(Anomaly("added_column", terminal, day, "moves", None, "",
                                 "colonne seal_number ajoutée en fin de ligne sans préavis"))
    # Les anomalies de ligne prendront le nom du fichier effectivement chargé (version la plus haute).
    feeds.effective_versions = effective
    return feeds.anomalies + extra


def anomaly_file(anomaly: Anomaly, tos: str, effective: dict[tuple[date, str], int]) -> str:
    if anomaly.feed is None:
        return file_name(anomaly.terminal, "manifest", anomaly.business_date, anomaly.version or 1, tos)
    version = anomaly.version or effective.get((anomaly.business_date, anomaly.feed), 1)
    return file_name(anomaly.terminal, anomaly.feed, anomaly.business_date, version, tos)
