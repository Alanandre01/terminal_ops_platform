# ADR 003 - Clés canoniques et traçabilité

Statut : accepté le 17 décembre 2026

## Contexte

Chaque TOS a ses propres identifiants. La Silver a besoin d'une clé par enregistrement qui soit :

- unique sur les quatre terminaux ;
- stable quand un TOS corrige une donnée ;
- recalculable à l'identique si une table est reconstruite.

Alpha sert deux terminaux, T1 et T2. Rien ne garantit que les deux sites partagent le même compteur : le mouvement 1001 peut exister au Havre et à Fos.

Un mouvement ou une escale revient dans plusieurs fichiers tant qu'il n'est pas terminé. Le `MERGE` de la Silver s'appuie sur la clé pour retrouver la bonne ligne.

## Options

### Composants de la clé d'un mouvement

| Option | Pour | Contre |
|--------|------|--------|
| A. Système, terminal, identifiant source | Aucune collision entre T1 et T2, terminal toujours connu par le chemin du fichier | Un composant de plus |
| B. Système, identifiant source | Plus courte | Collision si T1 et T2 ont chacun leur compteur |
| C. Conteneur, heure de début, catégorie | Indépendante du TOS | Change à chaque correction, impossible pour un mouvement planifié |

### Composants de la clé d'une escale

| Option | Pour | Contre |
|--------|------|--------|
| A. Système, terminal, numéro d'escale du TOS | Connue avant l'arrivée, stable, présente sur les mouvements de quai | Dépend du numéro donné par le TOS |
| B. Terminal, numéro IMO, heure d'accostage | Indépendante du TOS | Vide avant l'accostage, change si l'heure est corrigée |
| C. Terminal, numéro IMO, voyage | Lisible | Confond deux escales d'un même voyage au même terminal |

### Forme de la clé

| Option | Pour | Contre |
|--------|------|--------|
| A. Hash (`dbt_utils.generate_surrogate_key`) | Longueur fixe, recalculable | Illisible seule |
| B. Texte concaténé | Lisible | Longueur variable, un consommateur peut être tenté de la découper |
| C. Numéro de séquence | Compacte | Change à chaque reconstruction |

### Traçabilité

| Option | Pour | Contre |
|--------|------|--------|
| A. Identifiants sources en colonnes sur chaque ligne | Aucune jointure pour remonter à la source | Trois colonnes par table |
| B. Table de correspondance | Utile si un même objet vient de plusieurs systèmes | Redondante ici : un terminal n'a qu'un TOS |

## Décision

Option A dans les quatre cas.

| Entité | Clé | Composants, dans cet ordre |
|--------|-----|----------------------------|
| Terminal | `terminal_id` | Clé naturelle : `T1` à `T4` |
| Vessel Call | `vessel_call_id` | `source_system`, `terminal_id`, numéro d'escale du TOS |
| Move | `move_id` | `source_system`, `terminal_id`, identifiant du mouvement |
| CHE | `che_id` | `source_system`, `terminal_id`, code de l'engin dans le TOS |
| Arrêt | `downtime_id` | `source_system`, `terminal_id`, identifiant de l'arrêt |
| Container | Numéro normalisé | Clé naturelle : numéro ISO 6346 |
| Shift | `shift_id` | `terminal_id`, début du shift en UTC |

```sql
{{ dbt_utils.generate_surrogate_key(['source_system', 'terminal_id', 'source_record_id']) }} AS move_id
```

Exemple avec le mouvement 1001 d'Alpha :

| Terminal | Texte haché | `move_id` |
|----------|-------------|-----------|
| T1 | `TOS_ALPHA-T1-1001` | `79f8bcdeb4a04d60441e9752bb30a386` |
| T2 | `TOS_ALPHA-T2-1001` | `a7ac1fa83df759ae74bd1206e266e48c` |

Chaque ligne Silver garde `source_system`, `terminal_id` et `source_record_id` à côté de la clé.

## Règles de calcul

1. L'identifiant source est haché tel que reçu, en texte. Le convertir en nombre ferait perdre les zéros de tête et changerait la clé.
2. L'ordre des composants ne change jamais : `T1-1001` et `1001-T1` donnent deux clés différentes.
3. Un identifiant source absent ne donne pas de clé. `generate_surrogate_key` remplace un `NULL` par un texte fixe : tous les enregistrements sans identifiant auraient la même clé. La ligne part en quarantaine avant le calcul.
4. Un mouvement de quai sans numéro d'escale (anomalie prévue dans Gamma) a un `vessel_call_id` à `NULL`, jamais le hash d'une valeur vide.
5. Le nom et le type harmonisés d'un engin sont des attributs. Les corriger ne change pas `che_id`.

## Conséquences

- Les TOS doivent fournir des identifiants stables d'un fichier à l'autre, et ne jamais les réutiliser. Le générateur respecte cette règle.
- Les deux lignes d'un restow ont chacune leur identifiant source, donc leur propre `move_id`.
- Dans Alpha, une correction annule une ligne et en crée une autre, avec un nouvel identifiant. Les deux existent en Silver ; seule la ligne terminée est comptée.
- Si un terminal change de TOS, ses clés changent aussi. Il faudrait alors une table de correspondance. Ce cas est hors périmètre.
- L'historique des engins (SCD2) garde le même `che_id` sur toutes ses périodes. Une clé de version s'y ajoute dans le snapshot.
- Les colonnes de traçabilité publiées dans le contrat seront choisies par l'ADR 006.
