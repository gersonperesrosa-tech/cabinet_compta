"""TVA : franchise, exonérés, années, modules et historique."""

from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dossiers.audit import audit
from dossiers.brouillon import ligne_ou_brouillon

from ..models import Client, TVAAnnee, TVAClientAnnee, TVADeclaration, TVAModule


# ----------------------------------------------------
#   FRANCHISE TVA
# ----------------------------------------------------

@login_required
def tva_franchise(request):
    # Année sélectionnée ou année courante
    annee = int(request.GET.get("annee", datetime.now().year))

    # Liste des années disponibles
    annees = list(range(2020, datetime.now().year + 2))

    # Clients en franchise de TVA
    clients = Client.objects.filter(
        module_tva=True,
        regime_tva="FRANCHISE"
    ).order_by("nom")

    return render(request, "dossiers/tva/franchise.html", {
        "annee": annee,
        "annees": annees,
        "clients": clients,
    })


# ----------------------------------------------------
#   EXONERE TVA
# ----------------------------------------------------

@login_required
def tva_exoneres(request):
    # Année sélectionnée ou année courante
    annee = int(request.GET.get("annee", datetime.now().year))

    # Liste des années disponibles
    annees = list(range(2020, datetime.now().year + 2))

    # Clients exonérés de TVA
    clients = Client.objects.filter(
        module_tva=True,
        regime_tva="EXO"
    ).order_by("nom")

    return render(request, "dossiers/tva/exoneres.html", {
        "annee": annee,
        "annees": annees,
        "clients": clients,
    })


# ----------------------------------------------------
#   NOUVELLE STRUCTURE MODULES TVA
# ----------------------------------------------------

@login_required
def tva_creer_annee(request):
    if request.method == "POST":
        annee = request.POST.get("annee")

        if TVAAnnee.objects.filter(annee=annee).exists():
            messages.error(request, f"L'année {annee} existe déjà.")
            return redirect("tva_annees")

        # Création de l'année
        tva_annee = TVAAnnee.objects.create(annee=annee)

        # ⭐ AUDIT : création année TVA
        audit(
            client=None,
            user=request.user,
            action=f"Cabinet : création de l'année TVA {annee}",
            metadata={"annee": annee}
        )

        # Création automatique des modules
        for type_module in ["CA3M", "CA3T", "CA12", "FR", "EXO"]:
            TVAModule.objects.create(annee=tva_annee, type=type_module)

            # ⭐ AUDIT : création module TVA
            audit(
                client=None,
                user=request.user,
                action=f"Cabinet : création du module TVA {type_module} pour {annee}",
                metadata={"annee": annee, "module": type_module}
            )

        messages.success(request, f"L'année TVA {annee} a été créée avec ses modules.")
        return redirect("tva_annees")

    return redirect("tva_annees")


@login_required
def tva_modules_annee(request, annee_id):
    annee = get_object_or_404(TVAAnnee, id=annee_id)
    modules = annee.modules.all().order_by("type")

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action=f"Cabinet : consultation des modules TVA pour l'année {annee.annee}",
        metadata={"annee": annee.annee}
    )

    return render(request, "tva/tva_modules_annee.html", {
        "annee": annee,
        "modules": modules,
    })


@login_required
def tva_clients_module(request, module_id):
    module = get_object_or_404(TVAModule, id=module_id)

    clients_module = TVAClientAnnee.objects.filter(module=module).select_related("client")
    clients_ids = clients_module.values_list("client_id", flat=True)
    clients_disponibles = Client.objects.exclude(id__in=clients_ids).order_by("nom")

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action=f"Cabinet : consultation des clients du module TVA {module.get_type_display()} ({module.annee.annee})",
        metadata={"module_id": module.id, "annee": module.annee.annee}
    )

    return render(request, "tva/tva_clients_module.html", {
        "module": module,
        "clients_module": clients_module,
        "clients_disponibles": clients_disponibles,
    })


@login_required
def tva_clients_module_ajouter(request, module_id):
    module = get_object_or_404(TVAModule, id=module_id)

    if request.method == "POST":
        client_ids = request.POST.getlist("clients")

        for cid in client_ids:
            client = get_object_or_404(Client, id=cid)

            TVAClientAnnee.objects.get_or_create(
                module=module,
                client=client,
                annee=module.annee
            )

            # ⭐ AUDIT : ajout client au module TVA
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : ajout du client {client.nom} au module TVA {module.get_type_display()} ({module.annee.annee})",
                metadata={"client_id": client.id, "module_id": module.id}
            )

        messages.success(
            request,
            f"{len(client_ids)} client(s) ajouté(s) au module {module.get_type_display()}."
        )

    return redirect("tva_clients_module", module_id=module.id)


