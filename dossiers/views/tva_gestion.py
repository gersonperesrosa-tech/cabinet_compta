"""TVA : pages de gestion et validations."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dossiers.brouillon import declaration_vide

from ..models import SuiviComptable, TVAAnnee, TVAClientAnnee, TVADeclaration


# -------------------------
# GESTION TVA
# -------------------------


@login_required
def tva_gestion_ca3m(request):
    annee_id = request.GET.get("annee")

    # Sélection de l'année
    if annee_id:
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    # Tous les clients CA3M
    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA3M"
    ).select_related("client", "module")

    # 🔍 Recherche dynamique
    search = request.GET.get("search")
    if search:
        tca_list = tca_list.filter(client__nom__icontains=search)

    # 🔥 Ajout du suivi comptable + déclaration TVA
    for tca in tca_list:

        # Suivi comptable
        tca.suivi = SuiviComptable.objects.filter(
            client=tca.client,
            annee=annee.annee
        ).first()

        # Déclaration TVA
        decl = TVADeclaration.objects.filter(
            tva_client_annee=tca
        ).first()

        # Sans déclaration : ligne vide, statuts « blanc »
        tca.declaration_obj = decl or declaration_vide(TVADeclaration, tva_client_annee=tca)

        # 🔥 TOTAL TVA MENSUELLE
        if decl:
            total = 0
            for v in [
                decl.tva_janvier, decl.tva_fevrier, decl.tva_mars,
                decl.tva_avril, decl.tva_mai, decl.tva_juin,
                decl.tva_juillet, decl.tva_aout, decl.tva_septembre,
                decl.tva_octobre, decl.tva_novembre, decl.tva_decembre
            ]:
                if v:
                    total += v
            tca.total_tva = total
        else:
            tca.total_tva = None

    return render(request, "tva/gestion/ca3m.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "tca_list": tca_list,
    })


@login_required
@require_POST
def tva_valider_ca3m(request, annee_id):
    annee = get_object_or_404(TVAAnnee, id=annee_id)

    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA3M"
    )

    if request.method == "POST":
        for tca in tca_list:
            declaration = TVADeclaration.objects.filter(tva_client_annee=tca).first()
            if declaration:
                champs = [
                    "statut_janvier", "statut_fevrier", "statut_mars",
                    "statut_avril", "statut_mai", "statut_juin",
                    "statut_juillet", "statut_aout", "statut_septembre",
                    "statut_octobre", "statut_novembre", "statut_decembre",
                ]

                for field in champs:
                    if getattr(declaration, field) == "VERT_CLAIR":
                        setattr(declaration, field, "VERT_FONCE")

                declaration.save()

        messages.success(request, "Toutes les télétransmissions CA3M ont été validées.")
        return redirect("tva_gestion_ca3m")


@login_required
def tva_gestion_ca3t(request):
    annee_id = request.GET.get("annee")

    if annee_id:
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA3T"
    ).select_related("client", "module")

    search = request.GET.get("search")
    if search:
        tca_list = tca_list.filter(
            Q(client__nom__icontains=search) |
            Q(client__numero__icontains=search) |
            Q(client__jour_echeance_tva__icontains=search)
        )

    for tca in tca_list:

        # Suivi comptable
        tca.suivi = SuiviComptable.objects.filter(
            client=tca.client,
            annee=annee.annee
        ).first()

        # Déclaration TVA
        decl = TVADeclaration.objects.filter(
            tva_client_annee=tca
        ).first()

        # Sans déclaration : ligne vide, statuts « blanc »
        tca.declaration_obj = decl or declaration_vide(TVADeclaration, tva_client_annee=tca)

        # 🔥 TOTAL TVA TRIMESTRIELLE
        if decl:
            total = 0
            for v in [decl.ca3t_t1, decl.ca3t_t2, decl.ca3t_t3, decl.ca3t_t4]:
                if v:
                    total += v
            tca.total_tva = total
        else:
            tca.total_tva = None

    return render(request, "tva/gestion/ca3t.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "tca_list": tca_list,
    })


@login_required
@require_POST
def tva_valider_ca3t(request, annee_id):
    annee = get_object_or_404(TVAAnnee, id=annee_id)

    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA3T"
    )

    if request.method == "POST":
        for tca in tca_list:
            declaration = TVADeclaration.objects.filter(tva_client_annee=tca).first()
            if declaration:
                champs = ["statut_t1", "statut_t2", "statut_t3", "statut_t4"]

                for field in champs:
                    if getattr(declaration, field) == "VERT_CLAIR":
                        setattr(declaration, field, "VERT_FONCE")

                declaration.save()

        messages.success(request, "Toutes les télétransmissions CA3T ont été validées.")
        return redirect("tva_gestion_ca3t")


@login_required
def tva_gestion_ca12(request):
    annee_id = request.GET.get("annee")

    if annee_id:
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA12"
    ).select_related("client", "module")

    search = request.GET.get("search")
    if search:
        tca_list = tca_list.filter(
            Q(client__nom__icontains=search) |
            Q(client__numero__icontains=search) |
            Q(client__jour_echeance_tva__icontains=search)
        )

    for tca in tca_list:
        tca.suivi = SuiviComptable.objects.filter(
            client=tca.client,
            annee=annee.annee
        ).first()

        decl = TVADeclaration.objects.filter(
            tva_client_annee=tca
        ).first()

        # Sans déclaration : ligne vide, statuts « blanc »
        tca.declaration_obj = decl or declaration_vide(TVADeclaration, tva_client_annee=tca)

        # 🔥 total_tva_annee pour le template de gestion
        if decl:
            total = 0
            for v in [decl.tva_acompte_1, decl.tva_acompte_2, decl.tva_solde]:
                if v:
                    total += v
            tca.total_tva_annee = total
        else:
            tca.total_tva_annee = None

    return render(request, "tva/gestion/ca12.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "tca_list": tca_list,
    })


@login_required
@require_POST
def tva_valider_ca12(request, annee_id):
    annee = get_object_or_404(TVAAnnee, id=annee_id)

    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="CA12"
    )

    if request.method == "POST":
        for tca in tca_list:
            declaration = TVADeclaration.objects.filter(tva_client_annee=tca).first()
            if declaration:
                champs = ["statut_acompte_1", "statut_acompte_2", "statut_solde"]

                for field in champs:
                    if getattr(declaration, field) == "VERT_CLAIR":
                        setattr(declaration, field, "VERT_FONCE")

                declaration.save()

        messages.success(request, "Toutes les télétransmissions CA12 ont été validées.")
        return redirect("tva_gestion_ca12")


@login_required
def tva_gestion_fr(request):
    # Sélection de l'année
    annee_id = request.GET.get("annee")

    if annee_id:
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    # Tous les clients en Franchise pour cette année
    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="FR"
    ).select_related("client", "module")

    # 🔍 Recherche
    search = request.GET.get("search")
    if search:
        tca_list = tca_list.filter(
            Q(client__nom__icontains=search) |
            Q(client__numero__icontains=search)
        )

    # 🔥 AJOUT ESSENTIEL : suivi comptable
    for tca in tca_list:
        tca.suivi = SuiviComptable.objects.filter(
            client=tca.client,
            annee=annee.annee   # ⚠️ IMPORTANT : pas annee.id
        ).first()

    return render(request, "tva/gestion/fr.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "tca_list": tca_list,
    })


@login_required
def tva_gestion_exo(request):
    # Sélection de l'année
    annee_id = request.GET.get("annee")

    if annee_id:
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    # Tous les clients exonérés pour cette année
    tca_list = TVAClientAnnee.objects.filter(
        annee=annee,
        module__type="EXO"
    ).select_related("client", "module")

    # 🔍 Recherche
    search = request.GET.get("search")
    if search:
        tca_list = tca_list.filter(
            Q(client__nom__icontains=search) |
            Q(client__numero__icontains=search)
        )

    # 🔥 Ajout du suivi comptable
    for tca in tca_list:
        tca.suivi = SuiviComptable.objects.filter(
            client=tca.client,
            annee=annee.annee
        ).first()

    return render(request, "tva/gestion/exo.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "tca_list": tca_list,
    })
