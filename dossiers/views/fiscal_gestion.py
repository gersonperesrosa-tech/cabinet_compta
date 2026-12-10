"""Fiscalité et URSSAF : pages de gestion par périodes et saisie dans le tableau.

Sur le modèle de la TVA (tva_gestion.py) : un module est décrit une fois dans
GESTIONS_FISCALES (déclaration, périodes, indicateur, textes), la page est
construite par page_gestion_fiscale et affichée par fiscal/gestion/periodes.html.
Ce qui est commun avec la TVA : dossiers/gestion_periodes.py et les gabarits
gestion/_*.html.

Saisie : un seul point d'entrée pour toute la fiscalité, fiscal_cellule
(docs/theme.md § 6). Une ligne du tableau = un ClientModuleFiscal. Les lignes
d'un détail déplié (véhicules de la TVS) passent par le même point d'entrée,
avec "sous_ligne" = id de la ligne du détail.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Callable, Optional

from django.contrib.auth.decorators import login_required
from django.http import HttpResponsePermanentRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers import tva_statuts
from dossiers.cellule import (
    MESSAGE_LIGNE_DISPARUE,
    CelluleRefusee,
    Date,
    Montant,
    MontantTexte,
    Texte,
    date_brute,
    format_date,
    montant_chiffre,
    apparence_montant_texte,
    depasse_seuil,
    format_montant,
    message_seuil,
    montant_brut,
    somme_montants_texte,
    description_declaree,
    enregistrer,
    entier,
    lire_donnees,
    reponse_refus,
    texte,
    verifier_cabinet,
    verifier_client_modifiable,
)
from dossiers.gestion_periodes import (
    TRI_DATE,
    TRI_NOMBRE,
    TRI_TEXTE,
    ajouter_tri,
    bouton_masquer_traitees,
    cellules_modifiables,
    cellules_periodes,
    cle_alphabetique,
    colonnes_periodes,
    index_mois_echu,
    index_mois_en_cours,
    index_trimestre_echu,
    index_trimestre_en_cours,
    indicateurs_periodes,
    Periode,
    periodes_mensuelles,
    periodes_trimestrielles,
    separer_archives,
    statut_pastille,
)
from dossiers.statut_suivi import statuts_colonne

from ..models import (
    AnneeFiscale,
    CFEDeclaration,
    ClientModuleFiscal,
    CVAEDeclaration,
    DESDEBDeclaration,
    DividendesDeclaration,
    ISDeclaration,
    SeuilFiscal,
    TVSDeclaration,
    TVSVehicule,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
)


# -------------------------
# MODULES
# -------------------------

@dataclass(frozen=True)
class GestionFiscale:
    module: str                  # nom du ModuleFiscal (« URSSAF Mensuel »)
    titre: str                   # titre de la page
    surtitre: str                # « Fiscal · URSSAF »
    libelle_clients: str         # premier indicateur (« Clients URSSAF »)
    inscrits: str                # « à l'URSSAF mensuelle » (tableau vide)
    modele: type                 # déclaration, liée au ClientModuleFiscal par client_module
    periodes: list
    url_gestion: str
    periode_courante: Callable   # (année, aujourd'hui) → index mis en avant, ou None
    # (année, aujourd'hui) → index des indicateurs, ou None ; None au lieu
    # d'une fonction : pas d'indicateurs sur la page (TVS, DES/DEB, Dividendes).
    periode_indicateur: Optional[Callable]
    note_indicateur: str         # sous les chiffres (« Dernier mois échu »)
    aucun_indicateur: str        # quand aucune période (« Aucun mois échu »)
    # Montants enregistrés en texte (IS, CFE, CVAE) : MontantTexte, colonne
    # Total calculée (somme des montants chiffrés des périodes, jamais enregistrée).
    montant_texte: bool = False
    total: Optional[tuple] = None        # (en-tête, texte au survol) de la colonne Total
    avant: tuple = ()                    # ColonneEnPlus avant les périodes
    apres: tuple = ()                    # ColonneEnPlus après le Total
    masquer: Optional[dict] = None       # bouton « Masquer… » (filtres.js), voir CFE
    # Bouton « Masquer les déclarations traitées » sur la période des indicateurs (4.3d).
    masquer_traitees: bool = False
    # (année, aujourd'hui) → index de la colonne vers laquelle le tableau défile
    # à l'ouverture (data-defiler, 4.3d), ou None.
    periode_defilement: Optional[Callable] = None
    # Périodes en texte + pastille (DES/DEB : référence du mois).
    texte_periodes: bool = False
    # Total enregistré (saisi à la main) au lieu d'un total calculé : sert au
    # calcul des colonnes N-1 (TVS : total_tvs).
    total_champ: str = ""
    seuil: bool = True                   # marque de seuil sur N-1 / N-2 (SeuilFiscal)
    detail: Optional["DetailFiscal"] = None  # lignes dépliées sous le client (TVS)


@dataclass(frozen=True)
class ColonneEnPlus:
    """Colonne d'une page fiscale en dehors des périodes.

    sorte : "cloture" (date de clôture du client, lecture seule),
            "precedente" (N-1, N-2 : valeur saisie, sinon Total de la même
            déclaration du client il y a `recul` ans ; marque de seuil),
            "texte" (texte sur une ligne), "texte_statut" (texte + pastille),
            "montant" (euros entiers ; zero_vide, vide_en_base : voir
            cellule.Montant), "montant_texte" (montant enregistré en texte),
            "montant_statut" (montant en texte + pastille ; total=True :
            colonne Total saisie, style .col-total), "date", "date_statut"
            (date + pastille), "vehicules" (résumé du détail + bouton Détail).
    """
    sorte: str
    cle: str
    court: str
    titre: str
    largeur: int
    champ: str = ""
    statut: str = ""
    recul: int = 1
    longueur: int = 255
    indication: str = ""
    zero_vide: bool = False
    vide_en_base: Optional[Decimal] = None
    total: bool = False


@dataclass(frozen=True)
class DetailFiscal:
    """Lignes dépliées sous le client (TVS : un véhicule par ligne).

    modele : la ligne du détail, liée à l'inscription par `lien` ;
    colonnes : ColonneEnPlus (texte, date, montant_texte) ;
    nom : « véhicule » (audit, boutons).
    """
    modele: type
    lien: str
    colonnes: tuple
    nom: str


# Commentaires IS et CFE (champ commentaire_plus_3000) : 500 caractères à la
# saisie ; un commentaire existant plus long reste lisible et remplaçable.
COMMENTAIRE_FISCAL = dict(longueur=500, indication="Commentaire : double-clic ou Entrée pour modifier")


def _periode(cle, court, titre, de, montant, statut):
    """Acompte ou solde : montant (texte) + pastille, sans initiales."""
    return Periode(cle, court, titre, court.lower(), de, court, montant, statut, None)


PERIODES_IS = [
    *[_periode(f"acompte_{n}", f"Acompte {n}", f"Acompte {n} d'IS", f"de l'acompte {n}",
               f"acompte_{n}", f"statut_acompte_{n}") for n in range(1, 5)],
    _periode("solde", "Solde", "Solde d'IS", "du solde", "solde", "statut_solde"),
]
PERIODES_CFE = [
    _periode("acompte", "Acompte", "Acompte de CFE", "de l'acompte", "acompte_cfe", "statut_acompte"),
    _periode("solde", "Solde", "Solde de CFE", "du solde", "solde_cfe", "statut_solde"),
]
PERIODES_CVAE = [
    _periode("acompte_1", "Acompte 1", "Acompte 1 de CVAE", "de l'acompte 1", "acompte_cvae", "statut_acompte_cvae"),
    _periode("acompte_2", "Acompte 2", "Acompte 2 de CVAE", "de l'acompte 2", "acompte2_cvae", "statut_acompte2_cvae"),
    _periode("solde", "Solde", "Solde de CVAE", "du solde", "solde_cvae", "statut_solde_cvae"),
]


# Indicateurs : prochaine échéance, mois en cours compris (clôture au 31/12).
# Année passée : le solde ; année future : la première échéance.

def prochaine_echeance_is(annee, aujourd_hui):
    """Index : janvier-mars → acompte 1 … octobre-décembre → acompte 4 ; année passée → solde."""
    if annee < aujourd_hui.year:
        return 4
    if annee > aujourd_hui.year:
        return 0
    return (aujourd_hui.month - 1) // 3


def prochaine_echeance_cfe(annee, aujourd_hui):
    """Index : janvier-juin → acompte ; juillet-décembre et année passée → solde."""
    if annee < aujourd_hui.year:
        return 1
    if annee > aujourd_hui.year:
        return 0
    return 0 if aujourd_hui.month <= 6 else 1


def prochaine_echeance_cvae(annee, aujourd_hui):
    """Index : janvier-juin → acompte 1 ; juillet-septembre → acompte 2 ;
    octobre-décembre et année passée → solde."""
    if annee < aujourd_hui.year:
        return 2
    if annee > aujourd_hui.year:
        return 0
    if aujourd_hui.month <= 6:
        return 0
    return 1 if aujourd_hui.month <= 9 else 2


def aucune_periode(annee, aujourd_hui):
    return None


# Un module de plus (IS, CFE…) = une entrée de plus ici.
GESTIONS_FISCALES = {
    "URSSAF Mensuel": GestionFiscale(
        module="URSSAF Mensuel", titre="URSSAF mensuelle", surtitre="Fiscal · URSSAF",
        libelle_clients="Clients URSSAF", inscrits="à l'URSSAF mensuelle",
        modele=URSSAFMensuelle,
        periodes=periodes_mensuelles("urssaf_{}", "statut_urssaf_{}"),
        url_gestion="urssaf_mensuel_gestion",
        periode_courante=index_mois_en_cours, periode_indicateur=index_mois_echu,
        note_indicateur="Dernier mois échu", aucun_indicateur="Aucun mois échu",
        masquer_traitees=True, periode_defilement=index_mois_echu,
    ),
    "URSSAF Trimestriel": GestionFiscale(
        module="URSSAF Trimestriel", titre="URSSAF trimestrielle", surtitre="Fiscal · URSSAF",
        libelle_clients="Clients URSSAF", inscrits="à l'URSSAF trimestrielle",
        modele=URSSAFTrimestrielle,
        periodes=periodes_trimestrielles("urssaf_{}tri", "statut_urssaf_{}tri"),
        url_gestion="urssaf_trimestriel_gestion",
        periode_courante=index_trimestre_en_cours, periode_indicateur=index_trimestre_echu,
        note_indicateur="Dernier trimestre échu", aucun_indicateur="Aucun trimestre échu",
        masquer_traitees=True, periode_defilement=index_trimestre_echu,
    ),
    "IS": GestionFiscale(
        module="IS", titre="Impôt sur les sociétés (IS)", surtitre="Fiscal",
        libelle_clients="Clients IS", inscrits="à l'IS",
        modele=ISDeclaration, periodes=PERIODES_IS, url_gestion="is_gestion",
        periode_courante=aucune_periode, periode_indicateur=prochaine_echeance_is,
        note_indicateur="Prochaine échéance", aucun_indicateur="",
        masquer_traitees=True,
        montant_texte=True,
        total=("Total", "Acomptes 1 à 4 + solde (montants chiffrés)"),
        avant=(
            ColonneEnPlus("cloture", "cloture", "Clôture", "Date de clôture du client", 90),
            ColonneEnPlus("precedente", "n_2", "IS N‑2", "IS de l'année N-2 : valeur saisie, sinon total IS de N-2",
                          120, champ="is_n_2", recul=2),
            ColonneEnPlus("precedente", "n_1", "IS N‑1", "IS de l'année N-1 : valeur saisie, sinon total IS de N-1",
                          120, champ="is_n_1"),
        ),
        apres=(
            ColonneEnPlus("texte", "commentaire", "Commentaire", "Commentaire", 240,
                          champ="commentaire_plus_3000", **COMMENTAIRE_FISCAL),
        ),
    ),
    "CFE": GestionFiscale(
        module="CFE", titre="Cotisation foncière des entreprises (CFE)", surtitre="Fiscal",
        libelle_clients="Clients CFE", inscrits="à la CFE",
        modele=CFEDeclaration, periodes=PERIODES_CFE, url_gestion="cfe_gestion",
        periode_courante=aucune_periode, periode_indicateur=prochaine_echeance_cfe,
        note_indicateur="Prochaine échéance", aucun_indicateur="",
        montant_texte=True,
        total=("Total", "Acompte + solde (montants chiffrés)"),
        avant=(
            ColonneEnPlus("precedente", "n_1", "CFE N‑1", "CFE de l'année N-1 : valeur saisie, sinon total CFE de N-1",
                          120, champ="cfe_n_1"),
        ),
        apres=(
            ColonneEnPlus("texte", "mode_paiement", "Mode de paiement", "Mode de paiement", 150,
                          champ="mode_paiement", longueur=100,
                          indication="Mode de paiement : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte", "degrevement", "Dégrèvement", "Dégrèvement", 150,
                          champ="degrevement", indication="Dégrèvement : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte_statut", "1447c", "1447C", "Formulaire 1447C", 170,
                          champ="formulaire_1447c", statut="statut_1447c",
                          indication="1447C : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte", "commentaire", "Commentaire", "Commentaire", 240,
                          champ="commentaire_plus_3000", **COMMENTAIRE_FISCAL),
        ),
        # Solde « Accepté » ou « Non concerné » (archivés : tableau à part, 4.5b).
        masquer={"colonne": "solde", "valeurs": "VERT_FONCE NA",
                 "libelle": "Masquer les CFE acceptées", "libelle_actif": "Afficher toutes les CFE"},
    ),
    "CVAE": GestionFiscale(
        module="CVAE", titre="Cotisation sur la valeur ajoutée (CVAE)", surtitre="Fiscal",
        libelle_clients="Clients CVAE", inscrits="à la CVAE",
        modele=CVAEDeclaration, periodes=PERIODES_CVAE, url_gestion="cvae_gestion",
        periode_courante=aucune_periode, periode_indicateur=prochaine_echeance_cvae,
        note_indicateur="Prochaine échéance", aucun_indicateur="",
        masquer_traitees=True,
        montant_texte=True,
        total=("Total", "Acompte 1 + acompte 2 + solde (montants chiffrés)"),
        avant=(
            ColonneEnPlus("precedente", "n_1", "CVAE N‑1", "CVAE de l'année N-1 : valeur saisie, sinon total CVAE de N-1",
                          120, champ="cvae_n_1"),
        ),
    ),
    # TVS, DES/DEB, Dividendes (4.3c) : peu de clients, pas d'indicateurs.
    "TVS": GestionFiscale(
        module="TVS", titre="Taxe sur les véhicules de société (TVS)", surtitre="Fiscal",
        libelle_clients="Clients TVS", inscrits="à la TVS",
        modele=TVSDeclaration, periodes=[], url_gestion="tvs_gestion",
        periode_courante=aucune_periode, periode_indicateur=None,
        note_indicateur="", aucun_indicateur="",
        total_champ="total_tvs", seuil=False,
        avant=(
            ColonneEnPlus("precedente", "n_1", "TVS N‑1", "TVS de l'année N-1 : valeur saisie, sinon total TVS de N-1",
                          120, champ="tvs_n_1"),
            ColonneEnPlus("vehicules", "vehicules", "Véhicules", "Véhicules : nombre et immatriculations", 240),
            ColonneEnPlus("texte", "formulaire", "Formulaire", "Formulaire", 160, champ="formulaire",
                          indication="Formulaire : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("montant_statut", "total", "Total TVS", "Total TVS (saisi) et statut de la déclaration",
                          150, champ="total_tvs", statut="statut_tvs", total=True),
        ),
        detail=DetailFiscal(
            modele=TVSVehicule, lien="declaration__client_module", nom="véhicule",
            colonnes=(
                ColonneEnPlus("texte", "marque", "Marque", "Marque", 120, champ="marque",
                              indication="Marque : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("texte", "modele", "Modèle", "Modèle", 120, champ="modele",
                              indication="Modèle : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("texte", "immatriculation", "Immatriculation", "Immatriculation", 110,
                              champ="immatriculation", longueur=50,
                              indication="Immatriculation : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("date", "date_achat", "Date d'achat", "Date d'achat", 100, champ="date_achat",
                              indication="Date d'achat (jj/mm/aaaa) : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("date", "date_cession", "Date de cession", "Date de cession", 105,
                              champ="date_cession",
                              indication="Date de cession (jj/mm/aaaa) : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("texte", "puissance", "Puissance fiscale", "Puissance fiscale", 125,
                              champ="puissance_fiscale", longueur=50,
                              indication="Puissance fiscale : double-clic ou Entrée pour modifier"),
                ColonneEnPlus("montant_texte", "montant", "Montant", "Montant de TVS du véhicule", 100,
                              champ="montant_tvs"),
                ColonneEnPlus("texte", "commentaire", "Commentaire", "Commentaire", 180,
                              champ="commentaire", **COMMENTAIRE_FISCAL),
            ),
        ),
    ),
    "DESDEB": GestionFiscale(
        module="DESDEB", titre="DES / DEB", surtitre="Fiscal",
        libelle_clients="Clients DES/DEB", inscrits="aux DES/DEB",
        modele=DESDEBDeclaration, periodes=periodes_mensuelles("ref_{}", "statut_{}"),
        url_gestion="desdeb_gestion",
        periode_courante=index_mois_en_cours, periode_indicateur=None,
        note_indicateur="", aucun_indicateur="",
        texte_periodes=True, periode_defilement=index_mois_echu,
        avant=(
            ColonneEnPlus("texte", "responsable", "Responsable", "Responsable", 140, champ="responsable",
                          indication="Responsable : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte", "retour_client", "Retour client", "Retour client", 180, champ="retour_client",
                          indication="Retour client : double-clic ou Entrée pour modifier"),
        ),
    ),
    "Dividendes": GestionFiscale(
        module="Dividendes", titre="Dividendes", surtitre="Fiscal",
        libelle_clients="Clients dividendes", inscrits="aux dividendes",
        modele=DividendesDeclaration, periodes=[], url_gestion="dividendes_gestion",
        periode_courante=aucune_periode, periode_indicateur=None,
        note_indicateur="", aucun_indicateur="",
        avant=(
            ColonneEnPlus("texte", "nom", "Nom", "Nom", 180, champ="nom",
                          indication="Nom : double-clic ou Entrée pour modifier"),
            # 0 est la valeur par défaut du champ (jamais vide en base) : 0 = vide.
            ColonneEnPlus("montant", "montant", "Montant", "Montant des dividendes (euros entiers)", 120,
                          champ="montant", zero_vide=True, vide_en_base=Decimal(0)),
            ColonneEnPlus("date", "date_paiement", "Date de paiement", "Date de paiement", 120,
                          champ="date_paiement",
                          indication="Date de paiement (jj/mm/aaaa) : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte", "annee", "Année", "Année de versement", 80, champ="annee_versement",
                          longueur=10, indication="Année : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("date_statut", "2777d", "2777D", "Formulaire 2777D : date et statut", 140,
                          champ="date_2777d", statut="statut_2777d",
                          indication="2777D (jj/mm/aaaa) : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("date_statut", "2561", "2561", "Formulaire 2561 : date et statut", 140,
                          champ="date_2561", statut="statut_2561",
                          indication="2561 (jj/mm/aaaa) : double-clic ou Entrée pour modifier"),
            ColonneEnPlus("texte", "commentaire", "Commentaire", "Commentaire", 240,
                          champ="commentaires", **COMMENTAIRE_FISCAL),
        ),
    ),
}

# Périodes en texte (DES/DEB) : largeur d'une colonne de mois.
LARGEUR_TEXTE_PERIODE = 130


# -------------------------
# MONTANTS EN TEXTE : TOTAL, N-1 ET N-2, SEUIL
# -------------------------

def total_declaration(gestion, decl):
    """Total calculé (Decimal) : somme des montants chiffrés des périodes ;
    None sans déclaration ou sans aucun montant chiffré. Jamais enregistré."""
    if decl is None:
        return None
    if gestion.total_champ:
        return montant_chiffre(getattr(decl, gestion.total_champ))
    return somme_montants_texte(getattr(decl, p.montant) for p in gestion.periodes)


def total_affiche(gestion, decl):
    return format_montant(total_declaration(gestion, decl))


def _reponse_total(gestion):
    def dependants(decl):
        total = total_declaration(gestion, decl)
        return {"total": {"valeur": montant_brut(total), "affichage": format_montant(total)}}
    return dependants


def seuil_fiscal(module):
    """Seuil N_1 du module (SeuilFiscal), ou None s'il n'y en a pas en base."""
    seuil = SeuilFiscal.objects.filter(module=module, code="N_1").first()
    return seuil.valeur if seuil else None


def totaux_annees_precedentes(gestion, annee, cms):
    """{recul: {client_id: total}} pour les colonnes N-1, N-2 de la page.

    Total = celui de la même déclaration (même module) du client, l'année
    de la page moins `recul` ; client absent = rien à afficher."""
    reculs = {c.recul for c in gestion.avant + gestion.apres if c.sorte == "precedente"}
    clients = [cm.client_id for cm in cms]
    totaux = {}
    for recul in reculs:
        totaux[recul] = {}
        declarations = (
            gestion.modele.objects
            .filter(client_module__client_id__in=clients, client_module__module__nom=gestion.module,
                    client_module__annee__annee=annee.annee - recul)
            .select_related("client_module")
        )
        for decl in declarations:
            totaux[recul][decl.client_module.client_id] = total_declaration(gestion, decl)
    return totaux


def _cellule_precedente(colonne, decl, client, totaux, seuil, annee):
    """N-1 / N-2 : la valeur saisie si elle n'est pas vide (« 0 » compris),
    sinon le Total calculé de l'année concernée, en gris."""
    enregistree = ((getattr(decl, colonne.champ) or "") if decl else "")
    calcul = totaux.get(colonne.recul, {}).get(client.pk)
    apparence = apparence_montant_texte(enregistree, seuil)
    calcule = enregistree.strip() == "" and calcul is not None
    cellule = {
        "type": "montant_texte", "cle": colonne.cle, "largeur": colonne.largeur,
        "valeur": enregistree,
        "calcul": format_montant(calcul),
        "calcul_seuil": depasse_seuil(calcul, seuil),
        "titre_calcul": f"Calculé : total {colonne.court.split()[0]} {annee.annee - colonne.recul}"
                        if calcul is not None else "",
        "titre": f"{colonne.court} : double-clic ou Entrée pour saisir une autre valeur",
        "titre_valeur": apparence["titre"],
        "message_seuil": message_seuil(seuil) if seuil is not None else "",
        "a_calcul": True,
    }
    if calcule:
        cellule.update(montant=cellule["calcul"], calcule=True, libre=False, seuil=cellule["calcul_seuil"])
    else:
        cellule.update(montant=apparence["affichage"], calcule=False, libre=apparence["libre"],
                       seuil=apparence["seuil"])
    cellule["titre_affiche"] = (cellule["titre_calcul"] if calcule
                                else apparence["titre"] or cellule["titre"])
    return cellule


