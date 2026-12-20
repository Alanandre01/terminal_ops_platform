"""Mise en page Markdown des fiches de profilage et du rapprochement des anomalies.

Aucune date ni heure d'exécution dans les fichiers produits : relancé sur les mêmes données, le script
redonne exactement les mêmes fichiers.
"""

from __future__ import annotations

import pandas as pd

import profiling_tables as T
from anomaly_detectors import CALL_IMO, MOVES, STOCK_CONTAINER, changeover_moves, written_backwards
from deposit_reader import FEEDS, TERMINALS_OF_TOS
from formatting import fmt_int, fmt_pct, md_table
from reconciliation import Reconciliation, file_key

TOS_TITLE = {"alpha": "TOS Alpha", "beta": "TOS Beta", "gamma": "TOS Gamma"}
FEED_TITLE = {"moves": "Mouvements (`moves`)", "vessel_calls": "Escales (`vessel_calls`)",
              "equipment": "Engins (`equipment`)", "downtimes": "Arrêts (`downtimes`)",
              "yard_check": "Contrôle du parc (`yard_check`)", "initial_stock": "Stock initial (`initial_stock`)"}
STATUS_LABEL = {"file": "fichier", "line": "ligne"}
FILE_LEVEL_TYPES = {"added_column", "late_day", "late_deposit", "refused_deposit", "schema_change"}
TRUTH_FILE = "generator/output/_truth/anomalies.csv"

HEADER = ("Fichier généré par `ingestion/profiling/profile_sources.py`. Ne pas le modifier à la main : "
          "relancer le script. La lecture des chiffres est dans [lecture.md](lecture.md).")


