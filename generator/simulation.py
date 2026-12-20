"""Simulation neutre d'un terminal (SPEC.md, sections 2 et 3).

Deux phases :

1. Escales : accostage, portiques et heures de chaque mouvement de quai. Un portique ne
   travaille que s'il est libre, hors arrêt et affecté à une seule escale.
2. Parc, dans l'ordre chronologique : conteneurs des mouvements de quai, mouvements de porte
   et de parc, cavaliers libres et hors arrêt, stock en fin de journée.

Un conteneur entre dans le stock à la fin d'un mouvement d'entrée et en sort à la fin d'un
mouvement de sortie, comme le compte la plateforme (un mouvement appartient au jour de sa
fin, ADR 002). Il n'est plus disponible pour un autre mouvement dès qu'il est réservé.
"""

from __future__ import annotations

import heapq
import math
import random
from bisect import bisect_left
from datetime import date, timedelta

import config as C
from isocodes import imo_check_digit, iso6346_check_digit
from model import Call, Container, Downtime, Equipment, Move, TerminalTruth
from rng import derive, weighted

HOUR = 3600
DAY = 86400

_VESSEL_WORDS_A = ("NORDIC", "ATLANTIC", "CELTIC", "BOREAL", "SILVER", "COASTAL", "IRON", "AMBER",
                   "NORTHERN", "GRANITE", "OCEAN", "WESTERN", "MISTRAL", "ARCTIC", "GOLDEN", "LUNAR")
_VESSEL_WORDS_B = ("ALDER", "HERON", "PIONEER", "CREST", "HARBOUR", "MERIDIAN", "TIDE", "BEACON",
                   "VOYAGER", "ORCHID", "FALCON", "LANTERN", "QUARTZ", "SPRUCE", "CORMORANT", "ZEPHYR")


class _DownCalendar:
    """Intervalles d'arrêt d'un engin, fusionnés et triés."""

    def __init__(self, intervals: list[tuple[int, int]]):
        merged: list[list[int]] = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        self.starts = [m[0] for m in merged]
        self.ends = [m[1] for m in merged]

    def overlaps(self, start: int, end: int) -> bool:
        idx = bisect_left(self.starts, end) - 1
        return idx >= 0 and self.ends[idx] > start

    def next_clear(self, start: int, duration: int) -> int:
        """Premier instant >= start où l'engin reste hors arrêt pendant duration secondes."""
        t = start
        while True:
            idx = bisect_left(self.starts, t + duration) - 1
            if idx >= 0 and self.ends[idx] > t:
                t = self.ends[idx]
            else:
                return t