def _valeur(decl, champ):
    return getattr(decl, champ) if decl is not None else None


def _pastille(colonne, decl):
    statut = tva_statuts.normaliser(_valeur(decl, colonne.statut))
    return {"statut": statut, "classe": tva_statuts.classe(statut),
            "libelle": tva_statuts.libelle(statut), "de": f"du {colonne.court}"}


def _cellule_montant_texte(colonne, valeur):
    """Montant enregistré en texte, sans calcul ni seuil (montant d'un véhicule)."""
    apparence = apparence_montant_texte(valeur)
    titre = f"{colonne.court} : double-clic ou Entrée pour modifier"
    return {
        "type": "montant_texte", "cle": colonne.cle, "largeur": colonne.largeur,
        "valeur": valeur or "", "calcul": "", "calcul_seuil": False, "titre_calcul": "",
        "titre": titre, "titre_valeur": apparence["titre"], "message_seuil": "",
        "montant": apparence["affichage"], "calcule": False, "libre": apparence["libre"],
        "seuil": False, "titre_affiche": apparence["titre"] or titre,
    }


def resume_vehicules(vehicules):
    """Colonne « Véhicules » de la TVS : {"valeur", "affichage", "titre"}.
    « 2 véhicules · AB-123-CD, EF-456-GH » ; liste complète au survol."""
    if not vehicules:
        return {"valeur": "0", "affichage": "Aucun véhicule", "titre": "Aucun véhicule"}
    immatriculations = ", ".join(v.immatriculation or "sans immatriculation" for v in vehicules)
    nombre = f"{len(vehicules)} véhicule{'s' if len(vehicules) > 1 else ''}"
    return {"valeur": str(len(vehicules)), "affichage": f"{nombre} · {immatriculations}",
            "titre": f"{nombre} : {immatriculations}"}


