# Charte du projet terminal_ops_platform

Ostrea Terminals est un opérateur de terminaux à conteneurs fictif. Les ports sont réels ; les systèmes, les données et les parties prenantes sont inventés pour ce projet de portfolio.

## Problème

Quatre terminaux utilisent trois TOS (Terminal Operating System) différents : Alpha au Havre (T1) et à Fos-sur-Mer (T2), Beta à Dunkerque (T3), Gamma à Montoir-de-Bretagne (T4). Un même mouvement de conteneur y change d'identifiant, de format et d'horodatage. Chaque terminal a aussi son reporting historique et ses définitions de KPI : la direction ne peut pas les comparer.

## Objectifs

1. Un modèle canonique Silver commun, en UTC, où chaque ligne remonte à son fichier source.
2. Cinq KPI quotidiens avec une seule définition : mouvements par jour, productivité brute des portiques, durée à quai, occupation du parc, disponibilité des engins.
3. Un contrat de données versionné, livré chaque jour en Parquet dans S3 à l'équipe CDP (Central Data Product).
4. L'arrêt de l'ancien reporting après 14 jours consécutifs conformes, sur un shadow run de 30 jours.

## Périmètre

- Inclus : données simulées du 1er octobre au 30 novembre 2026 ; entités Terminal, Vessel Call, Move, Container, CHE (engins) et Shift ; contrat v1 puis v2.
- Exclu : temps réel, EDI réels, facturation, outil de BI, données personnelles, entités Gang, Package et Yard détaillé, environnements cloud multiples payants.

## Parties prenantes (fictives)

| Rôle | Attente | Représenté par |
|------|---------|----------------|
| Product Owner | KPI justes et comparables | `docs/kpi_specs.md`, ADR 002 |
| Tech Lead | Choix d'architecture justifiés | ADR, revues de PR |
| Équipe d'ingestion | Fichiers, heures et formats connus | `docs/interface_agreement.md` |
| Équipe CDP | Schéma stable, changements annoncés | `contracts/` |
| Responsables d'exploitation | Écarts avec leurs chiffres expliqués | `docs/parity/` |
| Support offshore | Exploitation possible sans l'auteur | `docs/handover/` (en anglais) |

## Jalons

| Jalon | Contenu | Échéance (semaine 1 : 14 décembre 2026) |
|-------|---------|------------------------------------------|
| 1 - Pilote | Contrat v1 exporté pour T1, T2 et T3 (MVP) | Sprint 3, semaine 6 ou 7 |
| 2 - Extension | Trois TOS en Silver, Gold des quatre terminaux | Sprint 4, vers la semaine 9 |
| 3 - Parité | Shadow run terminé, décision de cut-over | Sprint 5, vers la semaine 11 |
| 4 - Passation | Runbook, onboarding, exercice d'incident | Sprint 7, vers la semaine 14 |

## Contraintes

- Budget Snowflake : 10 à 30 crédits au total, 15 par mois au maximum (resource monitor).
- Charge : environ 155 heures, une personne, deux postes Windows synchronisés par GitHub.
- Sources simulées : générateur déterministe, anomalies voulues (doublons, corrections tardives, changement d'heure, journée manquante).
