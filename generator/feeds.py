"""Contenu des fichiers quotidiens d'un terminal, anomalies comprises (SPEC.md, sections 3, 6 et 8).

À partir de la vérité simulée, ce module :

- pose les identifiants propres au TOS (ordre de création) ;
- décide les corrections (Alpha, Beta), les rectificatifs (Gamma) et les anomalies de ligne ;
- produit, pour chaque journée, les lignes neutres de chaque flux et de chaque version.

Les lignes sont des dictionnaires aux valeurs neutres ; writers.py les met au format du TOS.
Les clés qui commencent par "_" ne sont jamais écrites.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cached_property

import config as C
from isocodes import iso6346_check_digit
from model import Container, Downtime, Move, TerminalTruth
from rng import derive

HOUR = 3600
DAY = 86400
_UID_OFFSET = 10 ** 9

STATUS_PLANNED, STATUS_IN_PROGRESS, STATUS_DONE, STATUS_CANCELLED = "PLANNED", "IN_PROGRESS", "DONE", "CANCELLED"
EQ_AVAILABLE, EQ_DOWN, EQ_MAINT = "AVAILABLE", "DOWN", "MAINT"


@dataclass
class Anomaly:
    anomaly_type: str
    terminal: str
    business_date: date
    feed: str | None
    version: int | None  # None : version effective de la journée (la plus haute déposée)
    record_id: str = ""
    detail: str = ""


@dataclass
class MoveVariant:
    """Valeurs successives d'un champ corrigé : la dernière est la vraie."""

    field_name: str
    values: list
    days: list[int]  # journée de chaque version (index), à partir de la version 2


@dataclass
class DayFiles:
    day: date
    files: dict[tuple[str, int], list[dict]] = field(default_factory=dict)


def bad_check_digit(number: str, rng: random.Random) -> str:
    good = int(number[10])
    return number[:10] + str((good + rng.randint(1, 9)) % 10)


