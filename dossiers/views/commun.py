"""Fonctions partagées entre les vues."""

from decimal import Decimal


# Liste des statuts TVA autorisés
TVA_ALLOWED_STATUTS = [
    "BLANC",
    "ORANGE",
    "JAUNE",
    "VERT_CLAIR",
    "VERT_FONCE",
    "ROUGE",
    "NA",
]


def clean_statut(value):
    if value in TVA_ALLOWED_STATUTS:
        return value
    return "BLANC"   # valeur par défaut propre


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
