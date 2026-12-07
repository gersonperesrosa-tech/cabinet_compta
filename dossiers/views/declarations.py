"""TVS, DES/DEB, dividendes et DP.

TVS, DES/DEB, Dividendes (4.3c) : pages de gestion construites par
fiscal_gestion.py (GESTIONS_FISCALES, page_gestion_fiscale), saisie dans le
tableau (fiscal_cellule). Plus de page de saisie. TVS : boutons « Ajouter un
véhicule » et « Supprimer » (POST), le reste se saisit dans le détail déplié.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from dossiers.audit import audit
from dossiers.brouillon import ligne_ou_brouillon

from ..models import (
    Client,
    ClientModuleFiscal,
    DPDeclaration,
    TVSDeclaration,
    TVSVehicule,
)
from .fiscal_gestion import (
    GESTIONS_FISCALES,
    ancienne_saisie,
    nom_sous_ligne,
    page_gestion_fiscale,
    vers_gestion_fiscale,
)


# ----------------------------------------------------
#   PAGES DE GESTION
# ----------------------------------------------------

@login_required
def tvs_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["TVS"])


@login_required
def desdeb_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["DESDEB"])


@login_required
def dividendes_gestion(request):
    return page_gestion_fiscale(request, GESTIONS_FISCALES["Dividendes"])


# ----------------------------------------------------
#   ANCIENNES ADRESSES (301)
# ----------------------------------------------------

@login_required
def tvs_ancienne_adresse(request, annee_id):
    """tvs/gestion/<annee_id>/ → tvs/gestion/?annee=<annee_id>."""
    return vers_gestion_fiscale("TVS", annee_id)


@login_required
def desdeb_ancienne_adresse(request, annee_id):
    return vers_gestion_fiscale("DESDEB", annee_id)


@login_required
def dividendes_ancienne_adresse(request, annee_id):
    return vers_gestion_fiscale("Dividendes", annee_id)


@login_required
def tvs_saisie(request, cm_id):
    return ancienne_saisie("TVS", cm_id)


@login_required
def desdeb_saisie(request, cm_id):
    return ancienne_saisie("DESDEB", cm_id)


@login_required
def dividendes_saisie(request, cm_id):
    return ancienne_saisie("Dividendes", cm_id)


# ----------------------------------------------------
#   TVS : AJOUTER, SUPPRIMER UN VÉHICULE
# ----------------------------------------------------

def _retour_tvs(cm):
    """Page TVS de l'année, détail du client ouvert."""
    url = reverse("tvs_gestion")
    return redirect(f"{url}?annee={cm.annee_id}&detail={cm.pk}#detail-{cm.pk}")


def _client_archive(request, cm):
    if cm.client.archive:
        messages.error(request, "Client archivé : consultation seulement, aucune modification.")
        return True
    return False


@login_required
@require_POST
def tvs_vehicule_ajouter(request, cm_id):
    """Ajoute un véhicule vide (et la déclaration TVS si elle n'existe pas encore)."""
    cm = get_object_or_404(ClientModuleFiscal.objects.select_related("client", "annee"),
                           pk=cm_id, module__nom="TVS")
    if _client_archive(request, cm):
        return _retour_tvs(cm)
    with transaction.atomic():
        list(ClientModuleFiscal.objects.filter(pk=cm.pk).select_for_update())
        declaration, _ = TVSDeclaration.objects.get_or_create(client_module=cm)
        vehicule = TVSVehicule.objects.create(declaration=declaration)
        audit(cm.client, request.user, f"TVS {cm.annee.annee}, véhicule ajouté",
              metadata={"modele": "dossiers.TVSVehicule", "id": vehicule.pk}, app="dossiers")
    messages.success(request, "Véhicule ajouté : complétez sa ligne dans le détail.")
    return _retour_tvs(cm)


@login_required
@require_POST
def tvs_vehicule_supprimer(request, vehicule_id):
    """Supprime un véhicule (confirmation demandée par la page)."""
    vehicule = get_object_or_404(
        TVSVehicule.objects.select_related("declaration__client_module__client",
                                           "declaration__client_module__annee"),
        pk=vehicule_id)
    cm = vehicule.declaration.client_module
    if _client_archive(request, cm):
        return _retour_tvs(cm)
    nom = nom_sous_ligne(GESTIONS_FISCALES["TVS"].detail, vehicule)
    donnees = {champ: str(getattr(vehicule, champ) or "") for champ in (
        "marque", "modele", "immatriculation", "date_achat", "date_cession",
        "puissance_fiscale", "montant_tvs", "commentaire")}
    with transaction.atomic():
        audit(cm.client, request.user, f"TVS {cm.annee.annee}, {nom} supprimé"[:255],
              metadata={"modele": "dossiers.TVSVehicule", "id": vehicule.pk, "donnees": donnees},
              app="dossiers")
        vehicule.delete()
    messages.success(request, f"{nom[0].upper()}{nom[1:]} supprimé.")
    return _retour_tvs(cm)


# ----------------------------------------------------
#   MODULE DP
# ----------------------------------------------------

@login_required
def dp_saisie(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    if client.archive:
        return redirect("client_archive_interdit")

    declaration = ligne_ou_brouillon(request, DPDeclaration, client=client)

    if request.method == "POST":
        # Nouveaux champs
        declaration.etat = request.POST.get("etat")
        declaration.status = request.POST.get("status")

        # Champs existants
        declaration.dossier_deontologie = request.POST.get("dossier_deontologie")
        declaration.acceptation_lab = request.POST.get("acceptation_lab")
        declaration.piece_identite = request.POST.get("piece_identite")
        declaration.statut = request.POST.get("statut")
        declaration.bail = request.POST.get("bail")
        declaration.lettre_mission = request.POST.get("lettre_mission")
        declaration.avenant = request.POST.get("avenant")

        declaration.save()
        messages.success(request, "Dossier DP enregistré avec succès.")
        return redirect("dp_gestion")

    return render(request, "dp/dp_saisie.html", {
        "client": client,
        "declaration": declaration,
    })


@login_required
def dp_gestion(request):
    clients = Client.objects.filter(archive=False).order_by("nom")

    # Un client sans DP apparaît quand même, avec une ligne vide
    for client in clients:
        if not hasattr(client, "dp"):
            client.dp = DPDeclaration(client=client)

    return render(request, "dp/dp_gestion.html", {
        "clients": clients,
    })