def _cellule_en_plus(colonne, decl, client, totaux, seuil, annee, sous_lignes=()):
    if colonne.sorte == "cloture":
        return {"type": "info", "largeur": colonne.largeur, "valeur": client.date_cloture or ""}
    if colonne.sorte == "precedente":
        return _cellule_precedente(colonne, decl, client, totaux, seuil, annee)
    if colonne.sorte == "vehicules":
        return {"type": "vehicules", "cle": colonne.cle, "largeur": colonne.largeur,
                "nombre": len(sous_lignes), **resume_vehicules(sous_lignes)}
    if colonne.sorte == "montant_texte":
        return _cellule_montant_texte(colonne, _valeur(decl, colonne.champ))
    if colonne.sorte == "montant":
        valeur = _valeur(decl, colonne.champ)
        if colonne.zero_vide and valeur is not None and Decimal(valeur) == 0:
            valeur = None
        return {"type": "montant", "cle": colonne.cle, "largeur": colonne.largeur,
                "montant": format_montant(valeur), "montant_brut": montant_brut(valeur),
                "calcul": "", "titre_calcul": "", "calcule": False,
                "titre": f"{colonne.court} : double-clic ou Entrée pour modifier"}
    if colonne.sorte in ("date", "date_statut"):
        valeur = _valeur(decl, colonne.champ)
        cellule = {"type": colonne.sorte, "cle": colonne.cle, "largeur": colonne.largeur,
                   "valeur": date_brute(valeur), "affichage": format_date(valeur),
                   "indication": colonne.indication}
        if colonne.sorte == "date_statut":
            cellule.update(_pastille(colonne, decl))
        return cellule
    if colonne.sorte == "montant_statut":
        valeur = _valeur(decl, colonne.champ)
        apparence = apparence_montant_texte(valeur)
        return {"type": "periode", "cle": colonne.cle, "largeur": colonne.largeur, "total": colonne.total,
                "montant": apparence["affichage"], "montant_brut": valeur or "", "texte": True,
                "libre": apparence["libre"], "titre_valeur": apparence["titre"],
                "initiales": None, "courant": False, **_pastille(colonne, decl)}
    cellule = {"type": "texte", "cle": colonne.cle, "largeur": colonne.largeur,
               "valeur": (getattr(decl, colonne.champ) or "") if decl else "",
               "indication": colonne.indication}
    if colonne.sorte == "texte_statut":
        statut = tva_statuts.normaliser(getattr(decl, colonne.statut) if decl else None)
        cellule.update(type="texte_statut", statut=statut, classe=tva_statuts.classe(statut),
                       libelle=tva_statuts.libelle(statut), de=f"du {colonne.court}")
    return cellule