class TerminalFeeds:
    def __init__(self, truth: TerminalTruth, seed: int):
        self.truth = truth
        self.terminal = truth.terminal
        self.tos = truth.tos
        self.seed = seed
        self.days = C.period_days()
        self.bounds = [(C.local_midnight_utc(d), C.local_midnight_utc(d + timedelta(days=1))) for d in self.days]
        self.p0, self.p_end = self.bounds[0][0], self.bounds[-1][1]
        self.last = len(self.days) - 1
        self.anomalies: list[Anomaly] = []
        self.eq_kind = {eq.code: eq.kind for eq in truth.equipment}
        self._uid = _UID_OFFSET
        self._prepare()

    # ------------------------------------------------------------------ outils
    def idx(self, ts: int) -> int:
        return (C.business_date(ts) - C.PERIOD_FIRST).days

    def _clip(self, index: int) -> int:
        return max(0, min(self.last, index))

    def _new_uid(self) -> int:
        self._uid += 1
        return self._uid

    def _random_container(self, rng: random.Random, like: Container) -> Container:
        low, high = C.SERIAL_RANGE[self.terminal]
        while True:
            base = like.number[:4] + f"{rng.randrange(low, high):06d}"
            check = iso6346_check_digit(base)
            if check != 10 and base != like.number[:10]:
                return Container(self._new_uid(), base + str(check), like.iso, like.teu, like.weight_kg)

    def _other_equipment(self, rng: random.Random, code: str, day: date) -> str:
        kind = self.eq_kind[code]
        options = [eq.code for eq in self.truth.equipment
                   if eq.kind == kind and eq.code != code and eq.listed_on(day)]
        return rng.choice(options)

    def _wrong_value(self, rng: random.Random, move: Move, field_name: str):
        if field_name == "container":
            return self._random_container(rng, move.container).number
        if field_name == "container_check_digit":
            return bad_check_digit(move.container.number, rng)
        if field_name == "che":
            return self._other_equipment(rng, move.che, C.business_date(move.end or move.created))
        shift = rng.randint(60, 1200) * rng.choice((-1, 1))
        return move.end + shift

    def _done_in_period(self, move: Move) -> bool:
        return move.end is not None and move.cancelled is None and self.p0 <= move.end < self.p_end

    def _appear_range(self, move: Move) -> tuple[int, int] | None:
        """Journées où le mouvement figure : de sa création à son statut final (SPEC.md, section 3)."""
        if move.created >= self.p_end:
            return None
        final = move.final_time
        if final is not None and final < self.p0:
            return None
        first = 0 if move.created < self.p0 else self.idx(move.created)
        last = self.last if final is None or final >= self.p_end else self.idx(final)
        return first, last

    # ------------------------------------------------------------------ préparation
    def _prepare(self) -> None:
        truth = self.truth
        self.moves: list[Move] = list(truth.moves)
        self.alpha_corr: dict[int, tuple[str, object, int, Move]] = {}
        self.replacement_of: dict[int, Move] = {}
        self.beta_moves: dict[int, MoveVariant] = {}
        self.beta_calls: dict[int, MoveVariant] = {}
        self.nocall: set[int] = set()
        self.rect_moves: dict[int, dict] = {}
        self.rect_downtimes: dict[int, dict] = {}
        self.phantom_moves: list[Move] = []
        self.phantom_downtimes: list[Downtime] = []

        if self.tos == "alpha":
            self._prepare_alpha_corrections()
        if self.terminal == "T4":
            self._prepare_gamma_rectifications()

        all_moves = self.moves + [rep for (_f, _w, _c, rep) in self.alpha_corr.values()] + self.phantom_moves
        all_moves.sort(key=lambda m: (m.created, m.uid))
        for i, move in enumerate(all_moves):
            if self.tos == "alpha":
                move.tos_id = str(1000001 + i)
            elif self.tos == "beta":
                move.tos_id = f"{100001 + i:09d}"
            else:
                move.tos_id = str(500001 + i)
        self.all_moves = all_moves

        downs = list(truth.downtimes) + self.phantom_downtimes
        downs.sort(key=lambda d: (d.start, d.uid))
        for i, down in enumerate(downs):
            if self.tos == "alpha":
                down.tos_id = f"D{i + 1:06d}"
            elif self.tos == "beta":
                down.tos_id = f"DT-{i + 1:06d}"
            else:
                down.tos_id = str(9001 + i)

        if self.tos == "alpha":
            rng = derive(self.seed, self.terminal, "seal")
            for move in self.moves:
                move.seal = f"SN{rng.randrange(10 ** 7):07d}" if rng.random() < C.SEAL_FILL_RATE else None
            for move_uid, (_f, _w, _c, rep) in self.alpha_corr.items():
                rep.seal = self._by_uid[move_uid].seal
        if self.tos == "beta":
            self._prepare_beta_versions()
        if self.terminal == "T4":
            self._prepare_gamma_nocall()

        # Journées où figure chaque mouvement, et lignes de versions supplémentaires (Beta).
        self.move_days: list[list[Move]] = [[] for _ in self.days]
        for move in self.moves:
            span = self._appear_range(move)
            if span is None:
                continue
            first, last = span
            if move.uid in self.alpha_corr:
                last = self.alpha_corr[move.uid][2]
            for d in range(first, last + 1):
                self.move_days[d].append(move)
        for move_uid, (_f, _w, day_c, rep) in self.alpha_corr.items():
            self.move_days[day_c].append(rep)
        self.extra_lines: list[list[tuple[Move, int]]] = [[] for _ in self.days]
        for move_uid, variant in self.beta_moves.items():
            move = self._by_uid[move_uid]
            for version, day in enumerate(variant.days, start=2):
                self.extra_lines[day].append((move, version))

        self.call_days: list[list] = [[] for _ in self.days]
        for call in truth.calls:
            first = self._clip(self.idx(max(call.eta - C.ETA_ANNOUNCE_DAYS * DAY + 1, self.p0)))
            last = self.last if call.departed >= self.p_end else self.idx(call.departed)
            for d in range(first, last + 1):
                self.call_days[d].append(call)
        self.call_extra: list[list[tuple]] = [[] for _ in self.days]
        calls_by_uid = {c.uid: c for c in truth.calls}
        for call_uid, variant in self.beta_calls.items():
            for version, day in enumerate(variant.days, start=2):
                self.call_extra[day].append((calls_by_uid[call_uid], version))

        self.down_days: list[list[Downtime]] = [[] for _ in self.days]
        for down in truth.downtimes:
            first = 0 if down.start < self.p0 else self.idx(down.start)
            last = self.last if down.end >= self.p_end else self.idx(down.end)
            for d in range(first, last + 1):
                self.down_days[d].append(down)
        self.down_by_eq: dict[str, list[Downtime]] = {}
        for down in truth.downtimes:
            self.down_by_eq.setdefault(down.che, []).append(down)

    @cached_property
    def _by_uid(self) -> dict[int, Move]:
        return {m.uid: m for m in self.moves}

    def _prepare_alpha_corrections(self) -> None:
        rng = derive(self.seed, self.terminal, "alpha_corrections")
        for move in self.moves:
            if not self._done_in_period(move) or rng.random() >= C.ALPHA_CORRECTION_RATE:
                continue
            day_e = self.idx(move.end)
            day_c = day_e if day_e == self.last or rng.random() < 0.5 else day_e + 1
            choice = rng.random()
            if choice < 0.25:
                field_name = "container_check_digit"
            elif choice < 0.5:
                field_name = "container"
            else:
                field_name = "che"
            wrong = self._wrong_value(rng, move, field_name)
            d0, d1 = self.bounds[day_c]
            when = rng.randrange(move.end + 1, d1) if day_c == day_e else rng.randrange(d0, d1)
            rep = Move(self._new_uid(), move.category, move.origin, move.dest, when, container=move.container,
                       che=move.che, call=move.call, start=move.start, end=move.end, restow_pair=move.restow_pair)
            self.alpha_corr[move.uid] = (field_name, wrong, day_c, rep)
            self.replacement_of[rep.uid] = move

    def _prepare_beta_versions(self) -> None:
        rng = derive(self.seed, self.terminal, "beta_versions")
        for move in self.moves:
            if not self._done_in_period(move) or rng.random() >= C.BETA_MOVE_V2_RATE:
                continue
            versions = 3 if rng.random() < C.BETA_MOVE_V3_RATE / C.BETA_MOVE_V2_RATE else 2
            draw = rng.random()
            field_name = "container" if draw < 0.4 else "che" if draw < 0.8 else "end"
            values = [self._wrong_value(rng, move, field_name) for _ in range(versions - 1)]
            values.append(move.container.number if field_name == "container" else getattr(move, field_name))
            day = self.idx(move.end)
            days = []
            for _ in range(versions - 1):
                if day < self.last and rng.random() >= 0.5:
                    day += 1
                days.append(day)
            self.beta_moves[move.uid] = MoveVariant(field_name, values, days)
        for call in self.truth.calls:
            if not (self.p0 <= call.departed < self.p_end) or rng.random() >= C.BETA_CALL_V2_RATE:
                continue
            minutes = (call.departed - self.bounds[self.idx(call.departed)][0]) // 60
            cross_ok, stay_ok = minutes < 359, minutes > 31
            cross = cross_ok and (not stay_ok or rng.random() < 1 / 3)
            if cross:
                shift = rng.randint(max(30, minutes + 1), 360)
            else:
                shift = rng.randint(30, min(360, minutes - 1))
            day = self.idx(call.departed)
            day2 = day if day == self.last or rng.random() < 0.5 else day + 1
            self.beta_calls[call.uid] = MoveVariant("departed", [call.departed - shift * 60, call.departed], [day2])

    def _prepare_gamma_nocall(self) -> None:
        rng = derive(self.seed, self.terminal, "quay_without_call")
        for move in self.moves:
            if move.call is not None and move.category in C.QUAY_CATEGORIES and self._appear_range(move):
                if rng.random() < C.QUAY_WITHOUT_CALL_T4:
                    self.nocall.add(move.uid)

    def _prepare_gamma_rectifications(self) -> None:
        rng = derive(self.seed, self.terminal, "rectifications")
        for terminal, day, feed, version, _deposit in C.RECTIFICATIONS:
            if terminal != self.terminal:
                continue
            d = (day - C.PERIOD_FIRST).days
            d0, d1 = self.bounds[d]
            if feed == "moves":
                on_day = [m for m in self.moves if (span := self._appear_range(m)) and span[0] <= d <= span[1]]
                n = len(on_day)
                only_today = [m for m in on_day if self._done_in_period(m) and m.created >= d0 and m.end < d1]
                removed = rng.sample(only_today, max(1, round(n * C.RECT_REMOVED)))
                removed_ids = {m.uid for m in removed}
                pool = [m for m in on_day if m.uid not in removed_ids and m.container is not None]
                modified = {}
                for move in rng.sample(pool, max(1, round(n * C.RECT_MODIFIED))):
                    done = move.end is not None and move.end < d1 and move.cancelled is None
                    draw = rng.random()
                    if done:
                        field_name = "container" if draw < 0.4 else "che" if draw < 0.8 else "end"
                    else:
                        field_name = "container" if draw < 0.5 or move.che is None else "che"
                    modified[move.uid] = (field_name, self._wrong_value(rng, move, field_name))
                phantoms = []
                templates = [m for m in only_today if m.uid not in removed_ids]
                for _ in range(max(1, round(n * C.RECT_ADDED))):
                    tpl = rng.choice(templates)
                    shift = rng.randint(-1800, 1800)
                    start = min(max(tpl.start + shift, d0), d1 - 3600)
                    phantom = Move(self._new_uid(), tpl.category, tpl.origin, tpl.dest, start,
                                   container=self._random_container(rng, tpl.container), che=tpl.che,
                                   call=tpl.call, start=start, end=start + (tpl.end - tpl.start))
                    phantoms.append(phantom)
                self.phantom_moves.extend(phantoms)
                self.rect_moves[d] = {"version": version, "removed": removed_ids, "modified": modified,
                                      "phantoms": phantoms}
            else:
                forgotten = next(dt for dt in self.truth.downtimes if dt.tag == "rect_forgotten")
                modified = next(dt for dt in self.truth.downtimes if dt.tag == "rect_modified")
                sc = rng.choice([eq for eq in self.truth.equipment if eq.kind == C.SC and eq.listed_on(day)])
                start = C.local_time_utc(day, 15) + rng.randrange(0, 3 * HOUR)
                phantom = Downtime(self._new_uid(), sc.code, C.BREAKDOWN, start,
                                   start + rng.randrange(2 * HOUR, 3 * HOUR), rng.choice(C.BREAKDOWN_REASONS[C.SC]))
                self.phantom_downtimes.append(phantom)
                self.rect_downtimes[d] = {"version": version, "removed": {forgotten.uid},
                                          "modified": {modified.uid: modified.end + rng.randrange(1800, 5400)},
                                          "phantom": phantom}

    # ------------------------------------------------------------------ lignes
    def _move_row(self, move: Move, d: int, version: int = 1) -> dict:
        d1 = self.bounds[d][1]
        rep_of = self.replacement_of.get(move.uid)
        container = move.container.number if move.container else None
        che = move.che
        end = move.end
        start = move.start
        corrected_from = rep_of.tos_id if rep_of is not None else None
        if rep_of is not None:
            status = STATUS_DONE
        elif move.cancelled is not None and move.cancelled < d1:
            status = STATUS_CANCELLED
        elif end is not None and end < d1:
            status = STATUS_DONE
        elif start is not None and start < d1:
            status = STATUS_IN_PROGRESS
        else:
            status = STATUS_PLANNED
        if move.uid in self.alpha_corr:
            field_name, wrong, day_c, _rep = self.alpha_corr[move.uid]
            if field_name.startswith("container"):
                container = wrong
            else:
                che = wrong
            if d == day_c:
                status, end = STATUS_CANCELLED, None
        variant = self.beta_moves.get(move.uid)
        if variant is not None:
            value = variant.values[version - 1]  # [faux v1, (faux v2), vrai]
            if variant.field_name == "container":
                container = value
            elif variant.field_name == "che":
                che = value
            elif status == STATUS_DONE or version >= 2:
                end = value
            if version >= 2:
                status = STATUS_DONE
        if status == STATUS_PLANNED:
            start = None
        if status in (STATUS_PLANNED, STATUS_IN_PROGRESS):
            end = None
        if status == STATUS_CANCELLED and start is not None and start >= d1:
            start = None
        call_code = move.call.code if move.call is not None and move.uid not in self.nocall else None
        if move.category not in C.QUAY_CATEGORIES:
            call_code = None
        return {
            "_uid": move.uid, "id": move.tos_id, "category": move.category, "origin": move.origin,
            "dest": move.dest, "status": status, "container": container,
            "iso": move.container.iso if move.container else None,
            "weight_kg": move.container.weight_kg if move.container else None,
            "che": che, "call": call_code, "start": start, "end": end,
            "corrected_from": corrected_from, "version": version, "seal": move.seal,
        }

    def _sort_key(self, row: dict):
        rid = row["id"]
        key = int(rid) if self.tos != "beta" and rid.isdigit() else rid
        return key, row.get("version", 1)

    def _moves_rows(self, d: int) -> list[dict]:
        rows = [self._move_row(m, d) for m in self.move_days[d]]
        rows += [self._move_row(m, d, version) for m, version in self.extra_lines[d]]
        rows.sort(key=self._sort_key)
        return rows

    def _calls_rows(self, d: int) -> list[dict]:
        d1 = self.bounds[d][1]
        rows = []

        def row(call, version: int, departed: int | None) -> dict:
            return {"_uid": call.uid, "id": call.code, "version": version, "imo": call.imo,
                    "name": call.vessel_name, "voyage": call.voyage, "eta": call.eta,
                    "ata": call.ata if call.ata < d1 else None,
                    "berthed": call.berthed if call.berthed < d1 else None,
                    "departed": departed if departed is not None and departed < d1 else None}

        for call in self.call_days[d]:
            departed = call.departed
            variant = self.beta_calls.get(call.uid)
            if variant is not None and call.departed < d1:
                departed = variant.values[0]
                # La v1 du départ est déposée le jour du vrai départ, même si elle tombe la veille.
                rows.append(row(call, 1, departed) | {"departed": departed})
                continue
            rows.append(row(call, 1, departed))
        for call, version in self.call_extra[d]:
            rows.append(row(call, version, call.departed) | {"departed": call.departed})
        rows.sort(key=lambda r: (r["id"], r["version"]))
        return rows

    def _equipment_rows(self, d: int) -> list[dict]:
        day = self.days[d]
        d1 = self.bounds[d][1]
        rows = []
        for eq in self.truth.equipment:
            if not eq.listed_on(day):
                continue
            status = EQ_AVAILABLE
            for down in self.down_by_eq.get(eq.code, ()):
                if down.start <= d1 < down.end:
                    if down.kind == C.BREAKDOWN:
                        status = EQ_DOWN
                        break
                    status = EQ_MAINT
            rows.append({"id": eq.code, "kind": eq.kind, "model": eq.model_on(day),
                         "since": eq.in_service_since, "status": status})
        rows.sort(key=lambda r: r["id"])
        return rows

    def _down_row(self, down: Downtime, d: int, end: int | None = None) -> dict:
        d1 = self.bounds[d][1]
        end = down.end if end is None else end
        return {"_uid": down.uid, "id": down.tos_id, "che": down.che, "kind": down.kind, "start": down.start,
                "end": end if end < d1 else None, "reason": down.reason}

    def _downtime_rows(self, d: int) -> list[dict]:
        rows = [self._down_row(down, d) for down in self.down_days[d]]
        rows.sort(key=self._sort_key)
        return rows

    def _apply_check_digits(self, rows: list[dict], d: int, feed: str, rate: float) -> None:
        rng = derive(self.seed, self.terminal, "check_digit", feed, d)
        for row in rows:
            if row.get("container") and rng.random() < rate:
                row["container"] = bad_check_digit(row["container"], rng)
                self.anomalies.append(Anomaly("bad_check_digit", self.terminal, self.days[d], feed, None,
                                              row.get("id", ""), "ligne tirée au hasard"))

    def day_files(self, d: int) -> DayFiles:
        """Lignes de chaque fichier de la journée d (index), pour chaque version."""
        day = self.days[d]
        out = DayFiles(day)
        moves = self._moves_rows(d)
        self._apply_check_digits(moves, d, "moves", C.BAD_CHECK_DIGIT_MOVE_LINES)
        for row in moves:
            if row["_uid"] in self.alpha_corr and row["status"] == STATUS_CANCELLED:
                field_name, _w, _c, rep = self.alpha_corr[row["_uid"]]
                self.anomalies.append(Anomaly("alpha_correction", self.terminal, day, "moves", None, row["id"],
                                              f"{field_name} corrigé par la ligne {rep.tos_id}"))
            if row["version"] >= 2:
                variant = self.beta_moves[row["_uid"]]
                self.anomalies.append(Anomaly("beta_version", self.terminal, day, "moves", None, row["id"],
                                              f"version {row['version']}, champ {variant.field_name}"))
            final_row = row["status"] in (STATUS_DONE, STATUS_CANCELLED) or d == self.last
            if self.terminal == "T4" and row["_uid"] in self.nocall and final_row:
                self.anomalies.append(Anomaly("quay_move_without_call", self.terminal, day, "moves", None,
                                              row["id"], "NUM_ESCALE vide, ENGIN rempli"))
            if self.tos == "alpha" and row["_uid"] in self._ambiguous_uids and row["status"] == STATUS_DONE:
                self.anomalies.append(Anomaly("ambiguous_hour", self.terminal, day, "moves", None, row["id"],
                                              "commencé pendant la première occurrence de 2 h, fini pendant la seconde"))
        if self.tos == "beta":
            moves = self._duplicate_lines(moves, d)
        rect = self.rect_moves.get(d)
        if rect is not None:
            out.files[("moves", rect["version"])] = moves
            out.files[("moves", 1)] = self._rectified_v01_moves(moves, d, rect)
        else:
            out.files[("moves", 1)] = moves

        calls = self._calls_rows(d)
        for row in calls:
            if row["version"] >= 2:
                self.anomalies.append(Anomaly("beta_version", self.terminal, day, "vessel_calls", None, row["id"],
                                              f"version {row['version']}, champ departed"))
        out.files[("vessel_calls", 1)] = calls
        out.files[("equipment", 1)] = self._equipment_rows(d)

        downs = self._downtime_rows(d)
        rect_dt = self.rect_downtimes.get(d)
        if rect_dt is not None:
            out.files[("downtimes", rect_dt["version"])] = downs
            v01 = []
            for row in downs:
                if row["_uid"] in rect_dt["removed"]:
                    self.anomalies.append(Anomaly("rectification_added", self.terminal, day, "downtimes", 1,
                                                  row["id"], f"panne oubliée en v01, ajoutée en v{rect_dt['version']:02d}"))
                    continue
                if row["_uid"] in rect_dt["modified"]:
                    down = next(dt for dt in self.truth.downtimes if dt.uid == row["_uid"])
                    row = self._down_row(down, d, rect_dt["modified"][row["_uid"]])
                    self.anomalies.append(Anomaly("rectification_modified", self.terminal, day, "downtimes", 1,
                                                  row["id"], "fin d'arrêt corrigée"))
                v01.append(row)
            phantom = rect_dt["phantom"]
            v01.append(self._down_row(phantom, d))
            self.anomalies.append(Anomaly("rectification_removed", self.terminal, day, "downtimes", 1,
                                          phantom.tos_id, "arrêt fantôme retiré"))
            v01.sort(key=self._sort_key)
            out.files[("downtimes", 1)] = v01
        else:
            out.files[("downtimes", 1)] = downs

        count, teu = self.truth.yard_end_of_day[day]
        out.files[("yard_check", 1)] = [{"day": day, "count": count, "teu": teu, "as_of": self.bounds[d][1]}]
        if d == 0:
            stock = [{"_uid": c.uid, "id": "", "container": c.number, "iso": c.iso, "weight_kg": c.weight_kg,
                      "since": c.in_yard_since} for c in self.truth.initial_stock]
            rng = derive(self.seed, self.terminal, "check_digit", C.INITIAL_STOCK_FEED)
            for row in stock:
                if rng.random() < C.BAD_CHECK_DIGIT_INITIAL_STOCK:
                    row["container"] = bad_check_digit(row["container"], rng)
                    self.anomalies.append(Anomaly("bad_check_digit", self.terminal, day, C.INITIAL_STOCK_FEED,
                                                  None, row["container"], "stock initial, identifié par le numéro"))
            out.files[(C.INITIAL_STOCK_FEED, 1)] = stock
        return out

    @cached_property
    def _ambiguous_uids(self) -> set[int]:
        return {m.uid for m in self.moves if m.tag == "ambiguous_hour"}

    def _duplicate_lines(self, rows: list[dict], d: int) -> list[dict]:
        rng = derive(self.seed, self.terminal, "duplicates", d)
        out = list(rows)
        for row in rows:
            if rng.random() < C.DUPLICATE_RATE_T3:
                out.insert(rng.randrange(len(out) + 1), dict(row))
                self.anomalies.append(Anomaly("duplicate_line", self.terminal, self.days[d], "moves", None,
                                              row["id"], "ligne répétée à l'identique dans le même fichier"))
        return out

    def _rectified_v01_moves(self, rows: list[dict], d: int, rect: dict) -> list[dict]:
        day = self.days[d]
        version = rect["version"]
        v01 = []
        for row in rows:
            if row["_uid"] in rect["removed"]:
                self.anomalies.append(Anomaly("rectification_added", self.terminal, day, "moves", 1, row["id"],
                                              f"mouvement oublié en v01, ajouté en v{version:02d}"))
                continue
            if row["_uid"] in rect["modified"]:
                field_name, wrong = rect["modified"][row["_uid"]]
                row = dict(row)
                row["end" if field_name == "end" else "che" if field_name == "che" else "container"] = wrong
                self.anomalies.append(Anomaly("rectification_modified", self.terminal, day, "moves", 1, row["id"],
                                              f"champ {field_name} corrigé en v{version:02d}"))
            v01.append(row)
        for phantom in rect["phantoms"]:
            v01.append(self._move_row(phantom, d))
            self.anomalies.append(Anomaly("rectification_removed", self.terminal, day, "moves", 1, phantom.tos_id,
                                          f"mouvement fantôme retiré en v{version:02d}"))
        v01.sort(key=self._sort_key)
        return v01
