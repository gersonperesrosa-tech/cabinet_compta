"""Fonctions partagées entre les vues."""

from decimal import Decimal


def clean_amount(value):
    """
    Nettoie les montants avant insertion dans un DecimalField.
    Gère : espaces, insécables, €, tirets, virgules, valeurs vides.
    """
    if not value:
        return None

    # Supprime les espaces, insécables, €, etc.
    v = value.replace("€", "").replace(" ", "").replace("\xa0", "").strip()

    # Valeurs considérées comme vides
    if v in ["", "-", "None"]:
        return None

    # Conversion en décimal
    try:
        return Decimal(v.replace(",", "."))
    except:
        return None