class TerminalSimulation:
    def __init__(self, terminal: str, seed: int):
        self.cfg = C.TERMINALS[terminal]
        self.terminal = terminal
        self.seed = seed
        self.p0 = C.local_midnight_utc(C.PERIOD_FIRST)
        self.p_end = C.local_midnight_utc(C.PERIOD_LAST + timedelta(days=1))
        self.sim_start = C.local_midnight_utc(C.PERIOD_FIRST - timedelta(days=C.SIM_LEAD_DAYS))
        self.days = C.period_days()
        self.equipment: list[Equipment] = []
        self.downtimes: list[Downtime] = []
        self.calls: list[Call] = []
        self.moves: list[Move] = []
        self._uid = 0
        self._serials_used: dict[int, bool] = {}

    # ------------------------------------------------------------------ outils
    def _next_uid(self) -> int:
        self._uid += 1
        return self._uid

    def _active_range(self, eq: Equipment) -> tuple[int, int]:
        start = self.sim_start if eq.active_from is None else C.local_midnight_utc(eq.active_from)
        end = self.p_end + 10 * DAY if eq.active_until is None else C.local_midnight_utc(eq.active_until)
        return start, end

    def _new_container(self, rng: random.Random) -> Container:
        low, high = C.SERIAL_RANGE[self.terminal]
        while True:
            serial = rng.randrange(low, high)
            if serial in self._serials_used:
                continue
            owner = weighted(rng, C.OWNER_PREFIXES)[0]
            base = f"{owner}{serial:06d}"
            check = iso6346_check_digit(base)
            if check == 10:
                continue
            self._serials_used[serial] = True
            iso, teu, _ = weighted(rng, C.ISO_TYPES)
            weight = rng.randint(*C.WEIGHT_KG)
            return Container(self._next_uid(), f"{base}{check}", iso, teu, weight)

    # ------------------------------------------------------------------ engins
    def _shared_machine(self, label: str) -> tuple[date, str]:
        """Attributs d'une machine connue de deux terminaux (SC27 de T1, devenu SC41 de T2)."""
        rng = derive(self.seed, "machine", label)
        return self._random_service_date(rng), rng.choice(("SCR-3", "SCR-4"))

    @staticmethod
    def _random_service_date(rng: random.Random) -> date:
        return date(2008, 1, 1) + timedelta(days=rng.randrange(0, (date(2025, 6, 30) - date(2008, 1, 1)).days))

    def _build_equipment(self) -> None:
        rng = derive(self.seed, self.terminal, "equipment")
        tos = self.cfg.tos
        ev = C.EQUIPMENT_EVENTS

        def make(code: str, kind: str, **kwargs) -> Equipment:
            model = rng.choice(("QCX-50", "QCX-65")) if kind == C.QC else rng.choice(("SCR-3", "SCR-4"))
            since = self._random_service_date(rng)
            return Equipment(code, kind, since, [(None, model)], **kwargs)

        eqs: list[Equipment] = []
        if tos == "alpha":
            eqs += [make(f"QC{i:02d}", C.QC) for i in range(1, self.cfg.qc_count + 1)]
            for i in range(1, self.cfg.sc_count + 1):
                eq = make(f"SC{i:02d}", C.SC)
                if self.terminal == "T1" and i == 27:
                    since, model = self._shared_machine("T1-SC27")
                    eq = Equipment("SC27", C.SC, since, [(None, model)], active_until=ev["sc27_transfer"])
                eqs.append(eq)
            if self.terminal == "T2":
                since, model = self._shared_machine("T1-SC27")
                eqs.append(Equipment("SC41", C.SC, since, [(None, model)], active_from=ev["sc27_transfer"]))
        elif tos == "beta":
            eqs += [make(f"STS-{i}", C.QC) for i in range(1, self.cfg.qc_count + 1)]
            sts7 = ev["sts7_in_service"]
            eqs.append(Equipment("STS-7", C.QC, sts7, [(None, rng.choice(("QCX-50", "QCX-65")))], active_from=sts7))
            for i in range(1, self.cfg.sc_count + 1):
                eq = make(f"SC-{i:02d}", C.SC)
                if i == 5:
                    eq.models = [(None, "SCR-4"), (ev["sc05_new_model"], "SCR-4E")]
                eqs.append(eq)
        else:
            eqs += [make(f"GRUE_{chr(ord('A') + i)}", C.QC) for i in range(self.cfg.qc_count)]
            for i in range(1, self.cfg.sc_count + 1):
                eq = make(f"CAVALIER_{i:02d}", C.SC)
                if i == 16:
                    eq.active_until = ev["cavalier16_retired"]
                eqs.append(eq)
        self.equipment = eqs
        self.eq_by_code = {eq.code: eq for eq in eqs}
        self.qcs = [eq for eq in eqs if eq.kind == C.QC]
        self.scs = [eq for eq in eqs if eq.kind == C.SC]

    # ------------------------------------------------------------------ arrêts
    def _build_downtimes(self) -> None:
        rng = derive(self.seed, self.terminal, "downtimes")
        downs: list[Downtime] = []
        for eq in self.equipment:
            start, end = self._active_range(eq)
            limit = min(end, self.p_end + 2 * DAY)
            t = start + int(rng.expovariate(1 / (C.BREAKDOWN_MEAN_INTERVAL_DAYS * DAY)))
            while t < limit:
                duration = int(rng.uniform(*C.BREAKDOWN_HOURS) * HOUR)
                if t + duration <= end:
                    reason = rng.choice(C.BREAKDOWN_REASONS[eq.kind])
                    downs.append(Downtime(self._next_uid(), eq.code, C.BREAKDOWN, t, t + duration, reason))
                t += int(rng.expovariate(1 / (C.BREAKDOWN_MEAN_INTERVAL_DAYS * DAY)))
            for month_start in (date(2026, 10, 1), date(2026, 11, 1)):
                m0 = C.local_midnight_utc(month_start)
                m1 = C.local_midnight_utc(month_start.replace(month=month_start.month + 1))
                lo, hi = max(m0, start), min(m1, end) - 8 * HOUR
                if hi <= lo:
                    continue
                t = rng.randrange(lo, hi)
                duration = int(rng.uniform(*C.MAINTENANCE_HOURS) * HOUR)
                downs.append(Downtime(self._next_uid(), eq.code, C.MAINTENANCE, t, t + duration, "scheduled"))

        if self.cfg.tos == "alpha":
            # Panne qui couvre les deux occurrences de 2 h à 3 h le 25 octobre (01 h 40 à 03 h 20).
            day = C.AMBIGUOUS_DAY
            candidates = [eq for eq in self.scs if eq.listed_on(day)]
            eq = rng.choice(candidates)
            downs.append(Downtime(self._next_uid(), eq.code, C.BREAKDOWN, C.utc_ts(2026, 10, 24, 23, 40),
                                  C.utc_ts(2026, 10, 25, 2, 20), rng.choice(C.BREAKDOWN_REASONS[C.SC]),
                                  tag="ambiguous_hour"))
        if self.terminal == "T4":
            # Arrêts du 12 novembre utilisés par le rectificatif v03 de downtimes.
            day = date(2026, 11, 12)
            sc = rng.choice([eq for eq in self.scs if eq.listed_on(day)])
            start = C.local_time_utc(day, 10) + rng.randrange(0, 2 * HOUR)
            downs.append(Downtime(self._next_uid(), sc.code, C.BREAKDOWN, start,
                                  start + rng.randrange(2 * HOUR, 4 * HOUR), rng.choice(C.BREAKDOWN_REASONS[C.SC]),
                                  tag="rect_forgotten"))
            qc = rng.choice(self.qcs)
            start = C.local_time_utc(day, 1) + rng.randrange(0, HOUR)
            downs.append(Downtime(self._next_uid(), qc.code, C.BREAKDOWN, start,
                                  start + rng.randrange(2 * HOUR, 4 * HOUR), rng.choice(C.BREAKDOWN_REASONS[C.QC]),
                                  tag="rect_modified"))
        downs.sort(key=lambda d: (d.start, d.uid))
        self.downtimes = downs
        per_eq: dict[str, list[tuple[int, int]]] = {eq.code: [] for eq in self.equipment}
        for d in downs:
            per_eq[d.che].append((d.start, d.end))
        self.down = {code: _DownCalendar(iv) for code, iv in per_eq.items()}

    # ------------------------------------------------------------------ escales
    @staticmethod
    def _lognormal_mu(mean: float, low: float, high: float, sigma: float) -> float:
        """mu d'une loi log-normale tronquée à [low, high] dont la moyenne vaut mean."""

        def phi(x: float) -> float:
            return 0.5 * (1 + math.erf(x / math.sqrt(2)))

        def truncated_mean(mu: float) -> float:
            la, lb = math.log(low), math.log(high)
            num = phi((lb - mu - sigma ** 2) / sigma) - phi((la - mu - sigma ** 2) / sigma)
            den = phi((lb - mu) / sigma) - phi((la - mu) / sigma)
            return math.exp(mu + sigma ** 2 / 2) * num / den

        lo, hi = math.log(low), math.log(high)
        for _ in range(80):
            mid = (lo + hi) / 2
            if truncated_mean(mid) < mean:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def _call_size(self, rng: random.Random) -> int:
        """Taille asymétrique : beaucoup de petites escales, quelques grosses, moyenne visée tenue."""
        mean, low, high = self.cfg.call_moves
        sigma = 0.55
        mu = self._lognormal_mu(mean, low, high, sigma)
        while True:
            value = int(round(rng.lognormvariate(mu, sigma)))
            if low <= value <= high:
                return value

    def _vessel(self, rng: random.Random, fleet: list[dict], eta: int) -> dict:
        free = [v for v in fleet if v["busy_until"] <= eta]
        if free and rng.random() < 0.7:
            vessel = rng.choice(free)
        else:
            while True:
                name = f"{rng.choice(_VESSEL_WORDS_A)} {rng.choice(_VESSEL_WORDS_B)}"
                if all(v["name"] != name for v in fleet):
                    break
            first_six = f"1{rng.randrange(0, 100000):05d}"
            vessel = {"imo": f"{first_six}{imo_check_digit(first_six)}", "name": name,
                      "voyage": rng.randrange(1, 900), "busy_until": 0}
            fleet.append(vessel)
        vessel["voyage"] += 1
        vessel["busy_until"] = eta + 10 * DAY
        return vessel

    def _call_code(self, seq: int, eta: int) -> str:
        if self.cfg.tos == "alpha":
            return f"C26{seq:05d}"
        if self.cfg.tos == "beta":
            return f"VC-{seq:06d}"
        return f"ESC2026/{seq:04d}"

    def _schedule_calls(self) -> None:
        rng = derive(self.seed, self.terminal, "calls")
        cfg = self.cfg
        arrivals: list[dict] = []
        # Escales déjà à quai le 1er octobre à 0 h : accostage choisi pour couvrir minuit.
        for _ in range(rng.randint(*cfg.at_berth_oct1)):
            arrivals.append({"pre": True, "frac": rng.uniform(0.2, 0.6)})
        last_day = C.PERIOD_LAST + timedelta(days=C.ETA_LOOKAHEAD_DAYS)
        day = C.PERIOD_FIRST
        while day <= last_day:
            d0 = C.local_midnight_utc(day)
            d1 = C.local_midnight_utc(day + timedelta(days=1))
            count = rng.randint(*cfg.arrivals_per_day)
            for i in range(count):
                if day == C.PERIOD_LAST and i == 0:
                    eta = C.local_time_utc(day, 14) + rng.randrange(0, 4 * HOUR)
                else:
                    eta = rng.randrange(d0, d1)
                arrivals.append({"pre": False, "eta": eta - eta % 1800})
            day += timedelta(days=1)

        sizes_rng = derive(self.seed, self.terminal, "call_sizes")
        for arr in arrivals:
            arr["n_moves"] = self._call_size(sizes_rng)
            arr["n_qc"] = sizes_rng.randint(*cfg.qc_per_call)
            arr["rate"] = sizes_rng.uniform(*C.QC_RATE_PER_HOUR)
            overhead = sizes_rng.uniform(*C.BERTH_OVERHEAD_HOURS) * HOUR
            arr["pre_work"] = int(overhead * sizes_rng.uniform(0.35, 0.6))
            arr["post_work"] = int(overhead) - arr["pre_work"]
            if arr["pre"]:
                est = arr["pre_work"] + arr["post_work"] + arr["n_moves"] / (arr["n_qc"] * arr["rate"]) * HOUR
                est = max(est, C.BERTH_MIN_HOURS * HOUR)
                berthed = self.p0 - int(arr["frac"] * est)
                arr["berthed_target"] = berthed - berthed % 60
                arr["ata"] = arr["berthed_target"] - rng.randrange(HOUR // 2, 2 * HOUR)
                arr["ata"] -= arr["ata"] % 60
                arr["eta"] = arr["ata"] - rng.randrange(-2 * HOUR, 3 * HOUR)
                arr["eta"] -= arr["eta"] % 1800
            else:
                ata = arr["eta"] + rng.randrange(-2 * HOUR, 4 * HOUR)
                arr["ata"] = ata - ata % 60

        # Numéros d'escale dans l'ordre des ETA (ordre de création dans le TOS).
        start_seq = rng.randrange(300, 700)
        for seq, arr in enumerate(sorted(arrivals, key=lambda a: (a["eta"], a["ata"])), start=start_seq):
            arr["code"] = self._call_code(seq, arr["eta"])

        fleet: list[dict] = []
        slots = [self.sim_start] * cfg.max_at_berth
        qc_free = {qc.code: self.sim_start for qc in self.qcs}
        move_rng = derive(self.seed, self.terminal, "quay_moves")
        for arr in sorted(arrivals, key=lambda a: (not a["pre"], a["ata"], a["eta"])):
            vessel = self._vessel(rng, fleet, arr["eta"])
            slot_idx = min(range(len(slots)), key=lambda i: (slots[i], i))
            if arr["pre"]:
                berthed = max(arr["berthed_target"], slots[slot_idx])
            else:
                berthed = max(arr["ata"] + rng.randrange(HOUR // 2, 3 * HOUR // 2), slots[slot_idx])
            berthed -= berthed % 60
            # Portiques libres et hors arrêt à l'accostage, au moins un.
            while True:
                free = [qc.code for qc in self.qcs
                        if qc_free[qc.code] <= berthed and self._listed_at(qc, berthed)
                        and not self.down[qc.code].overlaps(berthed, berthed + 60)]
                if free:
                    break
                berthed += 600
            n_moves, n_qc, rate = arr["n_moves"], arr["n_qc"], arr["rate"]
            fixed = arr["pre_work"] + arr["post_work"]
            limit = 44 * HOUR
            while fixed + n_moves / (n_qc * rate) * HOUR > limit and n_qc < len(free):
                n_qc += 1  # escale trop longue : un portique de plus s'il en reste un de libre
            n_qc = max(1, min(n_qc, len(free)))
            if fixed + n_moves / (n_qc * rate) * HOUR > limit:
                n_moves = max(cfg.call_moves[1], int((limit - fixed) / HOUR * n_qc * rate))
            chosen = sorted(move_rng.sample(free, n_qc))
            call = Call(self._next_uid(), arr["code"], vessel["imo"], vessel["name"],
                        f"{vessel['voyage']:03d}{rng.choice('NSEW')}", arr["eta"], arr["ata"], berthed, 0, chosen)
            departed, releases = self._schedule_quay_moves(call, n_moves, rate, arr["pre_work"],
                                                          arr["post_work"], move_rng)
            call.departed = departed
            for code, release in releases.items():
                qc_free[code] = release
            slots[slot_idx] = departed
            self.calls.append(call)
        self.calls.sort(key=lambda c: (c.eta, c.uid))

    def _listed_at(self, eq: Equipment, ts: int) -> bool:
        return eq.listed_on(C.business_date(ts))

    def _schedule_quay_moves(self, call: Call, n_moves: int, rate: float, pre_work: int, post_work: int,
                             rng: random.Random) -> tuple[int, dict[str, int]]:
        pairs = int(round(n_moves * C.RESTOW_SHARE_OF_QUAY / 2))
        rest = n_moves - 2 * pairs
        n_dis = int(round(rest * rng.uniform(0.4, 0.6)))
        n_load = rest - n_dis
        created = call.ata

        def new_move(category: str, origin: str, dest: str) -> Move:
            move = Move(self._next_uid(), category, origin, dest, created, call=call)
            self.moves.append(move)
            return move

        discharges = [new_move(C.DISCHARGE, C.VESSEL, C.YARD) for _ in range(n_dis)]
        loads = [new_move(C.LOAD, C.YARD, C.VESSEL) for _ in range(n_load)]
        restow_out, restow_in = [], []
        for _ in range(pairs):
            out = new_move(C.RESTOW, C.VESSEL, C.YARD)
            back = new_move(C.RESTOW, C.YARD, C.VESSEL)
            out.restow_pair, back.restow_pair = back.uid, out.uid
            restow_out.append(out)
            restow_in.append(back)
        # 1 % des mouvements planifiés sont annulés avant de commencer (jamais un restow).
        for move in discharges + loads:
            if rng.random() < C.CANCEL_RATE_PLANNED:
                move.cancelled = rng.randrange(created, max(created + 60, call.berthed + pre_work))
        dis_phase = [m for m in discharges if m.cancelled is None] + restow_out
        rng.shuffle(dis_phase)
        load_phase = [m for m in loads if m.cancelled is None]
        rng.shuffle(load_phase)
        load_phase = restow_in + load_phase

        work_start = call.berthed + pre_work
        deadline = call.berthed + int(C.BERTH_MAX_HOURS * HOUR) - post_work
        qc_time = {qc: work_start for qc in call.qcs}
        qc_rate = {qc: rate * rng.uniform(0.92, 1.08) for qc in call.qcs}
        qc_last = {qc: call.berthed for qc in call.qcs}
        by_uid = {m.uid: m for m in restow_out}
        dropped: set[int] = set()
        for move in dis_phase + load_phase:
            if move.uid in dropped:
                continue
            qc = min(call.qcs, key=lambda q: (qc_time[q], q))
            spacing = 3600 / qc_rate[qc] * rng.uniform(0.6, 1.4)
            duration = int(rng.uniform(55, max(60, 0.8 * spacing)))
            earliest = qc_time[qc]
            if move.restow_pair is not None and move.origin == C.YARD:
                partner = by_uid[move.restow_pair]
                if partner.end is None:
                    dropped.add(move.uid)
                    continue
                earliest = max(earliest, partner.end + 900)
            start = self.down[qc].next_clear(int(earliest), duration)
            if start + duration > deadline:
                if move.restow_pair is not None and move.origin == C.VESSEL:
                    dropped.add(move.restow_pair)
                elif move.restow_pair is not None:
                    # Rechargement impossible avant le départ : la première ligne devient un déchargement.
                    partner = by_uid[move.restow_pair]
                    partner.category, partner.restow_pair = C.DISCHARGE, None
                dropped.add(move.uid)
                continue
            move.che, move.start, move.end = qc, start, start + duration
            qc_time[qc] = start + spacing
            qc_last[qc] = start + duration
        if dropped:
            self.moves = [m for m in self.moves if m.uid not in dropped]
        last_end = max(qc_last.values())
        departed = max(last_end + post_work, call.berthed + int(C.BERTH_MIN_HOURS * HOUR))
        departed = min(departed, call.berthed + int(C.BERTH_MAX_HOURS * HOUR))
        departed -= departed % 60
        departed = max(departed, last_end + 60)
        return departed, qc_last

    # ------------------------------------------------------------------ parc
    def _occupancy_target(self, index: int, phases: tuple[float, float]) -> float:
        base = 0.66 + 0.06 * math.sin(2 * math.pi * index / 23 + phases[0]) \
            + 0.025 * math.sin(2 * math.pi * index / 9 + phases[1])
        base = C.INITIAL_OCCUPANCY + (base - C.INITIAL_OCCUPANCY) * min(1.0, (index + 1) / 6)
        if self.terminal == "T4":
            peak = (C.T4_PEAK_DAY - C.PERIOD_FIRST).days
            weight = math.exp(-((index - peak) / 5) ** 2)
            base = base * (1 - weight) + C.T4_PEAK_OCCUPANCY * weight
        return base

    def _run_yard(self) -> None:
        cfg = self.cfg
        rng = derive(self.seed, self.terminal, "yard")
        plan_rng = derive(self.seed, self.terminal, "day_plan")
        capacity = cfg.capacity_teu
        phases = (plan_rng.uniform(0, 2 * math.pi), plan_rng.uniform(0, 2 * math.pi))

        pool: list[Container] = []      # conteneurs en parc, disponibles
        pool_pos: dict[int, int] = {}
        in_yard: dict[int, Container] = {}  # conteneurs comptés dans le stock
        stock_teu = 0.0

        def pool_add(cont: Container) -> None:
            pool_pos[cont.uid] = len(pool)
            pool.append(cont)

        def pool_take(index: int) -> Container:
            cont = pool[index]
            last = pool.pop()
            if last.uid != cont.uid:
                pool[index] = last
                pool_pos[last.uid] = index
            del pool_pos[cont.uid]
            return cont

        def pool_take_random() -> Container | None:
            if not pool:
                return None
            return pool_take(rng.randrange(len(pool)))

        # Stock de départ, quelques jours avant le 1er octobre.
        target = (C.INITIAL_OCCUPANCY - 0.01) * capacity
        while stock_teu < target:
            cont = self._new_container(rng)
            cont.in_yard_since = self.sim_start - rng.randrange(DAY, 30 * DAY)
            in_yard[cont.uid] = cont
            stock_teu += cont.teu
            pool_add(cont)

        events: list[tuple] = []
        seq = 0

        def push(ts: int, prio: int, kind: str, payload) -> None:
            nonlocal seq
            seq += 1
            heapq.heappush(events, (ts, prio, seq, kind, payload))

        # Solde des mouvements de quai par journée, pour piloter les entrées et sorties à la porte.
        quay_net: dict[date, int] = {}
        for move in self.moves:
            if move.end is None:
                continue
            sign = 1 if move.dest == C.YARD else -1
            day = C.business_date(move.end)
            quay_net[day] = quay_net.get(day, 0) + sign
        for call in self.calls:
            push(call.ata, 2, "ata", call)
        quay_by_call: dict[int, list[Move]] = {}
        for move in self.moves:
            quay_by_call.setdefault(move.call.uid, []).append(move)
        for index, day in enumerate(self.days):
            push(C.local_midnight_utc(day), 0, "day", (index, day))
        push(self.p_end, 0, "close", None)

        self.yard_end_of_day: dict[date, tuple[int, float]] = {}
        self.initial_stock: list[Container] = []
        new_moves: list[Move] = []
        sc_busy = {sc.code: 0 for sc in self.scs}

        while events:
            ts, _prio, _seq, kind, payload = heapq.heappop(events)
            if kind == "day" or kind == "close":
                if ts == self.p0:
                    self.initial_stock = sorted(in_yard.values(), key=lambda c: (c.in_yard_since, c.number))
                else:
                    self.yard_end_of_day[C.business_date(ts - 1)] = (len(in_yard), round(stock_teu, 2))
                if kind == "close":
                    break
                index, day = payload
                self._plan_day(index, day, phases, stock_teu, quay_net.get(day, 0), plan_rng, push)
            elif kind == "ata":
                for move in quay_by_call.get(payload.uid, []):
                    if move.category == C.DISCHARGE or (move.category == C.RESTOW and move.origin == C.VESSEL):
                        move.container = self._new_container(rng)
                    elif move.category == C.LOAD:
                        move.container = pool_take_random() or self._new_container(rng)
                    if move.cancelled is not None:
                        if move.category == C.LOAD:
                            push(move.cancelled, 2, "release", move.container)
                        continue
                    if move.start is None:
                        continue
                    if move.dest == C.YARD:
                        push(move.end, 1, "enter", move)
                    else:
                        push(move.end, 1, "leave", move)
                for move in quay_by_call.get(payload.uid, []):
                    if move.category == C.RESTOW and move.origin == C.YARD:
                        move.container = next(m.container for m in quay_by_call[payload.uid]
                                              if m.uid == move.restow_pair)
            elif kind == "release":
                pool_add(payload)
            elif kind == "enter":
                move = payload
                cont = move.container
                cont.in_yard_since = move.end
                in_yard[cont.uid] = cont
                stock_teu += cont.teu
                if move.category != C.RESTOW:
                    pool_add(cont)
            elif kind == "leave":
                cont = payload.container
                if cont.uid in in_yard:
                    del in_yard[cont.uid]
                    stock_teu -= cont.teu
            elif kind == "shift_end":
                pool_add(payload.container)
            elif kind == "start":
                category, duration, tag = payload
                end = ts + duration
                if category == C.GATE_IN and stock_teu + 2.25 > C.HARD_CAP_OCCUPANCY * capacity:
                    push(ts + 1800, 3, "start", payload)  # parc presque plein : entrée retardée
                    continue
                day = C.business_date(ts)
                candidates = [sc.code for sc in self.scs
                              if sc_busy[sc.code] <= ts and sc.listed_on(day)
                              and not self.down[sc.code].overlaps(ts, end)]
                if not candidates:
                    push(ts + 120, 3, "start", payload)
                    continue
                if category == C.GATE_IN:
                    cont = self._new_container(rng)
                    origin, dest = C.GATE, C.YARD
                else:
                    cont = pool_take_random()
                    if cont is None:
                        continue
                    origin, dest = (C.YARD, C.GATE) if category == C.GATE_OUT else (C.YARD, C.YARD)
                sc = rng.choice(candidates)
                sc_busy[sc] = end
                move = Move(self._next_uid(), category, origin, dest, ts, container=cont, che=sc,
                            start=ts, end=end, tag=tag)
                new_moves.append(move)
                if category == C.GATE_IN:
                    push(end, 1, "enter", move)
                elif category == C.GATE_OUT:
                    push(end, 1, "leave", move)
                else:
                    push(end, 1, "shift_end", move)
        self.moves.extend(new_moves)

    def _plan_day(self, index: int, day: date, phases: tuple[float, float], stock_teu: float,
                  quay_net_boxes: int, rng: random.Random, push) -> None:
        cfg = self.cfg
        d0 = C.local_midnight_utc(day)
        d1 = C.local_midnight_utc(day + timedelta(days=1))
        hours = (d1 - d0) / HOUR
        factor = rng.uniform(1 - C.DAY_VARIATION, 1 + C.DAY_VARIATION)
        if day.weekday() == 6:
            factor *= C.SUNDAY_FACTOR
        factor *= hours / 24
        non_quay = int(round(cfg.base_moves * factor * C.SHARE_NON_QUAY))
        yard_shifts = int(round(non_quay * C.SHARE_YARD_SHIFT / C.SHARE_NON_QUAY))
        gate_total = non_quay - yard_shifts
        avg_teu = 1.6
        target_teu = self._occupancy_target(index, phases) * cfg.capacity_teu
        needed = (target_teu - stock_teu) / avg_teu - quay_net_boxes
        diff = max(-0.6 * gate_total, min(0.6 * gate_total, needed))
        gate_in = int(round((gate_total + diff) / 2))
        gate_out = gate_total - gate_in
        g0 = C.local_time_utc(day, C.GATE_HOURS[0])
        g1 = C.local_time_utc(day, C.GATE_HOURS[1])
        for category, count in ((C.GATE_IN, gate_in), (C.GATE_OUT, gate_out)):
            for _ in range(count):
                push(rng.randrange(g0, g1), 3, "start", (category, rng.randrange(240, 900), ""))
        for _ in range(yard_shifts):
            push(rng.randrange(d0, d1), 3, "start", (C.YARD_SHIFT, rng.randrange(180, 720), ""))
        if cfg.tos == "alpha" and day == C.AMBIGUOUS_DAY:
            # Mouvements commencés pendant la première occurrence de 2 h à 3 h, finis pendant la seconde.
            first = C.utc_ts(2026, 10, 25, 0, 0)  # 02:00 heure d'été
            for _ in range(C.AMBIGUOUS_MIN_MOVES + 8):
                start = first + rng.randrange(44 * 60, 57 * 60)
                end = first + HOUR + rng.randrange(60, 12 * 60)
                push(start, 3, "start", (C.YARD_SHIFT, end - start, "ambiguous_hour"))

    # ------------------------------------------------------------------ résultat
    def run(self) -> TerminalTruth:
        self._build_equipment()
        self._build_downtimes()
        self._schedule_calls()
        self._run_yard()
        visible = [m for m in self.moves
                   if m.created < self.p_end and (m.final_time is None or m.final_time >= self.p0)]
        visible.sort(key=lambda m: (m.created, m.uid))
        calls = [c for c in self.calls
                 if c.eta - C.ETA_ANNOUNCE_DAYS * DAY < self.p_end and c.departed >= self.p0]
        downtimes = [d for d in self.downtimes if d.start < self.p_end and d.end >= self.p0]
        return TerminalTruth(self.terminal, self.cfg.tos, self.cfg.capacity_teu, self.equipment, downtimes,
                             calls, visible, self.initial_stock, self.yard_end_of_day)


def simulate(terminal: str, seed: int) -> TerminalTruth:
    return TerminalSimulation(terminal, seed).run()
