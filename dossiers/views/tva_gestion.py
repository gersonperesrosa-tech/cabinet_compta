"""TVA : pages de gestion et validations."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers import tva_statuts
from dossiers.brouillon import declaration_vide
from dossiers.cellule import (
    CelluleRefusee,
    analyser_montant_entier,
    comparer_montant,
    enregistrer_cellule,
    entier,
    format_montant,
    lire_donnees,
    lire_montant_affiche,
    montant_brut,
    reponse_refus,
    texte,
    verifier_cabinet,
    verifier_client_modifiable,
)
from dossiers.statut_suivi import statuts_suivi_comptable

from ..models import SuiviComptable, TVAAnnee, TVAClientAnnee, TVADeclaration


# -------------------------
# GESTION TVA
# -------------------------


def dernier_mois_echu(annee, aujourd_hui):
    """Numéro (1 à 12) du dernier mois échu de l'année, ou None.

    Année passée : décembre. Année en cours : le mois précédent (aucun en
    janvier). Année future : aucun.
    """
    if annee < aujourd_hui.year:
        return 12
    if annee == aujourd_hui.year and aujourd_hui.month > 1:
        return aujourd_hui.month - 1
    return None


def _cellules_ca3m(decl, mois_courant):
    """Les 12 cellules d'une ligne : montant, pastille, initiales."""
    cellules = []
    for numero, (cle, court, nom) in enumerate(tva_statuts.MOIS, start=1):
        montant = getattr(decl, f"tva_{cle}") if decl else None
        statut = tva_statuts.normaliser(getattr(decl, f"statut_{cle}") if decl else None)
        cellules.append({
            "cle": cle,
            "nom": nom,
            "montant": format_montant(montant),
            "montant_brut": montant_brut(montant),
            "statut": statut,
            "classe": tva_statuts.classe(statut),
            "libelle": tva_statuts.libelle(statut),
            "initiales": (getattr(decl, f"user_{cle}") or "") if decl else "",
            "courant": numero == mois_courant,
        })
    return cellules


@login_required
def tva_gestion_ca3m(request):
    """Gestion TVA mensuelle (CA3M), nouveau thème : docs/theme.md § 6 et § 7.

    Ouvrir la page n'écrit rien : la déclaration est créée au premier
    enregistrement d'une cellule (tva_ca3m_cellule).
    """
    annee_id = request.GET.get("annee", "")
    if annee_id.isdigit():
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    aujourd_hui = timezone.localdate()
    lignes = []
    mois_courant = mois_echu = None
    if annee is not None:
        mois_courant = aujourd_hui.month if annee.annee == aujourd_hui.year else None
        mois_echu = dernier_mois_echu(annee.annee, aujourd_hui)

        # Clients archivés compris, comme avant (grisés, lecture seule).
        tcas = list(
            TVAClientAnnee.objects.filter(annee=annee, module__type="CA3M").select_related("client")
        )
        declarations = {}
        for decl in TVADeclaration.objects.filter(tva_client_annee__in=tcas).order_by("pk"):
            declarations.setdefault(decl.tva_client_annee_id, decl)
        statuts = statuts_suivi_comptable([tca.client_id for tca in tcas], annee.annee)

        for tca in tcas:
            client = tca.client
            decl = declarations.get(tca.pk)
            lignes.append({
                "tca": tca,
                "client": client,
                "responsable": decl.responsable_declaration if decl else "",
                "statut_suivi": statuts[client.pk],
                "recherche": f"{client.nom} {client.numero or ''}",
                "cellules": _cellules_ca3m(decl, mois_courant),
            })

        # Tri : jour d'échéance croissant, puis nom ; sans échéance en dernier.
        lignes.sort(key=lambda l: (
            l["client"].jour_echeance_tva is None,
            l["client"].jour_echeance_tva or 0,
            l["client"].nom.lower(),
            l["tca"].pk,
        ))

    # Indicateurs : clients archivés exclus.
    actives = [l for l in lignes if not l["client"].archive]
    indicateurs = {"clients": len(actives)}
    if mois_echu:
        statuts_du_mois = [l["cellules"][mois_echu - 1]["statut"] for l in actives]
        indicateurs.update({
            "mois": tva_statuts.NOM_MOIS[tva_statuts.CLES_MOIS[mois_echu - 1]],
            "acceptees": sum(s in tva_statuts.ACCEPTE for s in statuts_du_mois),
            "attente_client": sum(s in tva_statuts.ATTENTE_CLIENT for s in statuts_du_mois),
            "a_faire": sum(s == tva_statuts.A_FAIRE for s in statuts_du_mois),
        })

    return render(request, "tva/gestion/ca3m.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "lignes": lignes,
        "mois": [{"court": court, "nom": nom, "courant": numero == mois_courant}
                 for numero, (_, court, nom) in enumerate(tva_statuts.MOIS, start=1)],
        "indicateurs": indicateurs,
        "pastilles": tva_statuts.PASTILLES,
    })