@login_required
@require_POST
def tva_clients_module_supprimer(request, client_annee_id):
    obj = get_object_or_404(TVAClientAnnee, id=client_annee_id)
    module_id = obj.module.id
    client = obj.client

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : retrait du client {client.nom} du module TVA {obj.module.get_type_display()} ({obj.annee.annee})",
        metadata={"client_id": client.id, "module_id": obj.module.id}
    )

    obj.delete()

    messages.success(request, "Client retiré du module.")
    return redirect("tva_clients_module", module_id=module_id)


@login_required
def tva_annees(request):
    annees = TVAAnnee.objects.order_by("-annee")

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action="Cabinet : consultation de la liste des années TVA",
        metadata={}
    )

    return render(request, "tva/tva_annees.html", {"annees": annees})


# -------------------------
# HISTORIQUE TVA
# -------------------------

@login_required
def tva_historique_client(request, client_id, annee_id):
    # Récupération du client et de l'année TVA
    client = get_object_or_404(Client, id=client_id)
    annee = get_object_or_404(TVAAnnee, id=annee_id)

    # Récupération du module TVA pour ce client et cette année
    tca = TVAClientAnnee.objects.filter(
        client=client,
        annee=annee
    ).select_related("module").first()

    if not tca:
        messages.warning(request, "Aucun module TVA n'est configuré pour cette année.")
        return redirect("fiche_client", client.id)

    # La déclaration TVA, vide si rien n'a encore été enregistré
    declaration = ligne_ou_brouillon(request, TVADeclaration, tva_client_annee=tca)

    # Type de régime TVA (CA3M, CA3T, CA12, FR, EXO)
    regime = tca.module.type

    contexte_regime = {}

    # -------------------------
    # CA3M (Mensuel)
    # -------------------------
    if regime == "CA3M":
        contexte_regime = {
            "mois": [
                ("Janvier", declaration.tva_janvier, declaration.statut_janvier),
                ("Février", declaration.tva_fevrier, declaration.statut_fevrier),
                ("Mars", declaration.tva_mars, declaration.statut_mars),
                ("Avril", declaration.tva_avril, declaration.statut_avril),
                ("Mai", declaration.tva_mai, declaration.statut_mai),
                ("Juin", declaration.tva_juin, declaration.statut_juin),
                ("Juillet", declaration.tva_juillet, declaration.statut_juillet),
                ("Août", declaration.tva_aout, declaration.statut_aout),
                ("Septembre", declaration.tva_septembre, declaration.statut_septembre),
                ("Octobre", declaration.tva_octobre, declaration.statut_octobre),
                ("Novembre", declaration.tva_novembre, declaration.statut_novembre),
                ("Décembre", declaration.tva_decembre, declaration.statut_decembre),
            ]
        }

    # -------------------------
    # CA3T (Trimestriel)
    # -------------------------
    elif regime == "CA3T":
        contexte_regime = {
            "trimestres": [
                ("T1 (Janv–Mars)", declaration.ca3t_t1, declaration.statut_t1),
                ("T2 (Avr–Juin)", declaration.ca3t_t2, declaration.statut_t2),
                ("T3 (Juil–Sept)", declaration.ca3t_t3, declaration.statut_t3),
                ("T4 (Oct–Déc)", declaration.ca3t_t4, declaration.statut_t4),
            ]
        }

    # -------------------------
    # CA12 (Annuel)
    # -------------------------
    elif regime == "CA12":
        contexte_regime = {
            "annuel": {
                "tva_n_1": declaration.tva_n_1,
                "acompte_1": (declaration.tva_acompte_1, declaration.statut_acompte_1),
                "acompte_2": (declaration.tva_acompte_2, declaration.statut_acompte_2),
                "solde": (declaration.tva_solde, declaration.statut_solde),
                "commentaire": declaration.commentaire_tva_plus_1000,
            }
        }

    # -------------------------
    # EXO / FR (pas de déclaration)
    # -------------------------
    else:
        contexte_regime = {
            "message": "Ce régime TVA ne nécessite pas de déclaration."
        }

    return render(request, "tva/tva_historique_client.html", {
        "client": client,
        "annee": annee,
        "tca": tca,
        "declaration": declaration,
        "regime": regime,
        "contexte_regime": contexte_regime,
    })