# Sorte de tri d'une colonne en plus (4.3d, static/js/tri.js).
TRI_COLONNE = {
    "precedente": TRI_NOMBRE, "montant": TRI_NOMBRE, "montant_texte": TRI_NOMBRE,
    "montant_statut": TRI_NOMBRE, "vehicules": TRI_NOMBRE,
    "cloture": TRI_DATE, "date": TRI_DATE, "date_statut": TRI_DATE,
    "texte": TRI_TEXTE, "texte_statut": TRI_TEXTE,
}


def _entete(c, tri=True):
    """En-tête d'une colonne en plus. tri=False : colonne non triable (détail TVS)."""
    classe = "num" if c.sorte in ("precedente", "montant", "montant_texte", "montant_statut") else ""
    if c.total:
        classe += " col-total"
    sorte_tri = TRI_COLONNE[c.sorte] if tri else None
    if c.sorte == "vehicules":
        # Colonne souple (largeur minimum) : prend la place restante, pour que
        # les colonnes fixes gardent leur largeur quand le tableau est étroit.
        return {"court": c.court, "titre": c.titre, "largeur": None, "souple": c.largeur, "classe": "col-souple",
                "tri": sorte_tri}
    return {"court": c.court, "titre": c.titre, "largeur": c.largeur, "classe": classe, "tri": sorte_tri}


