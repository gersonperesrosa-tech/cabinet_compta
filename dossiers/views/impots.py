"""IS, CFE et CVAE : pages de gestion et anciennes adresses.

Construction et saisie : dossiers/views/fiscal_gestion.py (GESTIONS_FISCALES,
fiscal_cellule). Plus de page de saisie : tout se saisit dans le tableau.
"""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404

from ..models import ClientModuleFiscal
from .fiscal_gestion import GESTIONS_FISCALES, page_gestion_fiscale, vers_gestion_fiscale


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


def _saisie(module, cm_id):
    """Ancienne page de saisie → page de gestion de l'année de l'inscription
    (404 si l'inscription n'existe pas ou n'est pas à ce module)."""
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id, module__nom=module)
    return vers_gestion_fiscale(module, cm.annee_id)


@login_required
def is_saisie(request, cm_id):
    return _saisie("IS", cm_id)


@login_required
def cfe_saisie(request, cm_id):
    return _saisie("CFE", cm_id)


@login_required
def cvae_saisie(request, cm_id):
    return _saisie("CVAE", cm_id)