@login_required
@require_POST
def tva_ca3m_cellule(request):
    """Enregistre une cellule du tableau CA3M (montant ou statut d'un mois).

    JSON : {"ligne": id du TVAClientAnnee, "colonne": mois ("janvier"…),
    "champ": "montant" | "statut", "valeur": …, "avant": valeur affichée}.
    Logique commune (conflit, création, initiales, audit) : dossiers/cellule.py.
    """
    try:
        verifier_cabinet(request.user)
        donnees = lire_donnees(request)
        tca = (TVAClientAnnee.objects.select_related("client", "module", "annee")
               .filter(pk=entier(donnees, "ligne")).first())
        if tca is None:
            raise CelluleRefusee("Client introuvable. Rechargez la page.", 404)
        if tca.module.type != "CA3M" or tca.module.annee_id != tca.annee_id:
            raise CelluleRefusee(
                "Ce client n'est pas inscrit à la TVA mensuelle (CA3M) cette année.", 400)
        verifier_client_modifiable(tca.client)

        mois = texte(donnees, "colonne")
        if mois not in tva_statuts.CLES_MOIS:
            raise CelluleRefusee("Mois inconnu. Rechargez la page.")

        champ = texte(donnees, "champ")
        if champ == "montant":
            nouvelle = analyser_montant_entier(texte(donnees, "valeur"))
            avant = lire_montant_affiche(texte(donnees, "avant"))
            options = {"champ": f"tva_{mois}", "normaliser": comparer_montant,
                       "afficher": format_montant}
        elif champ == "statut":
            nouvelle = texte(donnees, "valeur")
            if nouvelle not in tva_statuts.CODES:
                raise CelluleRefusee("Statut inconnu. Rechargez la page.")
            avant = texte(donnees, "avant")
            options = {"champ": f"statut_{mois}", "normaliser": tva_statuts.normaliser,
                       "afficher": tva_statuts.libelle}
        else:
            raise CelluleRefusee("Requête illisible. Rechargez la page.")

        resultat = enregistrer_cellule(
            request=request,
            modele=TVADeclaration,
            cles={"tva_client_annee": tca},
            nouvelle=nouvelle,
            avant=avant,
            client=tca.client,
            champ_initiales=f"user_{mois}",
            verrou=TVAClientAnnee.objects.filter(pk=tca.pk),
            libelle=f"TVA CA3M {tca.annee.annee}, {tva_statuts.NOM_MOIS[mois]}, "
                    f"{'montant' if champ == 'montant' else 'statut'}",
            **options,
        )
    except CelluleRefusee as erreur:
        return reponse_refus(erreur)

    reponse = {"ok": True, "initiales": resultat["initiales"] or ""}
    valeur = resultat["nouvelle"]
    if champ == "montant":
        reponse.update(valeur=montant_brut(valeur), affichage=format_montant(valeur))
    else:
        code = tva_statuts.normaliser(valeur)
        reponse.update(valeur=code, classe=tva_statuts.classe(code),
                       libelle=tva_statuts.libelle(code))
    return JsonResponse(reponse)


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