def _colonnes_page(gestion, colonnes_periodes_):
    """En-têtes : colonnes en plus, périodes, Total, colonnes en plus."""
    entete = _entete
    colonnes = [entete(c) for c in gestion.avant] + colonnes_periodes_
    if gestion.total:
        colonnes.append({"court": gestion.total[0], "titre": gestion.total[1], "classe": "num col-total", "largeur": 110,
                         "tri": TRI_NOMBRE})
    return colonnes + [entete(c) for c in gestion.apres]


def _cellules_page(gestion, cellules, decl, client, totaux, seuil, annee, sous_lignes=()):
    avant = [_cellule_en_plus(c, decl, client, totaux, seuil, annee, sous_lignes) for c in gestion.avant]
    apres = [_cellule_en_plus(c, decl, client, totaux, seuil, annee, sous_lignes) for c in gestion.apres]
    total = ([{"type": "total", "nom": "total", "largeur": 110, "affichage": total_affiche(gestion, decl)}]
             if gestion.total else [])
    return avant + cellules + total + apres


# -------------------------
# PAGE DE GESTION
# -------------------------

def annee_fiscale_demandee(request):
    """Année de ?annee=<id AnneeFiscale> (404 si inconnue) ; sans paramètre :
    l'année en cours, sinon la dernière année existante ; None s'il n'y en a aucune."""
    annee_id = request.GET.get("annee", "")
    if annee_id.isdigit():
        return get_object_or_404(AnneeFiscale, id=annee_id)
    return (AnneeFiscale.objects.filter(annee=timezone.localdate().year).first()
            or AnneeFiscale.objects.order_by("-annee").first())


