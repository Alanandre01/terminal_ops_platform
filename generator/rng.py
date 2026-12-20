"""Générateurs aléatoires dérivés du --seed.

Chaque flux reçoit sa propre instance, dérivée du seed et d'étiquettes fixes. Le résultat ne
dépend donc pas de l'ordre dans lequel les flux sont produits, ni du hachage des chaînes de
Python (PYTHONHASHSEED), qui change d'un processus à l'autre.
"""

from __future__ import annotations

import hashlib
import random


def derive(seed: int, *labels: object) -> random.Random:
    key = "|".join([str(seed), *(str(label) for label in labels)]).encode("utf-8")
    digest = hashlib.sha256(key).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def weighted(rng: random.Random, items: tuple, weight_index: int = -1):
    """Tire un élément d'une liste de tuples dont la dernière valeur est le poids."""
    weights = [item[weight_index] for item in items]
    return rng.choices(items, weights=weights, k=1)[0]
