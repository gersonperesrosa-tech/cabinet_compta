"""TVA : pages de gestion et validations.

CA3M, CA3T et CA12 partagent tout : un régime est décrit une fois
(REGIMES_TVA : périodes, indicateur, textes), la page est construite par
_page_gestion et affichée par un seul gabarit (tva/gestion/gestion.html).
Saisie : un seul point d'entrée, tva_cellule (docs/theme.md § 6 et § 7).
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable, Optional

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers import tva_statuts
from dossiers.cellule import (
    CelluleRefusee,
    Montant,
    Texte,
    description_declaree,
    enregistrer,
    entier,
    format_montant,
    lire_donnees,
    montant_brut,
    reponse_refus,
    texte,
    verifier_cabinet,
    verifier_client_modifiable,
)
from dossiers.gestion_periodes import (  # noqa: F401 (dernier_*_echu : importés par les tests)
    TRI_NOMBRE,
    TRI_TEXTE,
    Periode,
    ajouter_tri,
    bouton_masquer_traitees,
    valeur_tri,
    cellules_modifiables,
    cellules_periodes,
    colonnes_periodes,
    dernier_mois_echu,
    dernier_trimestre_echu,
    index_mois_echu,
    index_mois_en_cours,
    index_trimestre_echu,
    index_trimestre_en_cours,
    indicateurs_periodes,
    periodes_mensuelles,
    periodes_trimestrielles,
    separer_archives,
)
from dossiers.statut_suivi import derniers_suivis, statuts_colonne

from ..models import TVAAnnee, TVAClientAnnee, TVADeclaration


# -------------------------
# PÉRIODES ET RÈGLES D'INDICATEUR
# -------------------------

# Périodes (dossiers/gestion_periodes.py) : mois, trimestres, acomptes CA12.
PERIODES_CA3M = periodes_mensuelles("tva_{}", "statut_{}", "user_{}")

PERIODES_CA3T = periodes_trimestrielles("ca3t_t{}", "statut_t{}", "user_t{}")

PERIODES_CA12 = [
    Periode("acompte_1", "Acompte 1", "Acompte de juillet", "acompte 1", "de l'acompte 1",
            "Acompte 1", "tva_acompte_1", "statut_acompte_1", "user_acompte_1"),
    Periode("acompte_2", "Acompte 2", "Acompte de décembre", "acompte 2", "de l'acompte 2",
            "Acompte 2", "tva_acompte_2", "statut_acompte_2", "user_acompte_2"),
    Periode("solde", "Solde en N+1", "Solde de l'année, déclaré en mai de l'année suivante",
            "solde", "du solde", "Solde", "tva_solde", "statut_solde", "user_solde"),
]


def prochaine_echeance_ca12(annee, aujourd_hui):
    """Prochaine échéance CA12 à venir, mois en cours compris (la CA12 se prépare
    à l'avance) : "acompte_1" (juillet), "acompte_2" (décembre) ou "solde" (mai N+1).

    Pour l'année N : janvier à juillet N → acompte 1 ; août à décembre N →
    acompte 2 ; à partir de janvier N+1 (et toute année plus ancienne) → solde ;
    année future → acompte 1.
    """
    if annee > aujourd_hui.year:
        return "acompte_1"
    if annee == aujourd_hui.year:
        return "acompte_1" if aujourd_hui.month <= 7 else "acompte_2"
    return "solde"


def _index_echeance_ca12(annee, aujourd_hui):
    return [p.cle for p in PERIODES_CA12].index(prochaine_echeance_ca12(annee, aujourd_hui))


# -------------------------
# CA12 : TVA N-1, TOTAL, COMMENTAIRE
# -------------------------

def total_ca12(decl):
    """Acompte 1 + acompte 2 + solde ; None si aucune déclaration ou aucun montant."""
    if decl is None:
        return None
    montants = [v for v in (decl.tva_acompte_1, decl.tva_acompte_2, decl.tva_solde) if v is not None]
    return sum(montants) if montants else None


def _reponse_total_ca12(decl):
    total = total_ca12(decl)
    return {"total": {"valeur": montant_brut(total), "affichage": format_montant(total)}}


def totaux_ca12_annee_precedente(tcas, annee):
    """{client_id: total CA12 de l'année précédente} : déclaration CA12 seulement.

    Un client sans CA12 l'année précédente (autre régime ou non inscrit) n'y
    figure pas : sa case TVA N-1 reste vide.
    """
    totaux = {}
    declarations = (
        TVADeclaration.objects
        .filter(tva_client_annee__client_id__in=[tca.client_id for tca in tcas],
                tva_client_annee__annee__annee=annee.annee - 1,
                tva_client_annee__module__type="CA12")
        .select_related("tva_client_annee")
        .order_by("pk")
    )
    for decl in declarations:
        totaux.setdefault(decl.tva_client_annee.client_id, total_ca12(decl))
    return totaux


def _colonnes_ca12(colonnes):
    return [
        {"court": "TVA N‑1", "classe": "num", "largeur": 110, "tri": TRI_NOMBRE,
         "titre": "TVA de l'année précédente : valeur saisie, sinon total CA12 de l'année précédente"},
        *[dict(c, largeur=124) for c in colonnes],
        {"court": "Total TVA année", "titre": "Acompte 1 + acompte 2 + solde", "classe": "num col-total", "largeur": 110,
         "tri": TRI_NOMBRE},
        {"court": "Commentaire", "titre": "Commentaire", "classe": "", "largeur": 260, "tri": TRI_TEXTE},
    ]


def _cellules_ca12(cellules, decl, tca, totaux_n_1, annee):
    enregistree = decl.tva_n_1 if decl else None
    if enregistree is not None and enregistree == 0:
        enregistree = None  # ancienne saisie : 0 pour une case vide
    calcul = totaux_n_1.get(tca.client_id)
    n_1 = {
        "type": "montant", "cle": "n_1", "largeur": 110,
        "montant_brut": montant_brut(enregistree),
        "calcul": format_montant(calcul),
        "titre_calcul": f"Calculé : total CA12 {annee.annee - 1}" if calcul is not None else "",
        "titre": "TVA N-1 : double-clic ou Entrée pour saisir une autre valeur",
    }
    if enregistree is not None:
        n_1.update(montant=format_montant(enregistree), calcule=False)
    else:
        n_1.update(montant=n_1["calcul"], calcule=calcul is not None)
    commentaire = (decl.commentaire_tva_plus_1000 or "") if decl else ""
    return [
        n_1,
        *[dict(c, largeur=124) for c in cellules],
        {"type": "total", "nom": "total", "largeur": 110, "affichage": format_montant(total_ca12(decl))},
        {"type": "texte", "cle": "commentaire", "largeur": 260, "valeur": commentaire,
         "indication": "Commentaire : double-clic ou Entrée pour modifier"},
    ]


# -------------------------
# RÉGIMES
# -------------------------

@dataclass(frozen=True)
class RegimeTVA:
    code: str                    # type du TVAModule
    titre: str                   # titre de la page
    inscrits: str                # « à la TVA mensuelle » (tableau vide)
    periodes: list
    url_gestion: str
    url_valider: str
    titre_valider: str           # bouton « Valider les télétransmissions », au survol
    periode_courante: Callable   # (année, aujourd'hui) → index mis en avant, ou None
    periode_indicateur: Callable  # (année, aujourd'hui) → index des indicateurs, ou None
    note_indicateur: str         # sous les chiffres (« Dernier mois échu »)
    aucun_indicateur: str        # quand aucune période (« Aucun mois échu »)
    # Bouton « Masquer les déclarations traitées » sur la période des indicateurs (4.3d).
    masquer_traitees: bool = False
    # (année, aujourd'hui) → index de la colonne vers laquelle le tableau défile
    # à l'ouverture (data-defiler, 4.3d), ou None.
    periode_defilement: Optional[Callable] = None
    # Colonnes en plus (CA12) : (colonnes des périodes) → colonnes de la page,
    # et (cellules des périodes, déclaration, inscription, préparation, année) → cellules.
    preparer: Optional[Callable] = None
    completer_colonnes: Optional[Callable] = None
    completer_cellules: Optional[Callable] = None


REGIMES_TVA = {
    "CA3M": RegimeTVA(
        code="CA3M", titre="TVA mensuelle (CA3M)", inscrits="à la TVA mensuelle",
        periodes=PERIODES_CA3M, url_gestion="tva_gestion_ca3m", url_valider="tva_valider_ca3m",
        titre_valider="Tous les mois « Télétransmis » passent à « Accepté »",
        periode_courante=index_mois_en_cours,
        periode_indicateur=index_mois_echu,
        note_indicateur="Dernier mois échu", aucun_indicateur="Aucun mois échu",
        masquer_traitees=True, periode_defilement=index_mois_echu,
    ),
    "CA3T": RegimeTVA(
        code="CA3T", titre="TVA trimestrielle (CA3T)", inscrits="à la TVA trimestrielle",
        periodes=PERIODES_CA3T, url_gestion="tva_gestion_ca3t", url_valider="tva_valider_ca3t",
        titre_valider="Tous les trimestres « Télétransmis » passent à « Accepté »",
        periode_courante=index_trimestre_en_cours,
        periode_indicateur=index_trimestre_echu,
        note_indicateur="Dernier trimestre échu", aucun_indicateur="Aucun trimestre échu",
        masquer_traitees=True, periode_defilement=index_trimestre_echu,
    ),
    "CA12": RegimeTVA(
        code="CA12", titre="TVA annuelle (CA12)", inscrits="à la TVA annuelle (CA12)",
        periodes=PERIODES_CA12, url_gestion="tva_gestion_ca12", url_valider="tva_valider_ca12",
        titre_valider="Toutes les échéances « Télétransmis » passent à « Accepté »",
        periode_courante=lambda annee, jour: None,
        periode_indicateur=_index_echeance_ca12,
        note_indicateur="Prochaine échéance", aucun_indicateur="",
        masquer_traitees=True,
        preparer=totaux_ca12_annee_precedente,
        completer_colonnes=_colonnes_ca12,
        completer_cellules=_cellules_ca12,
    ),
}


# -------------------------
# GESTION TVA : CONSTRUCTION COMMUNE DES PAGES CA3M, CA3T, CA12
# -------------------------

def _inscriptions(regime, annee):
    """Inscriptions du régime pour l'année (clients archivés compris) et
    {id de l'inscription: déclaration} (la première, s'il y en a plusieurs)."""
    tcas = list(
        TVAClientAnnee.objects.filter(annee=annee, module__type=regime.code).select_related("client")
    )
    declarations = {}
    for decl in TVADeclaration.objects.filter(tva_client_annee__in=tcas).order_by("pk"):
        declarations.setdefault(decl.tva_client_annee_id, decl)
    return tcas, declarations


def indicateurs_tva(regime, annee):
    """Indicateurs de la page du régime pour l'année, relus en base : renvoyés
    par tva_cellule après un enregistrement. Même règle que l'affichage
    (indicateurs_periodes) ; la page, elle, réutilise ses lignes déjà chargées."""
    tcas, declarations = _inscriptions(regime, annee)
    lignes = [{"client": tca.client, "declaration": declarations.get(tca.pk)} for tca in tcas]
    index = regime.periode_indicateur(annee.annee, timezone.localdate())
    return indicateurs_periodes(lignes, regime.periodes, index)


def _page_gestion(request, regime):
    """Page de gestion d'un régime (docs/theme.md § 6 et § 7).

    Ouvrir la page n'écrit rien : la déclaration est créée au premier
    enregistrement d'une cellule (tva_cellule).
    """
    annee_id = request.GET.get("annee", "")
    if annee_id.isdigit():
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    aujourd_hui = timezone.localdate()
    lignes = []
    courante = indicateur = defiler = None
    if annee is not None:
        courante = regime.periode_courante(annee.annee, aujourd_hui)
        indicateur = regime.periode_indicateur(annee.annee, aujourd_hui)
        if regime.periode_defilement is not None:
            defiler = regime.periode_defilement(annee.annee, aujourd_hui)

        # Clients archivés compris : tableau à part (4.5b), grisés, lecture seule.
        tcas, declarations = _inscriptions(regime, annee)
        statuts = statuts_colonne([tca.client for tca in tcas])
        preparation = regime.preparer(tcas, annee) if regime.preparer else None

        for tca in tcas:
            client = tca.client
            decl = declarations.get(tca.pk)
            cellules = cellules_periodes(regime.periodes, decl, courante)
            if regime.completer_cellules:
                cellules = regime.completer_cellules(cellules, decl, tca, preparation, annee)
            ajouter_tri(cellules)
            lignes.append({
                "tca": tca,
                "client": client,
                "declaration": decl,
                "responsable": decl.responsable_declaration if decl else "",
                "statut_suivi": statuts[client.pk],
                "recherche": f"{client.nom} {client.numero or ''}",
                "cellules": cellules,
            })

        # Tri : jour d'échéance croissant, puis nom ; sans échéance en dernier.
        lignes.sort(key=lambda l: (
            l["client"].jour_echeance_tva is None,
            l["client"].jour_echeance_tva or 0,
            l["client"].nom.lower(),
            l["tca"].pk,
        ))

    # Indicateurs : clients archivés exclus.
    indicateurs = indicateurs_periodes(lignes, regime.periodes, indicateur)
    lignes, archives = separer_archives(lignes)

    colonnes = colonnes_periodes(regime.periodes, courante, defiler)
    if regime.completer_colonnes:
        colonnes = regime.completer_colonnes(colonnes)

    return render(request, "tva/gestion/gestion.html", {
        "regime": regime,
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "lignes": lignes,
        "archives": archives,
        "colonnes": colonnes,
        "nb_colonnes": 5 + len(colonnes),
        "indicateurs": indicateurs,
        "masquer": (bouton_masquer_traitees(regime.periodes, indicateur)
                    if annee is not None and regime.masquer_traitees else None),
        "pastilles": tva_statuts.PASTILLES,
        "url_cellule": reverse("tva_cellule"),
        "palette": "palette-tva",
    })


@login_required
def tva_gestion_ca3m(request):
    return _page_gestion(request, REGIMES_TVA["CA3M"])


@login_required
def tva_gestion_ca3t(request):
    return _page_gestion(request, REGIMES_TVA["CA3T"])


@login_required
def tva_gestion_ca12(request):
    return _page_gestion(request, REGIMES_TVA["CA12"])


# -------------------------
# CELLULE MODIFIABLE : UN SEUL POINT D'ENTRÉE POUR TOUTE LA TVA
# -------------------------

# Responsable de la déclaration : 0 à 2 lettres, en majuscules. Le champ en base
# accepte 3 caractères : une ancienne valeur de 3 lettres reste affichée telle
# quelle et peut être remplacée.
RESPONSABLE = Texte(
    "responsable_declaration",
    longueur_max=2,
    majuscules=True,
    permis=r"[A-Z]*",
    message_permis="Responsable : lettres uniquement (ex. JB).",
    message_longueur="Responsable : 2 lettres maximum (ex. JB).",
)

# Commentaire CA12 (ancien libellé « Si >1000€ ») : 500 caractères à la saisie.
# Un ancien commentaire plus long reste affiché en entier et peut être remplacé.
COMMENTAIRE_CA12 = Texte(
    "commentaire_tva_plus_1000",
    longueur_max=500,
    message_longueur="Commentaire : 500 caractères maximum.",
)


def _colonnes_cellules(regime):
    colonnes = cellules_modifiables(regime.periodes)
    colonnes["responsable"] = ("responsable", {"texte": RESPONSABLE})
    return colonnes


# Colonnes modifiables, par régime (type du TVAModule) :
#   {colonne: (libellé pour l'audit, {champ: description})}.
# Un régime absent d'ici (Franchise, Exonérés) est refusé.
CELLULES_TVA = {code: _colonnes_cellules(regime) for code, regime in REGIMES_TVA.items()}
CELLULES_TVA["CA12"].update({
    # Montant seul : ni pastille, ni initiales. Un 0 enregistré = pas de valeur.
    "n_1": ("TVA N-1", {"montant": Montant("tva_n_1", zero_vide=True)}),
    "commentaire": ("commentaire", {"texte": COMMENTAIRE_CA12}),
})

# Valeurs calculées de la ligne, renvoyées après chaque enregistrement.
DEPENDANTS_TVA = {
    "CA12": _reponse_total_ca12,
}


@login_required
@require_POST
def tva_cellule(request):
    """Enregistre une cellule d'un tableau de gestion TVA (docs/theme.md § 6).

    JSON : {"ligne": id du TVAClientAnnee, "colonne": ex. "janvier", "t2",
    "acompte_1" ou "responsable", "champ": "montant" | "statut" | "texte",
    "valeur": …, "avant": valeur affichée}. Le régime est celui du module de
    l'inscription ; seules les colonnes déclarées dans CELLULES_TVA sont acceptées.
    Logique commune (conflit, création, initiales, audit) : dossiers/cellule.py.
    """
    try:
        verifier_cabinet(request.user)
        donnees = lire_donnees(request)
        tca = (TVAClientAnnee.objects.select_related("client", "module", "annee")
               .filter(pk=entier(donnees, "ligne")).first())
        if tca is None:
            raise CelluleRefusee("Client introuvable. Rechargez la page.", 404)
        regime = tca.module.type
        if regime not in CELLULES_TVA:
            raise CelluleRefusee(
                f"Saisie directe impossible pour ce régime de TVA ({tca.module.get_type_display()}).")
        if tca.module.annee_id != tca.annee_id:
            raise CelluleRefusee("Ce client n'est pas inscrit à ce module de TVA cette année.")
        verifier_client_modifiable(tca.client)

        libelle_colonne, description = description_declaree(
            CELLULES_TVA[regime], texte(donnees, "colonne"), texte(donnees, "champ"))

        reponse = enregistrer(
            request=request,
            donnees=donnees,
            description=description,
            modele=TVADeclaration,
            cles={"tva_client_annee": tca},
            client=tca.client,
            verrou=TVAClientAnnee.objects.filter(pk=tca.pk),
            libelle=f"TVA {regime} {tca.annee.annee}, {libelle_colonne}",
            dependants=DEPENDANTS_TVA.get(regime),
        )
        # Indicateurs de la page, mis à jour aussitôt (cellule.js, data-indicateur).
        reponse["indicateurs"] = indicateurs_tva(REGIMES_TVA[regime], tca.annee)
    except CelluleRefusee as erreur:
        return reponse_refus(erreur)
    return JsonResponse(reponse)


# -------------------------
# « VALIDER LES TÉLÉTRANSMISSIONS » : Télétransmis → Accepté
# -------------------------

def _valider_teletransmissions(annee_id, regime):
    """Toutes les périodes « Télétransmis » (VERT_CLAIR) des déclarations du
    régime passent à « Accepté » (VERT_FONCE), clients archivés compris."""
    annee = get_object_or_404(TVAAnnee, id=annee_id)
    champs = [p.statut for p in regime.periodes]
    for tca in TVAClientAnnee.objects.filter(annee=annee, module__type=regime.code):
        declaration = TVADeclaration.objects.filter(tva_client_annee=tca).first()
        if declaration:
            for champ in champs:
                if getattr(declaration, champ) == "VERT_CLAIR":
                    setattr(declaration, champ, "VERT_FONCE")
            declaration.save()


@login_required
@require_POST
def tva_valider_ca3m(request, annee_id):
    _valider_teletransmissions(annee_id, REGIMES_TVA["CA3M"])
    messages.success(request, "Toutes les télétransmissions CA3M ont été validées.")
    return redirect("tva_gestion_ca3m")


@login_required
@require_POST
def tva_valider_ca3t(request, annee_id):
    _valider_teletransmissions(annee_id, REGIMES_TVA["CA3T"])
    messages.success(request, "Toutes les télétransmissions CA3T ont été validées.")
    return redirect("tva_gestion_ca3t")


@login_required
@require_POST
def tva_valider_ca12(request, annee_id):
    _valider_teletransmissions(annee_id, REGIMES_TVA["CA12"])
    messages.success(request, "Toutes les télétransmissions CA12 ont été validées.")
    return redirect("tva_gestion_ca12")


# -------------------------
# FRANCHISE ET EXONÉRÉS : une seule page, purement informative
# -------------------------

# type du TVAModule, titre de la carte, complément du message « Aucun client … »,
# colonne « CA actuel »
LISTES_INFORMATIVES = (
    ("FR", "Franchise", "en franchise", True),
    ("EXO", "Exonérés", "exonéré", False),
)


def _euros_entiers(valeur):
    """Arrondi à l'euro le plus proche, 0,50 vers le haut (affichage seulement)."""
    if valeur is None:
        return ""
    return format_montant(int(valeur.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


@login_required
def tva_gestion_fr_exo(request):
    """Clients des modules Franchise et Exonérés d'une année (docs/theme.md § 7).

    Rien ne se saisit ici et ouvrir la page n'écrit rien.
    """
    annee_id = request.GET.get("annee", "")
    if annee_id.isdigit():
        annee = get_object_or_404(TVAAnnee, id=annee_id)
    else:
        annee = TVAAnnee.objects.order_by("-annee").first()

    listes = []
    if annee is not None:
        tcas = list(
            TVAClientAnnee.objects
            .filter(annee=annee, module__type__in=[code for code, *_ in LISTES_INFORMATIVES])
            .select_related("client", "module")
        )
        tcas.sort(key=lambda tca: (tca.client.nom.lower(), tca.pk))
        ids = [tca.client_id for tca in tcas]
        statuts = statuts_colonne([tca.client for tca in tcas])
        # CA actuel : celui du dernier suivi du client (dossiers/statut_suivi.py).
        ca_actuels = {
            client_id: suivi.ca_actuel
            for client_id, suivi in derniers_suivis(ids, champs=("ca_actuel",)).items()
        }
        for code, titre, qualificatif, avec_ca in LISTES_INFORMATIVES:
            lignes = [
                {
                    "client": tca.client,
                    "statut_suivi": statuts[tca.client_id],
                    "ca": _euros_entiers(ca_actuels.get(tca.client_id)),
                    "tri_ca": valeur_tri(_euros_entiers(ca_actuels.get(tca.client_id)), TRI_NOMBRE),
                    "recherche": f"{tca.client.nom} {tca.client.numero or ''}",
                }
                for tca in tcas if tca.module.type == code
            ]
            # Clients archivés : tableau à part sous chaque carte (4.5b) ;
            # le titre de la carte ne compte que les actifs.
            actives, archives = separer_archives(lignes)
            listes.append({
                "id": f"tableau-{code.lower()}",
                "titre": titre,
                "avec_ca": avec_ca,
                "vide": f"Aucun client {qualificatif} pour {annee.annee}.",
                "lignes": actives,
                "archives": archives,
            })

    return render(request, "tva/gestion/franchise_exoneres.html", {
        "annee": annee,
        "annees": TVAAnnee.objects.all().order_by("-annee"),
        "listes": listes,
    })