def _inscriptions(gestion, annee):
    """Inscriptions au module pour l'année (clients archivés compris) et
    {id du ClientModuleFiscal: déclaration}."""
    cms = list(
        ClientModuleFiscal.objects.filter(annee=annee, module__nom=gestion.module)
        .select_related("client")
    )
    declarations = {
        decl.client_module_id: decl
        for decl in gestion.modele.objects.filter(client_module__in=cms)
    }
    return cms, declarations


def indicateurs_fiscaux(gestion, annee):
    """Indicateurs de la page du module pour l'année, relus en base : renvoyés
    par fiscal_cellule après un enregistrement. Même règle que l'affichage
    (indicateurs_periodes) ; la page, elle, réutilise ses lignes déjà chargées."""
    if gestion.periode_indicateur is None:
        return None
    cms, declarations = _inscriptions(gestion, annee)
    lignes = [{"client": cm.client, "declaration": declarations.get(cm.pk)} for cm in cms]
    index = gestion.periode_indicateur(annee.annee, timezone.localdate())
    return indicateurs_periodes(lignes, gestion.periodes, index)


def vers_gestion_fiscale(module, annee_id):
    """Ancienne adresse (avec année, ou page de saisie) → 301 vers la page
    de gestion du module, ?annee=<id AnneeFiscale>."""
    url = reverse(GESTIONS_FISCALES[module].url_gestion)
    return HttpResponsePermanentRedirect(f"{url}?annee={annee_id}")


def sous_lignes_par_inscription(gestion, cms):
    """{id du ClientModuleFiscal: [lignes du détail]} (TVS : véhicules, par
    ordre de création), en une requête ; {} sans détail."""
    if gestion.detail is None:
        return {}
    resultat = {}
    lien = gestion.detail.lien
    for ligne in (gestion.detail.modele.objects.filter(**{f"{lien}__in": cms})
                  .select_related("declaration").order_by("pk")):
        resultat.setdefault(ligne.declaration.client_module_id, []).append(ligne)
    return resultat


def _detail(gestion, cm, sous_lignes, ouvert):
    """Détail déplié sous le client (TVS) : une ligne de cellules par véhicule."""
    if gestion.detail is None:
        return None
    return {
        "ouvert": ouvert,
        "nom": gestion.detail.nom,
        "lignes": [
            {"id": ligne.pk, "nom": nom_sous_ligne(gestion.detail, ligne),
             "cellules": [_cellule_en_plus(c, ligne, cm.client, {}, None, cm.annee)
                          for c in gestion.detail.colonnes]}
            for ligne in sous_lignes
        ],
    }


def ancienne_saisie(module, cm_id):
    """Ancienne page de saisie → page de gestion de l'année de l'inscription
    (404 si l'inscription n'existe pas ou n'est pas à ce module)."""
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id, module__nom=module)
    return vers_gestion_fiscale(module, cm.annee_id)


