"""TVA : saisie CA3 mensuelle, CA3 trimestrielle et CA12."""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from dossiers import tva_statuts
from dossiers.brouillon import ligne_ou_brouillon

from ..models import TVAClientAnnee, TVADeclaration

from .commun import clean_statut


@login_required
def tva_saisie_ca3m(request, tva_client_annee_id):
    tca = get_object_or_404(TVAClientAnnee, id=tva_client_annee_id)

    declaration = ligne_ou_brouillon(request, TVADeclaration, tva_client_annee=tca)

    # Nettoyage pour ENTIER avec espaces FR
    def clean_int(value):
        if not value:
            return None

        value = value.replace(" ", "").replace("\u00A0", "")

        if "," in value or "." in value:
            return None

        try:
            return int(value)
        except:
            return None

    # Liste des mois
    mois = [
        "janvier", "fevrier", "mars", "avril", "mai", "juin",
        "juillet", "aout", "septembre", "octobre", "novembre", "decembre"
    ]

    if request.method == "POST":
        declaration.responsable_declaration = request.POST.get("responsable_declaration", "").strip().upper()[:3]

        for m in mois:
            montant_key = f"tva_{m}"
            statut_key = f"statut_{m}"
            user_key = f"user_{m}"

            # MONTANT
            if montant_key in request.POST:
                montant_brut = request.POST.get(montant_key)
                montant_net = clean_int(montant_brut)
                setattr(declaration, montant_key, montant_net)

            # STATUT
            if statut_key in request.POST:
                setattr(declaration, statut_key, clean_statut(request.POST.get(statut_key)))

            # INITIALLES
            if user_key in request.POST:
                initials = request.POST.get(user_key).strip().upper() or None
                setattr(declaration, user_key, initials)

        declaration.save()
        messages.success(request, "Déclaration TVA mensuelle enregistrée.")
        return redirect("tva_gestion_ca3m")

    return render(request, "tva/tva_saisie_ca3m.html", {
        "tca": tca,
        "declaration": declaration,
        "statuts_tva": tva_statuts.PASTILLES,
    })


@login_required
def tva_saisie_ca3t(request, tva_client_annee_id):
    tca = get_object_or_404(TVAClientAnnee, id=tva_client_annee_id)
    declaration = ligne_ou_brouillon(request, TVADeclaration, tva_client_annee=tca)

    def clean_decimal(value):
        if not value:
            return None
        value = value.replace(",", ".")
        try:
            return Decimal(value)
        except:
            return None

    trimestres = ["t1", "t2", "t3", "t4"]

    if request.method == "POST":

        for t in trimestres:
            montant_key = f"ca3t_{t}"
            statut_key = f"statut_{t}"

            if montant_key in request.POST:
                setattr(declaration, montant_key, clean_decimal(request.POST.get(montant_key)))

            if statut_key in request.POST:
                setattr(declaration, statut_key, clean_statut(request.POST.get(statut_key)))

        declaration.save()
        messages.success(request, "Déclaration trimestrielle enregistrée.")
        return redirect("tva_gestion_ca3t")

    return render(request, "tva/tva_saisie_ca3t.html", {
        "tca": tca,
        "declaration": declaration,
    })


@login_required
def tva_saisie_ca12(request, tva_client_annee_id):
    tca = get_object_or_404(TVAClientAnnee, id=tva_client_annee_id)
    declaration = ligne_ou_brouillon(request, TVADeclaration, tva_client_annee=tca)

    def clean_decimal(value):
        if not value or value.strip() == "":
            return 0
        value = value.replace("\xa0", "").replace(" ", "").replace(",", ".")
        try:
            return float(value)
        except:
            return 0

    # --- Calcul N-1 ---
    annee_actuelle = tca.annee.annee
    annee_precedente = annee_actuelle - 1

    declaration_prec = TVADeclaration.objects.filter(
        tva_client_annee__client=tca.client,
        tva_client_annee__annee__annee=annee_precedente
    ).first()

    if declaration_prec:
        n_1_calcule = (
            (declaration_prec.tva_acompte_1 or 0) +
            (declaration_prec.tva_acompte_2 or 0) +
            (declaration_prec.tva_solde or 0)
        )
    else:
        n_1_calcule = 0

    if request.method == "GET":
        if not declaration.tva_n_1:
            declaration.tva_n_1 = n_1_calcule

    if request.method == "POST":

        declaration.tva_n_1 = clean_decimal(request.POST.get("tva_n_1"))

        declaration.tva_acompte_1 = clean_decimal(request.POST.get("tva_acompte_1"))
        declaration.statut_acompte_1 = clean_statut(request.POST.get("statut_acompte_1"))

        declaration.tva_acompte_2 = clean_decimal(request.POST.get("tva_acompte_2"))
        declaration.statut_acompte_2 = clean_statut(request.POST.get("statut_acompte_2"))

        declaration.tva_solde = clean_decimal(request.POST.get("tva_solde"))
        declaration.statut_solde = clean_statut(request.POST.get("statut_solde"))

        declaration.commentaire_tva_plus_1000 = request.POST.get("commentaire_tva_plus_1000")

        declaration.save()
        messages.success(request, "Déclaration annuelle enregistrée.")
        return redirect("tva_gestion_ca12")

    total_tva_annee = (
        (declaration.tva_acompte_1 or 0) +
        (declaration.tva_acompte_2 or 0) +
        (declaration.tva_solde or 0)
    )

    return render(request, "tva/tva_saisie_ca12.html", {
        "tca": tca,
        "declaration": declaration,
        "n_1_calcule": n_1_calcule,
        "total_tva_annee": total_tva_annee,
    })
