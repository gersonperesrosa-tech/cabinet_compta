"""IS, CFE et CVAE."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from dossiers.brouillon import declaration_vide, ligne_ou_brouillon

from ..models import (
    AnneeFiscale,
    CFEDeclaration,
    CVAEDeclaration,
    ClientModuleFiscal,
    ISDeclaration,
    TVADeclaration,
)


# ----------------------------------------------------
#   NOUVEAU MODULE IS
# ----------------------------------------------------

@login_required
def is_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, ISDeclaration, client_module=cm)

    # -----------------------------
    # Pré-remplissage N-1 et N-2
    # -----------------------------
    annee_actuelle = cm.annee.annee

    prev_1 = ISDeclaration.objects.filter(
        client_module__client=cm.client,
        client_module__annee__annee=annee_actuelle - 1
    ).first()

    prev_2 = ISDeclaration.objects.filter(
        client_module__client=cm.client,
        client_module__annee__annee=annee_actuelle - 2
    ).first()

    if request.method == "GET":
        if not declaration.is_n_1 and prev_1:
            declaration.is_n_1 = prev_1.total_is or ""
        if not declaration.is_n_2 and prev_2:
            declaration.is_n_2 = prev_2.total_is or ""

    # -----------------------------
    # Enregistrement POST
    # -----------------------------
    if request.method == "POST":

        # IS N-2 / N-1
        declaration.is_n_2 = request.POST.get("is_n_2") or ""
        declaration.is_n_1 = request.POST.get("is_n_1") or ""

        # Acomptes 1 → 4
        for i in range(1, 5):
            declaration.__setattr__(f"acompte_{i}", request.POST.get(f"acompte_{i}") or "")
            declaration.__setattr__(f"statut_acompte_{i}", request.POST.get(f"statut_acompte_{i}") or "")

        # Solde
        declaration.solde = request.POST.get("solde") or ""
        declaration.statut_solde = request.POST.get("statut_solde") or ""

        # Total IS (nouveau champ)
        declaration.total_is = request.POST.get("total_is") or ""

        # Commentaire
        declaration.commentaire_plus_3000 = request.POST.get("commentaire_plus_3000") or ""

        declaration.save()
        messages.success(request, "Déclaration IS enregistrée.")
        return redirect("is_gestion", annee_id=cm.annee.id)

    # -----------------------------
    # Construction des acomptes pour le template
    # -----------------------------
    acompte_values = []
    for i in range(1, 5):
        acompte_values.append({
            "numero": i,
            "montant": getattr(declaration, f"acompte_{i}", ""),
            "statut": getattr(declaration, f"statut_acompte_{i}", ""),
        })

    return render(request, "is/is_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
        "acompte_values": acompte_values,
    })


@login_required
def is_gestion(request, annee_id):

    annees = AnneeFiscale.objects.order_by("annee")

    annee_param = request.GET.get("annee")
    if annee_param:
        annee = get_object_or_404(AnneeFiscale, annee=annee_param)
    else:
        annee = get_object_or_404(AnneeFiscale, id=annee_id)

    cms = ClientModuleFiscal.objects.filter(
        module__nom="IS",
        annee=annee
    ).select_related("client")

    for cm in cms:
        cm.declaration = (
            ISDeclaration.objects.filter(client_module=cm).first()
            or declaration_vide(ISDeclaration, client_module=cm)
        )
        d = cm.declaration

        cm.total_is = d.total_is or ""

        cm.acomptes = [
            {
                "numero": i,
                "montant": getattr(d, f"acompte_{i}", "") or "",
                "statut": getattr(d, f"statut_acompte_{i}", "") or "",
            }
            for i in range(1, 5)
        ]

    return render(request, "is/is_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "annee_selectionnee": annee,
    })


# ----------------------------------------------------
#   MODULE CFE
# ----------------------------------------------------


# --- CFE ---

@login_required
def cfe_gestion(request, annee_id):
    annees = AnneeFiscale.objects.order_by("annee")

    # Année sélectionnée
    annee_param = request.GET.get("annee")
    if annee_param:
        annee = get_object_or_404(AnneeFiscale, annee=annee_param)
    else:
        annee = get_object_or_404(AnneeFiscale, id=annee_id)

    # Tous les clients ayant le module CFE
    cms = ClientModuleFiscal.objects.filter(
        module__nom="CFE",
        annee=annee
    ).select_related("client")

    for cm in cms:
        cm.declaration = (
            CFEDeclaration.objects.filter(client_module=cm).first()
            or declaration_vide(CFEDeclaration, client_module=cm)
        )
        d = cm.declaration

        # Total CFE (texte)
        cm.total_cfe = d.total_cfe or ""

    return render(request, "cfe/cfe_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "annee_selectionnee": annee,
        # CFE utilise les mêmes statuts que le partial de saisie, à
        # l'exception de ROUGE qui n'y est pas proposé.
        "cfe_statuts": [
            statut for statut in TVADeclaration.TVA_STATUTS
            if statut[0] != "ROUGE"
        ],
    })


@login_required
def cfe_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, CFEDeclaration, client_module=cm)

    # -----------------------------
    # Pré-remplissage CFE N-1
    # -----------------------------
    annee_actuelle = cm.annee.annee

    prev = CFEDeclaration.objects.filter(
        client_module__client=cm.client,
        client_module__annee__annee=annee_actuelle - 1
    ).first()

    if request.method == "GET":
        if not declaration.cfe_n_1 and prev:
            declaration.cfe_n_1 = prev.total_cfe or ""

    # -----------------------------
    # Enregistrement POST
    # -----------------------------
    if request.method == "POST":

        # Champs montants (texte)
        declaration.cfe_n_1 = request.POST.get("cfe_n_1") or ""
        declaration.acompte_cfe = request.POST.get("acompte_cfe") or ""
        declaration.solde_cfe = request.POST.get("solde_cfe") or ""

        # Nouveau champ : Total CFE
        declaration.total_cfe = request.POST.get("total_cfe") or ""

        # Statuts (mêmes que IS)
        declaration.statut_acompte = request.POST.get("statut_acompte") or ""
        declaration.statut_solde = request.POST.get("statut_solde") or ""
        declaration.statut_1447c = request.POST.get("statut_1447c") or ""

        # Informations complémentaires
        declaration.mode_paiement = request.POST.get("mode_paiement", "")
        declaration.degrevement = request.POST.get("degrevement", "")
        declaration.formulaire_1447c = request.POST.get("formulaire_1447c", "")
        declaration.commentaire_plus_3000 = request.POST.get("commentaire_plus_3000", "")

        declaration.save()
        messages.success(request, "Déclaration CFE enregistrée avec succès.")
        return redirect("cfe_gestion", annee_id=cm.annee.id)

    return render(request, "cfe/cfe_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
    })


# ----------------------------------------------------
#   MODULE CVAE
# ----------------------------------------------------


@login_required
def cvae_saisie(request, client_module_id):
    cm = get_object_or_404(ClientModuleFiscal, id=client_module_id)
    declaration = ligne_ou_brouillon(request, CVAEDeclaration, client_module=cm)

    # -----------------------------
    # Pré-remplissage CVAE N-1
    # -----------------------------
    annee_actuelle = cm.annee.annee

    prev = CVAEDeclaration.objects.filter(
        client_module__client=cm.client,
        client_module__annee__annee=annee_actuelle - 1
    ).first()

    if request.method == "GET":
        if not declaration.cvae_n_1 and prev:
            declaration.cvae_n_1 = prev.total_cvae or ""

    # -----------------------------
    # Enregistrement POST
    # -----------------------------
    if request.method == "POST":

        # Champs montants (texte)
        declaration.cvae_n_1 = request.POST.get("cvae_n_1") or ""
        declaration.acompte_cvae = request.POST.get("acompte_cvae") or ""
        declaration.acompte2_cvae = request.POST.get("acompte2_cvae") or ""   # ⭐ NOUVEAU
        declaration.solde_cvae = request.POST.get("solde_cvae") or ""

        # Total CVAE (texte)
        declaration.total_cvae = request.POST.get("total_cvae") or ""

        # Statuts
        declaration.statut_acompte_cvae = request.POST.get("statut_acompte_cvae") or ""
        declaration.statut_acompte2_cvae = request.POST.get("statut_acompte2_cvae") or ""  # ⭐ NOUVEAU
        declaration.statut_solde_cvae = request.POST.get("statut_solde_cvae") or ""

        # Commentaire
        declaration.commentaire_plus_1500 = request.POST.get("commentaire_plus_1500", "")

        declaration.save()
        messages.success(request, "Déclaration CVAE enregistrée avec succès.")
        return redirect("cvae_gestion", annee_id=cm.annee.id)

    return render(request, "cvae/cvae_saisie.html", {
        "client_module": cm,
        "declaration": declaration,
        "annee_selectionnee": cm.annee,
    })


@login_required
def cvae_gestion(request, annee_id):

    # Gestion du changement d'année via GET
    if "annee" in request.GET:
        nouvelle_annee = request.GET.get("annee")
        try:
            annee_obj = AnneeFiscale.objects.get(annee=nouvelle_annee)
            return redirect("cvae_gestion", annee_id=annee_obj.id)
        except AnneeFiscale.DoesNotExist:
            pass

    # Année sélectionnée
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    annees = AnneeFiscale.objects.all().order_by("-annee")

    # Tous les clients ayant le module CVAE
    cms = (
        ClientModuleFiscal.objects
        .filter(annee=annee, module__nom="CVAE")
        .select_related("client", "annee")
    )

    # Un client sans déclaration apparaît quand même, avec une ligne vide
    for cm in cms:
        cm.declaration = (
            CVAEDeclaration.objects.filter(client_module=cm).first()
            or declaration_vide(CVAEDeclaration, client_module=cm)
        )

        # Total CVAE (texte)
        cm.total_cvae = cm.declaration.total_cvae or ""

    return render(request, "cvae/cvae_gestion.html", {
        "annee": annee,
        "annees": annees,
        "cms": cms,
        "annee_selectionnee": annee,
    })