def _bouton_masquer(gestion, annee, indicateur):
    """Bouton « Masquer… » de la page : celui du module (CFE), ou « Masquer les
    déclarations traitées » sur la période des indicateurs ; None sinon."""
    if gestion.masquer:
        return gestion.masquer
    if annee is not None and gestion.masquer_traitees:
        return bouton_masquer_traitees(gestion.periodes, indicateur)
    return None


def page_gestion_fiscale(request, gestion):
    """Page de gestion d'un module fiscal par périodes (docs/theme.md § 6 et § 7).

    Ouvrir la page n'écrit rien : la déclaration est créée au premier
    enregistrement d'une cellule (fiscal_cellule), ou au premier véhicule
    ajouté (TVS). ?detail=<id du ClientModuleFiscal> : détail ouvert (TVS,
    après un ajout ou une suppression).
    """
    annee = annee_fiscale_demandee(request)
    aujourd_hui = timezone.localdate()
    lignes = []
    courante = indicateur = defiler = None
    detail_ouvert = request.GET.get("detail", "")
    if annee is not None:
        courante = gestion.periode_courante(annee.annee, aujourd_hui)
        if gestion.periode_indicateur is not None:
            indicateur = gestion.periode_indicateur(annee.annee, aujourd_hui)
        if gestion.periode_defilement is not None:
            defiler = gestion.periode_defilement(annee.annee, aujourd_hui)

        # Clients archivés compris : tableau à part (4.5b), grisés, lecture seule.
        cms, declarations = _inscriptions(gestion, annee)
        statuts = statuts_colonne([cm.client for cm in cms])
        en_plus = bool(gestion.avant or gestion.apres or gestion.total)
        if en_plus:
            totaux = totaux_annees_precedentes(gestion, annee, cms)
            seuil = seuil_fiscal(gestion.module) if gestion.seuil else None
        sous_lignes = sous_lignes_par_inscription(gestion, cms)

        for cm in cms:
            client = cm.client
            decl = declarations.get(cm.pk)
            cellules = cellules_periodes(gestion.periodes, decl, courante, gestion.montant_texte,
                                         texte=gestion.texte_periodes)
            if gestion.texte_periodes:
                for c in cellules:
                    c["largeur"] = LARGEUR_TEXTE_PERIODE
            if en_plus:
                cellules = _cellules_page(gestion, cellules, decl, client, totaux, seuil, annee,
                                          sous_lignes.get(cm.pk, []))
            ajouter_tri(cellules)
            lignes.append({
                "cm": cm,
                "client": client,
                "declaration": decl,
                "statut_suivi": statuts[client.pk],
                "recherche": f"{client.nom} {client.numero or ''}",
                "cellules": cellules,
                "detail": _detail(gestion, cm, sous_lignes.get(cm.pk, []), str(cm.pk) == detail_ouvert),
            })
        # Tri alphabétique par nom de client (accents ignorés).
        lignes.sort(key=lambda l: (cle_alphabetique(l["client"].nom), l["cm"].pk))

    colonnes = colonnes_periodes(gestion.periodes, courante, defiler,
                                 tri=TRI_TEXTE if gestion.texte_periodes else TRI_NOMBRE)
    if gestion.texte_periodes:
        for c in colonnes:
            c.update(classe="", largeur=LARGEUR_TEXTE_PERIODE)
    if gestion.avant or gestion.apres or gestion.total:
        colonnes = _colonnes_page(gestion, colonnes)
    # Indicateurs : clients archivés exclus (indicateurs_periodes).
    indicateurs = (indicateurs_periodes(lignes, gestion.periodes, indicateur)
                   if gestion.periode_indicateur is not None else None)
    lignes, archives = separer_archives(lignes)
    return render(request, "fiscal/gestion/periodes.html", {
        "gestion": gestion,
        "annee": annee,
        "annees": AnneeFiscale.objects.all().order_by("-annee"),
        "lignes": lignes,
        "archives": archives,
        "colonnes": colonnes,
        "nb_colonnes": 3 + len(colonnes),
        "indicateurs": indicateurs,
        "colonnes_detail": [_entete(c, tri=False) for c in gestion.detail.colonnes] if gestion.detail else [],
        "masquer": _bouton_masquer(gestion, annee, indicateur),
        "pastilles": tva_statuts.PASTILLES,
        "url_cellule": reverse("fiscal_cellule"),
        "palette": "palette-statuts",
    })


# -------------------------
# CELLULE MODIFIABLE : UN SEUL POINT D'ENTRÉE POUR TOUTE LA FISCALITÉ
# -------------------------

# Colonnes modifiables, par module (nom du ModuleFiscal) :
#   {colonne: (libellé pour l'audit, {champ: description})}.
# Un module absent d'ici est refusé.
def _cellules_en_plus(gestion):
    """Colonnes modifiables hors périodes : N-1 / N-2 (montant texte, avec
    seuil), textes, texte + pastille (1447C)."""
    return _descriptions(gestion.avant + gestion.apres, gestion)


def _descriptions(colonnes, gestion):
    """{colonne: (libellé pour l'audit, {champ: description})} des colonnes en plus."""
    cellules = {}
    for c in colonnes:
        if c.sorte == "precedente":
            seuil = (lambda module=gestion.module: seuil_fiscal(module)) if gestion.seuil else None
            cellules[c.cle] = (c.court.replace("\u2011", "-"), {
                "montant": MontantTexte(c.champ, seuil=seuil),
            })
        elif c.sorte in ("texte", "texte_statut"):
            champs = {"texte": Texte(c.champ, longueur_max=c.longueur,
                                     message_longueur=f"{c.longueur} caractères maximum.")}
            if c.sorte == "texte_statut":
                champs["statut"] = statut_pastille(c.statut)
            cellules[c.cle] = (c.titre.lower() if c.sorte == "texte" else c.court, champs)
        elif c.sorte == "montant_texte":
            cellules[c.cle] = (c.court.lower(), {"montant": MontantTexte(c.champ, nom=None)})
        elif c.sorte == "montant":
            cellules[c.cle] = (c.court.lower(), {
                "montant": Montant(c.champ, nom=None, zero_vide=c.zero_vide, vide_en_base=c.vide_en_base)})
        elif c.sorte == "date":
            cellules[c.cle] = (c.court.lower(), {"date": Date(c.champ)})
        elif c.sorte == "date_statut":
            cellules[c.cle] = (c.court, {"date": Date(c.champ, nom="date"), "statut": statut_pastille(c.statut)})
        elif c.sorte == "montant_statut":
            cellules[c.cle] = (c.court, {"montant": MontantTexte(c.champ), "statut": statut_pastille(c.statut)})
    return cellules


