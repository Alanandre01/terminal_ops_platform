"""Chiffres de contrôle réels : ISO 6346 (conteneurs) et IMO (navires)."""

from __future__ import annotations

# ISO 6346 : valeurs des lettres, en sautant 11, 22 et 33.
_LETTER_VALUES: dict[str, int] = {}
_value = 10
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    if _value % 11 == 0:
        _value += 1
    _LETTER_VALUES[_letter] = _value
    _value += 1


def iso6346_check_digit(owner_and_serial: str) -> int:
    """Chiffre de contrôle des 10 premiers caractères (4 lettres, 6 chiffres).

    Renvoie 10 quand la somme modulo 11 vaut 10 : la norme recommande de ne pas utiliser
    ces numéros de série, et le générateur les évite.
    """
    if len(owner_and_serial) != 10:
        raise ValueError(f"10 caractères attendus : {owner_and_serial!r}")
    total = 0
    for position, char in enumerate(owner_and_serial):
        value = _LETTER_VALUES[char] if char.isalpha() else int(char)
        total += value * (2 ** position)
    return total % 11


def is_valid_container(number: str) -> bool:
    """Numéro canonique de 11 caractères, chiffre de contrôle juste."""
    if len(number) != 11 or not number[:4].isalpha() or not number[4:].isdigit():
        return False
    check = iso6346_check_digit(number[:10])
    return check != 10 and check == int(number[10])


def imo_check_digit(first_six: str) -> int:
    return sum(int(digit) * (7 - i) for i, digit in enumerate(first_six)) % 10


def is_valid_imo(imo: str) -> bool:
    return len(imo) == 7 and imo.isdigit() and imo_check_digit(imo[:6]) == int(imo[6])
