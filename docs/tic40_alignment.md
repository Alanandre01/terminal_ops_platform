# Alignement avec TIC 4.0

Pour chaque terme du [dictionnaire sémantique](semantic_dictionary.md), ce fichier donne le terme TIC 4.0 correspondant, ou l'écart voulu et sa raison.

TIC 4.0 (Terminal Industry Committee 4.0) est une association d'opérateurs de terminaux et de fournisseurs qui publie un vocabulaire commun pour la manutention portuaire. Le projet s'aligne sur un sous-ensemble de ce vocabulaire. Il ne prétend pas être conforme à TIC 4.0.

## 1. Sources et limites

- Les définitions viennent de l'espace public [TIC40Definitions](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/). Elles sont résumées en français, pas recopiées. Chaque section cite la page, sa version et la date de consultation.
- La spécification PAS 4000, publiée par BSI en 2026 et parrainée par TIC 4.0, n'a pas été consultée. Aucune correspondance de ce fichier ne s'appuie sur elle.

| Statut | Sens |
|--------|------|
| Aligné | Même notion que TIC 4.0, le nom peut différer |
| Écart voulu | La notion ou la valeur diffère, la raison est donnée |
| Hors TIC 4.0 | Champ propre au projet, ou sans équivalent trouvé dans les pages consultées |

## 2. Terminal

Source : [Terminal](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/2092171265/Terminal), version 2026.020 du 24 août 2026, consultée le 28 décembre 2026.

Pour TIC 4.0, un terminal est une installation où la marchandise est reçue, stockée pour un temps, triée, puis transférée ou expédiée d'un mode de transport à un autre. Trois informations sont obligatoires : l'identifiant (UN/LOCODE), le type et le lieu.

| Dictionnaire | TIC 4.0 | Statut | Explication |
|--------------|---------|--------|-------------|
| Terminal | `terminal` | Aligné | Limité ici aux terminaux à conteneurs, entre le navire et la route |
| `terminal_id` | `id` (UN/LOCODE) | Écart voulu | Un UN/LOCODE désigne un port, qui peut avoir plusieurs terminaux. La clé reste `T1` à `T4` (ADR 003) |
| `port_unlocode` | `location` | Aligné | Le lieu est donné par le code du port, vérifié dans `ref_unlocode` |
| Absent | `type` | Écart voulu | Les quatre terminaux sont du même type : la colonne serait constante |
| `terminal_name` | - | Hors TIC 4.0 | La page Terminal n'exige pas de nom |
| `source_system`, `timezone`, `yard_capacity_teu` | - | Hors TIC 4.0 | Besoins de la plateforme et du KPI d'occupation |
