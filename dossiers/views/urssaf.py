"""URSSAF mensuelle et trimestrielle : pages de gestion et anciennes adresses.

Construction et saisie : dossiers/views/fiscal_gestion.py (GESTIONS_FISCALES,
fiscal_cellule). Plus de page de saisie : tout se saisit dans le tableau.
"""

from django.contrib.auth.decorators import login_required
from django.http import HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse

from ..models import ClientModuleFiscal
from .fiscal_gestion import GESTIONS_FISCALES, page_gestion_fiscale


@login_required
def urssaf_mensuel_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["URSSAF Mensuel"])


@login_required
def urssaf_trimestriel_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["URSSAF Trimestriel"])


# ----------------------------------------------------
#   ANCIENNES ADRESSES (301)
# ----------------------------------------------------

def _vers_gestion(module, annee_id):
    url = reverse(GESTIONS_FISCALES[module].url_gestion)
    return HttpResponsePermanentRedirect(f"{url}?annee={annee_id}")


@login_required
def urssaf_mensuel_ancienne_adresse(request, annee_id):
    """urssaf/mensuel/<annee_id>/ → urssaf/mensuel/?annee=<annee_id>."""
    return _vers_gestion("URSSAF Mensuel", annee_id)


@login_required
def urssaf_trimestriel_ancienne_adresse(request, annee_id):
    return _vers_gestion("URSSAF Trimestriel", annee_id)


@login_required
def urssaf_mensuel_saisie(request, cm_id):
    """Ancienne page de saisie → page de gestion de l'année de l'inscription
    (404 si l'inscription n'existe pas ou n'est pas à l'URSSAF mensuelle)."""
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id, module__nom="URSSAF Mensuel")
    return _vers_gestion("URSSAF Mensuel", cm.annee_id)


@login_required
def urssaf_trimestriel_saisie(request, cm_id):
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id, module__nom="URSSAF Trimestriel")
    return _vers_gestion("URSSAF Trimestriel", cm.annee_id)
