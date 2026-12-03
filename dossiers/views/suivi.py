"""Suivi comptable."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from ..forms import SuiviComptableForm
from ..models import Client, SuiviComptable, TVAClientAnnee


# ----------------------------------------------------
#   SUIVI COMPTABLE : PAGE LISTE
# ----------------------------------------------------


@login_required
def liste_suivi_comptable(request):
    # On filtre :
    # - clients non archivés
    # - clients ayant le module "saisie comptable" activé
    clients = Client.objects.filter(
        archive=False,
        module_saisie=True
    ).order_by(Lower("nom"))

    suivis = {}
    annees = {}
    current_year = date.today().year

    # 🟩 MAPPING pour affichage lisible
    mapping_regime = {
        "CA3M": "Mensuel",
        "CA3T": "Trimestriel",
        "CA12": "Annuel",
        "FR": "Franchise",
        "EXO": "Exo",
    }

    for client in clients:

        # 🔥 RÉGIME TVA DYNAMIQUE (comme dans la fiche client)
        module_tva = (
            TVAClientAnnee.objects
            .filter(client=client)
            .select_related("module")
            .order_by("-annee")
            .first()
        )

        if module_tva:
            client.regime_tva_auto = mapping_regime.get(module_tva.module.type, "—")
        else:
            client.regime_tva_auto = "—"

        # 🔥 Suivi comptable
        suivi = SuiviComptable.objects.filter(client=client).order_by("-annee").first()
        suivis[client.id] = suivi

        # 🔥 Année affichée
        if suivi and suivi.annee:
            annees[client.id] = suivi.annee
        else:
            annees[client.id] = current_year

    return render(request, "dossiers/liste_suivi_comptable.html", {
        "clients": clients,
        "suivis": suivis,
        "annees": annees,
        "current_year": current_year,
    })


# ----------------------------------------------------
#   SUIVI COMPTABLE : PAGE
# ----------------------------------------------------

@login_required
def suivi_comptable(request, client_id, annee):
    client = get_object_or_404(Client, id=client_id)

    annees_disponibles = list(range(2020, 2031))

    # 🔥 RÉGIME TVA DYNAMIQUE (comme fiche client + liste suivi)
    mapping_regime = {
        "CA3M": "Mensuel",
        "CA3T": "Trimestriel",
        "CA12": "Annuel",
        "FR": "Franchise",
        "EXO": "Exo",

    }

    module_tva = (
        TVAClientAnnee.objects
        .filter(client=client)
        .select_related("module")
        .order_by("-annee")
        .first()
    )

    if module_tva:
        client.regime_tva_auto = mapping_regime.get(module_tva.module.type, "—")
    else:
        client.regime_tva_auto = "—"

    # Le suivi de l'année, sinon un brouillon enregistré avec le formulaire
    suivi = (
        SuiviComptable.objects.filter(client=client, annee=annee).first()
        or SuiviComptable(client=client, annee=annee)
    )

    # Nettoyage décimaux FR → EN
    def clean_decimal(value):
        if not value:
            return None
        return value.replace(" ", "").replace("\xa0", "").replace(",", ".")

    if request.method == "POST":
        form = SuiviComptableForm(request.POST, instance=suivi)

        if form.is_valid():
            obj = form.save(commit=False)

            # Mise à jour de l'année
            annee_form = request.POST.get("annee")
            if annee_form:
                obj.annee = int(annee_form)

            # Champs supplémentaires
            obj.ca_actuel = clean_decimal(request.POST.get("ca_actuel"))
            obj.saisie_en_cours = "saisie_en_cours" in request.POST
            obj.saisie_terminee = "saisie_terminee" in request.POST

            obj.saisi_par = request.POST.get("saisi_par") or request.user.username
            obj.save()

            return redirect("suivi_comptable", client_id=client.id, annee=obj.annee)

    else:
        form = SuiviComptableForm(instance=suivi)

    return render(request, "dossiers/suivi_comptable.html", {
        "form": form,
        "client": client,
        "suivi": suivi,
        "annee": annee,
        "annees_disponibles": annees_disponibles,
    })


# ----------------------------------------------------
#   SUIVI COMPTABLE : RESET GLOBAL
# ----------------------------------------------------

@login_required
def reset_suivi_comptable(request, annee):
    if request.method == "POST":
        SuiviComptable.objects.filter(annee=annee).update(
            saisie_en_cours=False,
            saisie_terminee=False
        )
        return JsonResponse({"success": True})

    return JsonResponse({"error": "Méthode non autorisée"}, status=405)