def _hours(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _concat_terminals(data: dict, tos: str, feed: str) -> pd.DataFrame:
    return pd.concat([data[(t, feed)] for t in TERMINALS_OF_TOS[tos]], ignore_index=True)


# ---------------------------------------------------------------- fiche d'un TOS

def render_fiche(tos: str, data: dict, headers: dict, found: pd.DataFrame, tables: dict) -> str:
    terminals = TERMINALS_OF_TOS[tos]
    out = [f"# Fiche de profilage - {TOS_TITLE[tos]} ({', '.join(terminals)})", "", HEADER, ""]
    out += _section_deposits(terminals, tables)
    out += _section_volumes(terminals, tables)
    out += _section_keys(tos, terminals, data)
    out += _section_columns(tos, data, headers)
    out += _section_dates(tos, data)
    out += _section_content(tos, terminals, data, tables)
    out += _section_found(terminals, found)
    return "\n".join(out).rstrip() + "\n"


def _section_deposits(terminals, tables) -> list[str]:
    frame = tables["deposits"]
    frame = frame[frame["terminal"].isin(terminals)]
    rows = [[r.terminal, r.days, fmt_int(r.data_files), r.manifests, r.versions, _hours(r.megabytes),
             f"{_hours(r.min_h)} / {_hours(r.median_h)} / {_hours(r.max_h)}", r.after_4h, r.two_days_or_more]
            for r in frame.itertuples()]
    return ["## 1. Dépôts", "",
            "Le délai se mesure sur `deposited_at_utc` du manifeste `v01`, en heures après minuit de J+1, heure de Paris.",
            "L'heure limite est J+1 à 4 h (accord d'interface, section 7).", "",
            md_table(["Terminal", "Journées", "Fichiers de données", "Manifestes", "Versions des manifestes",
                      "Taille (Mo)", "Délai min / médiane / max (h)", "Dépôts après 4 h", "Journées livrées à J+2 ou plus"],
                     rows), "",
            "Format des fichiers de données (accord d'interface : UTF-8 sans BOM pour Alpha et Beta, Windows-1252 pour Gamma, "
            "fins de ligne LF) :", "",
            md_table(["Terminal", "Fichiers de données", "Illisibles en UTF-8", "Avec BOM", "Avec fins de ligne CRLF"],
                     [[r.terminal, fmt_int(r.files), fmt_int(r.not_utf8), fmt_int(r.bom), fmt_int(r.crlf)]
                      for r in tables["encoding"][tables["encoding"]["terminal"].isin(terminals)].itertuples()]), ""]


def _section_volumes(terminals, tables) -> list[str]:
    frame = tables["volumes"]
    frame = frame[frame["terminal"].isin(terminals)]
    rows = [[r.terminal, f"`{r.feed}`", r.files, fmt_int(r.rows), f"{fmt_int(r.min)} / {fmt_int(r.mean)} / {fmt_int(r.max)}",
             fmt_int(r.latest_rows)] for r in frame.itertuples()]
    return ["## 2. Volumes", "",
            "Toutes versions déposées. La dernière colonne ne garde, pour chaque journée, que la version la plus haute du flux.", "",
            md_table(["Terminal", "Flux", "Fichiers", "Lignes", "Lignes par fichier min / moy / max",
                      "Lignes de la dernière version"], rows), ""]


def _section_keys(tos: str, terminals, data) -> list[str]:
    out = ["## 3. Clés candidates", "",
           "Une clé candidate est testée sur toutes les lignes reçues du terminal. \"Répétée dans un fichier\" compte les lignes "
           "dont la clé est déjà dans le même fichier ; \"sur plusieurs journées\" et \"sur plusieurs versions\" comptent les valeurs "
           "de clé qui reviennent (un mouvement non terminé revient chaque jour).", ""]
    rows = []
    for feed in FEEDS:
        for terminal in terminals:
            for columns in T.KEY_CANDIDATES[tos][feed]:
                s = T.key_stats(data[(terminal, feed)], columns)
                rows.append([f"`{feed}`", terminal, f"`{s['key']}`", fmt_int(s["rows"]), fmt_int(s["distinct"]),
                             fmt_int(s["missing"]), fmt_int(s["repeated_in_file"]), fmt_int(s["in_several_days"]),
                             fmt_int(s["in_several_versions"])])
    out += [md_table(["Flux", "Terminal", "Clé", "Lignes", "Valeurs distinctes", "Clé absente", "Répétée dans un fichier",
                      "Sur plusieurs journées", "Sur plusieurs versions"], rows), ""]
    if len(terminals) == 2:
        shared = [[f"`{feed}`", f"`{T.KEY_CANDIDATES[tos][feed][0][0]}`",
                   fmt_int(T.shared_between_terminals(data, tos, terminals, feed))] for feed in FEEDS]
        out += [f"Valeurs de la première clé présentes dans {terminals[0]} et dans {terminals[1]} (ADR 003 : la clé "
                "canonique contient le terminal) :", "", md_table(["Flux", "Colonne", "Valeurs communes"], shared), ""]
    return out


def _section_columns(tos: str, data, headers) -> list[str]:
    out = ["## 4. Colonnes", "",
           "Une ligne par colonne source, tous terminaux du TOS confondus. Valeurs absentes : champ vide ou `null`. "
           f"Jusqu'à {T.MAX_CODES} valeurs distinctes, la colonne est décrite par ses valeurs (`valeur` (lignes)) ; au-delà, par "
           "ses formes (chiffre 9, majuscule A, minuscule a, le reste tel quel) et leur part.", ""]
    for feed in FEEDS:
        frame = _concat_terminals(data, tos, feed)
        profile = T.profile_columns(frame, headers)
        rows = [[f"`{r.column}`", f"{fmt_int(r.missing)} ({r.missing_pct})", fmt_int(r.distinct), r.detail]
                for r in profile.itertuples()]
        out += [f"### {FEED_TITLE[feed]}", "", md_table(["Colonne", "Absentes", "Distinctes", "Valeurs ou formes"], rows), ""]
    return out


def _section_dates(tos: str, data) -> list[str]:
    rows = []
    for feed in FEEDS:
        dates = T.profile_dates(_concat_terminals(data, tos, feed))
        rows += [[f"`{feed}`", f"`{r.column}`", r.format, r.share, fmt_int(r.other), r.min, r.max] for r in dates.itertuples()]
    return ["## 5. Formats de date et d'heure", "",
            "Les colonnes dont la forme dominante est une date ou une heure connue. \"Hors format\" : valeurs présentes dont la "
            "forme diffère de la forme dominante. Les bornes sont dans le format d'origine ; l'epoch est converti en UTC.", "",
            md_table(["Flux", "Colonne", "Format", "Part", "Hors format", "Plus ancienne", "Plus récente"], rows), ""]


def _section_content(tos: str, terminals, data, tables) -> list[str]:
    out = ["## 6. Contrôles de contenu", "", "### 6.1 Numéros de conteneur", ""]
    rows = []
    for feed in ("moves", "initial_stock"):
        column = MOVES[tos]["container"] if feed == "moves" else STOCK_CONTAINER[tos]
        info = T.container_forms(_concat_terminals(data, tos, feed), column)
        shapes = ", ".join(f"`{m}` {fmt_int(n)}" for m, n in info["forms"].items())
        rows.append([f"`{feed}`", fmt_int(info["rows"]), shapes,
                     f"{fmt_int(info['invalid'])} ({fmt_pct(info['invalid'], info['rows'])})"])
    out += [md_table(["Flux", "Lignes", "Formes reçues (lignes)", "Chiffre de contrôle faux après normalisation"], rows), "",
            "### 6.2 Numéros IMO des escales", ""]
    imo = T.imo_validity(_concat_terminals(data, tos, "vessel_calls"), CALL_IMO[tos])
    out += [f"{fmt_int(imo['rows'])} lignes, {fmt_int(imo['distinct'])} numéros distincts ; chiffre de contrôle faux : "
            f"{fmt_int(imo['distinct_invalid'])} numéros ({fmt_int(imo['invalid_rows'])} lignes). Formes : "
            + ", ".join(f"`{m}` {fmt_int(n)}" for m, n in imo["forms"].items()) + ".", "",
            "### 6.3 Manifestes", "",
            "Constat seulement, aucun rejet : lignes lues par ce script contre `row_count`, taille et somme SHA-256 de chaque "
            "fichier listé. Le contrôle qui refuse un dépôt est celui de la story 8.", ""]
    checks = tables["manifest_checks"]
    rows = []
    for terminal in terminals:
        mine = checks[checks["terminal"] == terminal]
        rows.append([terminal, fmt_int(len(mine)), int((~mine["exists"]).sum()), int((~mine["rows_ok"]).sum()),
                     int((~mine["size_ok"]).sum()), int((~mine["sha_ok"]).sum())])
    out += [md_table(["Terminal", "Fichiers listés", "Absents", "Lignes lues différentes de `row_count`",
                      "Taille différente", "Somme SHA-256 fausse"], rows), "",
            "### 6.4 Engins absents une partie de la période ou changeant de modèle", ""]
    history = T.equipment_history(_concat_terminals(data, tos, "equipment"), tos)
    rows = [[r.terminal, f"`{r.code}`", r.first_day, r.last_day, f"{r.days} sur {r.period_days}", r.models]
            for r in history.itertuples()]
    out += [md_table(["Terminal", "Engin", "Première journée", "Dernière journée", "Journées présent", "Modèles distincts"], rows), ""]
    return out


def _section_found(terminals, found: pd.DataFrame) -> list[str]:
    mine = found[found["terminal"].isin(terminals)].assign(file_key=lambda f: f["file_name"].map(file_key))
    counts = mine.drop_duplicates(["anomaly_type", "terminal", "file_key", "record_id"]) \
        .groupby(["anomaly_type", "terminal"]).size()
    rows = [[f"`{t}`", term, fmt_int(n), "fichier" if t in FILE_LEVEL_TYPES else "ligne"] for (t, term), n in counts.items()]
    return ["## 7. Anomalies retrouvées dans les fichiers", "",
            "Détecteurs qui lisent seulement `landing/` (jamais la vérité terrain). Une ligne qui figure en `v01` et en `v02` "
            "avec le même contenu compte une fois. Le rapprochement avec la vérité est dans "
            "[rapprochement_anomalies.md](rapprochement_anomalies.md).", "",
            md_table(["Type", "Terminal", "Trouvées", "Unité"], rows), ""]


# ---------------------------------------------------------------- rapprochement

def render_reconciliation(recon: Reconciliation, data: dict, limit: int = 30) -> str:
    out = ["# Rapprochement des anomalies trouvées et de la vérité terrain", "", HEADER, "",
           f"Les détecteurs lisent seulement `landing/`. Leur résultat est comparé à `{TRUTH_FILE}`, écrit par le générateur. "
           "Une ligne est identifiée par son type, son terminal, son fichier (sans le suffixe de version : un jumeau `v01` / `v02` "
           "du même contenu compte une fois) et son identifiant ; vide pour une anomalie qui porte sur un fichier ou un dépôt entier.", "",
           "## 1. Résumé", ""]
    s = recon.summary
    rows = [[f"`{r.anomaly_type}`", r.terminal, fmt_int(r.truth_rows), fmt_int(r.expected), fmt_int(r.found), fmt_int(r.missing),
             fmt_int(r.other_appearance), fmt_int(r.corrected_move), fmt_int(r.unexplained)] for r in s.itertuples()]
    out += [md_table(["Type", "Terminal", "Lignes de la vérité", "Lignes distinctes attendues", "Retrouvées", "Non retrouvées",
                      "En plus : autre apparition du même enregistrement", "En plus : mouvement corrigé ensuite par Alpha",
                      "En plus : inexpliquées"], rows), "",
            "\"Lignes de la vérité\" compte les lignes du fichier de vérité ; \"distinctes attendues\" les compte une fois par ligne "
            "de fichier (un mouvement peut porter deux anomalies dans la même ligne). "
            f"Total : {fmt_int(s['expected'].sum())} attendues, {fmt_int(s['found'].sum())} retrouvées, "
            f"{fmt_int(s['missing'].sum())} non retrouvées, {fmt_int(s['unexplained'].sum())} en plus et inexpliquées.", ""]

    out += ["## 2. Lignes attendues et non retrouvées", ""]
    if recon.missing.empty:
        out += ["Aucune.", ""]
    else:
        rows = [[f"`{r.anomaly_type}`", r.terminal, f"`{r.file_name}`", f"`{r.record_id}`", r.detail]
                for r in recon.missing.head(limit).itertuples()]
        out += [md_table(["Type", "Terminal", "Fichier (version de la vérité)", "Enregistrement", "Détail de la vérité"], rows), ""]
        if len(recon.missing) > limit:
            out += [f"{len(recon.missing) - limit} lignes de plus non listées.", ""]

    out += ["## 3. Lignes trouvées en plus et inexpliquées", ""]
    if recon.unexplained.empty:
        out += ["Aucune.", ""]
    else:
        rows = [[f"`{r.anomaly_type}`", r.terminal, f"`{r.file_key}`", f"`{r.record_id}`"]
                for r in recon.unexplained.head(limit).itertuples()]
        out += [md_table(["Type", "Terminal", "Fichier (sans version)", "Enregistrement"], rows), ""]
        if len(recon.unexplained) > limit:
            out += [f"{len(recon.unexplained) - limit} lignes de plus non listées.", ""]

    out += _section_changeover(data)
    return "\n".join(out).rstrip() + "\n"


def _section_changeover(data: dict) -> list[str]:
    out = ["## 4. Heure ambiguë du 25 octobre : ce que le texte permet de voir", "",
           "Alpha écrit l'heure locale sans offset : la tranche 2 h - 3 h existe deux fois ce jour-là et rien dans la ligne ne dit "
           "laquelle des deux occurrences est écrite. Seule une fin écrite avant le début trahit un mouvement à cheval.", ""]
    rows = []
    for terminal in TERMINALS_OF_TOS["alpha"]:
        moves = data[(terminal, "moves")]
        window = changeover_moves(moves)
        backwards = int(written_backwards(window).sum())
        downtimes = data[(terminal, "downtimes")]
        day = downtimes[downtimes["_day"] == "2026-10-25"]
        covering = day[(day["start_time"] < "2026-10-25 02:00:00")
                       & (day["end_time"].isna() | (day["end_time"] >= "2026-10-25 03:00:00"))]
        rows.append([terminal, fmt_int(len(window)), fmt_int(backwards), fmt_int(len(window) - backwards), fmt_int(len(covering))])
    out += [md_table(["Terminal", "Mouvements du 25 octobre qui touchent la tranche", "Fin écrite avant le début",
                      "Autres (ordre du texte normal)", "Arrêts qui couvrent toute la tranche"], rows), ""]
    return out
