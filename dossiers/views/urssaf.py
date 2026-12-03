"""URSSAF mensuelle et trimestrielle."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from dossiers.brouillon import declaration_vide, ligne_ou_brouillon

from ..models import (
    AnneeFiscale,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
)

from .commun import clean_amount


# ----------------------------------------------------
#   MODULES URSSAF
# ----------------------------------------------------

@login_required
def urssaf_mensuel_gestion(request, annee_id):
    # Toutes les années pour le sélecteur
    annees = AnneeFiscale.objects.order_by("annee")

    # Année sélectionnée via GET (sélecteur)
    annee_param = request.GET.get("annee")
    if annee_param:
        annee = get_object_or_404(AnneeFiscale, annee=annee_param)
    else:
        annee = get_object_or_404(AnneeFiscale, id=annee_id)

    module = get_object_or_404(ModuleFiscal, nom="URSSAF Mensuel")

    cms = ClientModuleFiscal.objects.filter(
        annee=annee,
        module=module
    ).select_related("client", "urssaf_mensuelle")

    clients_ids = cms.values_list("client_id", flat=True)
    clients_disponibles = Client.objects.exclude(id__in=clients_ids).order_by("nom")

    if request.method == "POST":
        client_ids = request.POST.getlist("clients")

        for cid in client_ids:
            client = get_object_or_404(Client, id=cid)

            cmf, created = ClientModuleFiscal.objects.get_or_create(
                client=client,
                module=module,
                annee=annee
            )

            # Tu veux garder le create → je le laisse
            if created:
                URSSAFMensuelle.objects.create(client_module=cmf)

        messages.success(request, "Clients ajoutés au module URSSAF Mensuel.")
        return redirect(request.path)

    # Un client sans déclaration apparaît quand même, avec une ligne vide
    for cm in cms:
        if not hasattr(cm, "urssaf_mensuelle"):
            cm.urssaf_mensuelle = declaration_vide(URSSAFMensuelle, client_module=cm)

    return render(request, "urssaf/urssaf_mensuel_gestion.html", {
        "annees": annees,
        "annee": annee,
        "module": module,
        "cms": cms,
        "clients_disponibles": clients_disponibles,
    })


@login_required
def urssaf_mensuel_saisie(request, cm_id):
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id)

    decl = ligne_ou_brouillon(request, URSSAFMensuelle, client_module=cm)

    if request.method == "POST":
        for mois in [
            "janvier", "fevrier", "mars", "avril", "mai", "juin",
            "juillet", "aout", "septembre", "octobre", "novembre", "decembre"
        ]:
            montant_raw = request.POST.get(f"urssaf_{mois}")
            montant = clean_amount(montant_raw)

            statut = request.POST.get(f"statut_urssaf_{mois}")

            setattr(decl, f"urssaf_{mois}", montant)
            setattr(decl, f"statut_urssaf_{mois}", statut)

        decl.save()
        messages.success(request, "Déclaration URSSAF Mensuelle mise à jour.")
        return redirect("urssaf_mensuel_gestion", cm.annee.id)

    return render(request, "urssaf/urssaf_mensuel_saisie.html", {
        "cm": cm,
        "decl": decl,
    })


@login_required
def urssaf_trimestriel_gestion(request, annee_id):
    annees = AnneeFiscale.objects.order_by("annee")

    annee_param = request.GET.get("annee")
    if annee_param:
        annee = get_object_or_404(AnneeFiscale, annee=annee_param)
    else:
        annee = get_object_or_404(AnneeFiscale, id=annee_id)

    module = get_object_or_404(ModuleFiscal, nom="URSSAF Trimestriel")

    cms = ClientModuleFiscal.objects.filter(
        annee=annee,
        module=module
    ).select_related("client", "urssaf_trimestrielle")

    clients_ids = cms.values_list("client_id", flat=True)
    clients_disponibles = Client.objects.exclude(id__in=clients_ids).order_by("nom")

    if request.method == "POST":
        client_ids = request.POST.getlist("clients")

        for cid in client_ids:
            client = get_object_or_404(Client, id=cid)

            cmf, created = ClientModuleFiscal.objects.get_or_create(
                client=client,
                module=module,
                annee=annee
            )

            # ⭐ Toujours garantir que la déclaration existe
            if not hasattr(cmf, "urssaf_trimestrielle"):
                URSSAFTrimestrielle.objects.create(client_module=cmf)

        messages.success(request, "Clients ajoutés au module URSSAF Trimestriel.")
        return redirect(request.path)

    # Un client sans déclaration apparaît quand même, avec une ligne vide
    for cm in cms:
        if not hasattr(cm, "urssaf_trimestrielle"):
            cm.urssaf_trimestrielle = declaration_vide(URSSAFTrimestrielle, client_module=cm)

    return render(request, "urssaf/urssaf_trimestriel_gestion.html", {
        "annees": annees,
        "annee": annee,
        "module": module,
        "cms": cms,
        "clients_disponibles": clients_disponibles,
    })


@login_required
def urssaf_trimestriel_saisie(request, cm_id):
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id)

    decl = ligne_ou_brouillon(request, URSSAFTrimestrielle, client_module=cm)

    if request.method == "POST":
        for tri in ["1tri", "2tri", "3tri", "4tri"]:
            montant_raw = request.POST.get(f"urssaf_{tri}")
            statut = request.POST.get(f"statut_urssaf_{tri}")

            montant = clean_amount(montant_raw)

            setattr(decl, f"urssaf_{tri}", montant)
            setattr(decl, f"statut_urssaf_{tri}", statut)

        decl.save()
        messages.success(request, "Déclaration URSSAF Trimestrielle mise à jour.")
        return redirect("urssaf_trimestriel_gestion", cm.annee.id)

    return render(request, "urssaf/urssaf_trimestriel_saisie.html", {
        "cm": cm,
        "decl": decl,
    })
