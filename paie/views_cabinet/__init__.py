"""Vues de paie côté cabinet, rangées par domaine."""

from .mois import (
    creer_mois_paie,
    creer_mois_suivant,
    devalider_mois,
    forcer_validation_mois,
    paie_bs_verifie_par_cabinet,
    relancer_mois_client,
    valider_mois_client,
    valider_pour_client,
)
from .salaries import (
    cabinet_fiche_salarie,
    cabinet_salarie_remunerations,
    creer_salarie,
    liste_salaries_client,
    modifier_salarie,
    sortie_salarie,
    supprimer_salarie,
)
from .suivi import (
    cabinet_suivi_annuel,
    clients_paie,
    dashboard_cabinet,
    liste_mois_client,
)
from .variables import (
    saisie_variables_salarie,
    variables_paie_salaries,
)

__all__ = [
    "cabinet_fiche_salarie",
    "cabinet_salarie_remunerations",
    "cabinet_suivi_annuel",
    "clients_paie",
    "creer_mois_paie",
    "creer_mois_suivant",
    "creer_salarie",
    "dashboard_cabinet",
    "devalider_mois",
    "forcer_validation_mois",
    "liste_mois_client",
    "liste_salaries_client",
    "modifier_salarie",
    "paie_bs_verifie_par_cabinet",
    "relancer_mois_client",
    "saisie_variables_salarie",
    "sortie_salarie",
    "supprimer_salarie",
    "valider_mois_client",
    "valider_pour_client",
    "variables_paie_salaries",
]
