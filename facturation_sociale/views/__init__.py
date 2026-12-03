"""Vues de la facturation sociale, rangées par domaine."""

from .page_gestion import (
    gestion,
)
from .reglages import (
    configurations,
    modifier_prestataire,
    modifier_prestation,
    modifier_tarif_prestataire,
    prestataires,
    prestations,
    tarifs_prestataires,
)
from .saisie import (
    modifier_prestation_sociale,
    nouvelle_prestation,
    prestations_par_client,
)

__all__ = [
    "configurations",
    "gestion",
    "modifier_prestataire",
    "modifier_prestation",
    "modifier_prestation_sociale",
    "modifier_tarif_prestataire",
    "nouvelle_prestation",
    "prestataires",
    "prestations",
    "prestations_par_client",
    "tarifs_prestataires",
]