CELLULES_FISCAL = {
    nom: {**cellules_modifiables(gestion.periodes, gestion.montant_texte, texte=gestion.texte_periodes),
          **_cellules_en_plus(gestion)}
    for nom, gestion in GESTIONS_FISCALES.items()
}

# Colonnes modifiables des lignes du détail (TVS : véhicules).
CELLULES_DETAIL = {
    nom: _descriptions(gestion.detail.colonnes, gestion)
    for nom, gestion in GESTIONS_FISCALES.items() if gestion.detail
}

# Valeurs calculées de la ligne, renvoyées après chaque enregistrement (Total).
DEPENDANTS_FISCAL = {
    nom: _reponse_total(gestion) for nom, gestion in GESTIONS_FISCALES.items() if gestion.total
}


@login_required
@require_POST
def fiscal_cellule(request):
    """Enregistre une cellule d'un tableau de gestion fiscal (docs/theme.md § 6).

    JSON : {"ligne": id du ClientModuleFiscal, "colonne": ex. "janvier", "t2",
    "champ": "montant" | "statut" | "texte" | "date", "valeur": …, "avant": valeur affichée}.
    Ligne d'un détail déplié (véhicule de la TVS) : "sous_ligne" = son id ;
    elle doit appartenir à l'inscription et n'est jamais recréée.
    Le module est celui de l'inscription ; seules les colonnes déclarées dans
    CELLULES_FISCAL sont acceptées. Logique commune (conflit, création, audit) :
    dossiers/cellule.py. Le contrôle des clients archivés est fait ici : le
    middleware ne lit pas le corps JSON.
    """
    try:
        verifier_cabinet(request.user)
        donnees = lire_donnees(request)
        cm = (ClientModuleFiscal.objects.select_related("client", "module", "annee")
              .filter(pk=entier(donnees, "ligne")).first())
        if cm is None:
            raise CelluleRefusee("Client introuvable. Rechargez la page.", 404)
        gestion = GESTIONS_FISCALES.get(cm.module.nom)
        if gestion is None:
            raise CelluleRefusee(f"Saisie directe impossible pour ce module ({cm.module.nom}).")
        verifier_client_modifiable(cm.client)

        if texte(donnees, "sous_ligne"):
            return JsonResponse(_enregistrer_sous_ligne(request, donnees, gestion, cm))

        libelle_colonne, description = description_declaree(
            CELLULES_FISCAL[gestion.module], texte(donnees, "colonne"), texte(donnees, "champ"))

        reponse = enregistrer(
            request=request,
            donnees=donnees,
            description=description,
            modele=gestion.modele,
            cles={"client_module": cm},
            client=cm.client,
            verrou=ClientModuleFiscal.objects.filter(pk=cm.pk),
            libelle=f"{gestion.module} {cm.annee.annee}, {libelle_colonne}",
            dependants=DEPENDANTS_FISCAL.get(gestion.module),
        )
        # Indicateurs de la page, mis à jour aussitôt (cellule.js, data-indicateur).
        if gestion.periode_indicateur is not None:
            reponse["indicateurs"] = indicateurs_fiscaux(gestion, cm.annee)
    except CelluleRefusee as erreur:
        return reponse_refus(erreur)
    return JsonResponse(reponse)


def nom_sous_ligne(detail, ligne):
    """« véhicule AB-123-CD » (audit) ; sans immatriculation : « véhicule n° 12 »."""
    return f"{detail.nom} {getattr(ligne, 'immatriculation', '') or f'n° {ligne.pk}'}"


def _enregistrer_sous_ligne(request, donnees, gestion, cm):
    """Cellule d'une ligne du détail (véhicule de la TVS). La ligne existe
    déjà (créée par son bouton « Ajouter ») : elle n'est jamais créée ici."""
    detail = gestion.detail
    if detail is None:
        raise CelluleRefusee("Requête illisible. Rechargez la page.")
    libelle_colonne, description = description_declaree(
        CELLULES_DETAIL[gestion.module], texte(donnees, "colonne"), texte(donnees, "champ"))
    cles = {"pk": entier(donnees, "sous_ligne"), detail.lien: cm}
    ligne = detail.modele.objects.filter(**cles).first()
    if ligne is None:
        raise CelluleRefusee(MESSAGE_LIGNE_DISPARUE, 404)

    def dependants(_):
        vehicules = sous_lignes_par_inscription(gestion, [cm]).get(cm.pk, [])
        return {"vehicules": resume_vehicules(vehicules)}

    return enregistrer(
        request=request,
        donnees=donnees,
        description=description,
        modele=detail.modele,
        cles=cles,
        client=cm.client,
        verrou=ClientModuleFiscal.objects.filter(pk=cm.pk),
        libelle=f"{gestion.module} {cm.annee.annee}, {nom_sous_ligne(detail, ligne)}, {libelle_colonne}",
        dependants=dependants,
        creer=False,
    )
