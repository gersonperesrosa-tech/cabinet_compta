"""TVS, DES/DEB, dividendes et DP."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from dossiers.brouillon import declaration_vide, ligne_ou_brouillon

from ..models import (
    AnneeFiscale,
    Client,
    ClientModuleFiscal,
    DESDEBDeclaration,
    DPDeclaration,
    DividendesDeclaration,
    TVSDeclaration,
    TVSVehicule,
)


# ----------------------------------------------------
#   MODULE TVS
# ----------------------------------------------------

@login_required
def tvs_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, TVSDeclaration, client_module=cm)

    # -----------------------------
    # Pré-remplissage TVS N-1
    # -----------------------------
    annee_actuelle = cm.annee.annee

    prev = TVSDeclaration.objects.filter(
        client_module__client=cm.client,
        client_module__annee__annee=annee_actuelle - 1
    ).first()

    if request.method == "GET":
        if not declaration.tvs_n_1 and prev:
            declaration.tvs_n_1 = prev.total_tvs or ""

    # -----------------------------
    # POST : Enregistrement
    # -----------------------------
    if request.method == "POST":

        # Champs globaux
        declaration.tvs_n_1 = request.POST.get("tvs_n_1") or ""
        declaration.soumis_tvs_n = "soumis_tvs_n" in request.POST
        declaration.formulaire = request.POST.get("formulaire", "")
        declaration.total_tvs = request.POST.get("total_tvs") or ""
        declaration.statut_tvs = request.POST.get("statut_tvs") or ""
        declaration.commentaire_global = request.POST.get("commentaire_global", "")

        declaration.save()

        # -----------------------------
        # Gestion des véhicules
        # -----------------------------
        # On supprime tout et on recrée (simple et robuste)
        declaration.vehicules.all().delete()

        lignes = int(request.POST.get("vehicules_count", 0))

        for i in range(1, lignes + 1):
            TVSVehicule.objects.create(
                declaration=declaration,
                marque=request.POST.get(f"marque_{i}", ""),
                modele=request.POST.get(f"modele_{i}", ""),
                immatriculation=request.POST.get(f"immatriculation_{i}", ""),
                date_achat=request.POST.get(f"date_achat_{i}") or None,
                date_cession=request.POST.get(f"date_cession_{i}") or None,
                puissance_fiscale=request.POST.get(f"puissance_{i}", ""),
                montant_tvs=request.POST.get(f"montant_tvs_{i}", ""),
                statut_tvs=request.POST.get(f"statut_tvs_{i}", ""),
                commentaire=request.POST.get(f"commentaire_{i}", ""),
            )

        messages.success(request, "Déclaration TVS enregistrée avec succès.")
        return redirect("tvs_gestion", annee_id=cm.annee.id)

    # -----------------------------
    # Préparation des véhicules pour le template
    # -----------------------------
    vehicules = TVSVehicule.objects.filter(declaration=declaration.pk)

    return render(request, "tvs/tvs_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
        "vehicules": vehicules,
        "vehicules_count": vehicules.count(),
    })


@login_required
def tvs_gestion(request, annee_id):

    # Gestion du changement d'année via GET
    if "annee" in request.GET:
        nouvelle_annee = request.GET.get("annee")
        try:
            annee_obj = AnneeFiscale.objects.get(annee=nouvelle_annee)
            return redirect("tvs_gestion", annee_id=annee_obj.id)
        except AnneeFiscale.DoesNotExist:
            pass

    # Année sélectionnée
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    annees = AnneeFiscale.objects.all().order_by("-annee")

    # Clients ayant le module TVS
    cms = (
        ClientModuleFiscal.objects
        .filter(annee=annee, module__nom="TVS")
        .select_related("client", "annee")
    )

    for cm in cms:
        cm.declaration = (
            TVSDeclaration.objects.filter(client_module=cm).first()
            or declaration_vide(TVSDeclaration, client_module=cm)
        )
        cm.vehicules = TVSVehicule.objects.filter(declaration=cm.declaration.pk)
        cm.total_tvs = cm.declaration.total_tvs or ""

    return render(request, "tvs/tvs_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "annee_selectionnee": annee,
    })


# ----------------------------------------------------
#   MODULE DESDEB
# ----------------------------------------------------

@login_required
def desdeb_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, DESDEBDeclaration, client_module=cm)

    # Liste des mois + labels
    mois_labels = {
        "janvier": "Janvier (10/02)",
        "fevrier": "Février (10/03)",
        "mars": "Mars (10/04)",
        "avril": "Avril (10/05)",
        "mai": "Mai (10/06)",
        "juin": "Juin (10/07)",
        "juillet": "Juillet (10/08)",
        "aout": "Août (10/09)",
        "septembre": "Septembre (10/10)",
        "octobre": "Octobre (10/11)",
        "novembre": "Novembre (10/12)",
        "decembre": "Décembre (10/01)",
    }

    if request.method == "POST":
        declaration.responsable = request.POST.get("responsable")
        declaration.retour_client = request.POST.get("retour_client")

        # Mise à jour des 12 mois
        for mois in mois_labels.keys():
            setattr(declaration, f"ref_{mois}", request.POST.get(f"ref_{mois}"))
            setattr(declaration, f"statut_{mois}", request.POST.get(f"statut_{mois}"))

        declaration.save()
        messages.success(request, "Déclaration DESDEB enregistrée avec succès.")
        return redirect("desdeb_gestion", annee_id=cm.annee.id)

    # Construction du dictionnaire pour le template
    mois_data = {}
    for mois, label in mois_labels.items():
        mois_data[mois] = {
            "label": label,
            "ref": getattr(declaration, f"ref_{mois}"),
            "statut": getattr(declaration, f"statut_{mois}"),
        }

    return render(request, "desdeb/desdeb_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
        "mois_data": mois_data,

    })


@login_required
def desdeb_gestion(request, annee_id):

    # Gestion du changement d'année via GET
    if "annee" in request.GET:
        nouvelle_annee = request.GET.get("annee")
        try:
            annee_obj = AnneeFiscale.objects.get(annee=nouvelle_annee)
            return redirect("desdeb_gestion", annee_id=annee_obj.id)
        except AnneeFiscale.DoesNotExist:
            pass

    # Affichage normal
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    annees = AnneeFiscale.objects.all().order_by("-annee")

    cms = (
        ClientModuleFiscal.objects
        .filter(annee=annee, module__nom="DESDEB")
        .select_related("client", "annee")
        .prefetch_related("desdeclaration")
    )

    mois_labels = {
        "janvier": "Janvier",
        "fevrier": "Février",
        "mars": "Mars",
        "avril": "Avril",
        "mai": "Mai",
        "juin": "Juin",
        "juillet": "Juillet",
        "aout": "Août",
        "septembre": "Septembre",
        "octobre": "Octobre",
        "novembre": "Novembre",
        "decembre": "Décembre",
    }

    for cm in cms:
        if not hasattr(cm, "desdeclaration"):
            cm.desdeclaration = declaration_vide(DESDEBDeclaration, client_module=cm)

        decl = cm.desdeclaration

        mois_data = {}
        for mois, label in mois_labels.items():
            mois_data[mois] = {
                "label": label,
                "ref": getattr(decl, f"ref_{mois}"),
                "statut": getattr(decl, f"statut_{mois}"),
            }

        cm.mois_data = mois_data

    return render(request, "desdeb/desdeb_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "mois_labels": mois_labels,
        "annee_selectionnee": annee,
    })


# ----------------------------------------------------
#   MODULE DIVIDENDES
# ----------------------------------------------------

@login_required
def dividendes_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, DividendesDeclaration, client_module=cm)

    def to_decimal(value):
        if not value:
            return 0
        return value.replace(",", ".")

    if request.method == "POST":
        declaration.nom = request.POST.get("nom")
        declaration.montant = to_decimal(request.POST.get("montant"))

        declaration.date_paiement = request.POST.get("date_paiement") or None
        declaration.date_2777d = request.POST.get("date_2777d") or None
        declaration.date_2561 = request.POST.get("date_2561") or None

        declaration.annee_versement = request.POST.get("annee_versement")
        declaration.commentaires = request.POST.get("commentaires")

        # Statuts
        declaration.statut_dividendes = request.POST.get("statut_dividendes")
        declaration.statut_2777d = request.POST.get("statut_2777d")
        declaration.statut_2561 = request.POST.get("statut_2561")

        declaration.save()
        messages.success(request, "Déclaration Dividendes enregistrée avec succès.")
        return redirect("dividendes_gestion", annee_id=cm.annee.id)

    return render(request, "dividendes/dividendes_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
    })


@login_required
def dividendes_gestion(request, annee_id):

    # Gestion du changement d'année via GET
    if "annee" in request.GET:
        nouvelle_annee = request.GET.get("annee")
        try:
            annee_obj = AnneeFiscale.objects.get(annee=nouvelle_annee)
            return redirect("dividendes_gestion", annee_id=annee_obj.id)
        except AnneeFiscale.DoesNotExist:
            pass

    # Affichage normal
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    annees = AnneeFiscale.objects.all().order_by("-annee")

    cms = (
        ClientModuleFiscal.objects
        .filter(annee=annee, module__nom="Dividendes")
        .select_related("client", "annee")
        .prefetch_related("dividendes_declaration")
    )

    # Un client sans déclaration apparaît quand même, avec une ligne vide
    for cm in cms:
        if not hasattr(cm, "dividendes_declaration"):
            cm.dividendes_declaration = declaration_vide(DividendesDeclaration, client_module=cm)

        # On prépare les champs supplémentaires pour le template
        decl = cm.dividendes_declaration

        cm.nom = decl.nom
        cm.montant = decl.montant
        cm.date_paiement = decl.date_paiement
        cm.annee_versement = decl.annee_versement
        cm.statut = decl.statut_dividendes

        # Nouveaux champs
        cm.date_2777d = decl.date_2777d
        cm.date_2561 = decl.date_2561

    return render(request, "dividendes/dividendes_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "annee_selectionnee": annee,
    })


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
