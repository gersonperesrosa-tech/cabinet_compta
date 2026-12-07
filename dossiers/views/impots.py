"""IS, CFE et CVAE : pages de gestion et anciennes adresses.

Construction et saisie : dossiers/views/fiscal_gestion.py (GESTIONS_FISCALES,
fiscal_cellule). Plus de page de saisie : tout se saisit dans le tableau.
"""

from django.contrib.auth.decorators import login_required
from .fiscal_gestion import GESTIONS_FISCALES, ancienne_saisie as _saisie, page_gestion_fiscale, vers_gestion_fiscale


@login_required
def is_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["IS"])


@login_required
def cfe_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["CFE"])


@login_required
def cvae_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["CVAE"])


# ----------------------------------------------------
#   ANCIENNES ADRESSES (301)
# ----------------------------------------------------

@login_required
def is_ancienne_adresse(request, annee_id):
    """fiscal/is/gestion/<annee_id>/ → fiscal/is/gestion/?annee=<annee_id>."""
    return vers_gestion_fiscale("IS", annee_id)


@login_required
def cfe_ancienne_adresse(request, annee_id):
    return vers_gestion_fiscale("CFE", annee_id)


@login_required
def cvae_ancienne_adresse(request, annee_id):
    return vers_gestion_fiscale("CVAE", annee_id)


@login_required
def is_saisie(request, cm_id):
    return _saisie("IS", cm_id)


@login_required
def cfe_saisie(request, cm_id):
    return _saisie("CFE", cm_id)


@login_required
def cvae_saisie(request, cm_id):
    return _saisie("CVAE", cm_id)
