"""Pages de gestion par périodes : ce qui est commun à la TVA et à la fiscalité.

Une déclaration se découpe en périodes (mois, trimestres, acomptes), chacune
avec un montant, une pastille et, s'il y a lieu, les initiales de la dernière
saisie. Ce module décrit les périodes, choisit la période mise en avant et
celle des indicateurs, prépare les cellules et compte les indicateurs.

Utilisé par dossiers/views/tva_gestion.py (CA3M, CA3T, CA12) et
dossiers/views/fiscal_gestion.py (URSSAF). Affichage : gestion/_cellule.html,
gestion/_indicateurs.html, gestion/_legende.html, gestion/_palette.html
(docs/theme.md § 6 et § 7).
"""

import re
import unicodedata
from collections import namedtuple

from django.utils.text import capfirst

from dossiers import tva_statuts
from dossiers.cellule import (
    Montant,
    MontantTexte,
    Statut,
    Texte,
    apparence_montant_texte,
    format_montant,
    montant_brut,
)


# -------------------------
# PÉRIODES
# -------------------------

# Une période d'une déclaration (un mois, un trimestre, un acompte) :
#   cle        : nom de la colonne pour la cellule modifiable ;
#   court      : en-tête de colonne ;   titre : en-tête au survol ;
#   nom        : libellé de l'audit (« TVA CA3T 2026, T2, montant : … ») ;
#   de         : complément des libellés « Statut de janvier », « Montant du T2 » ;
#   etiquette  : nom dans les indicateurs (« Acceptées · Novembre ») ;
#   montant, statut : champs de la déclaration ;
#   initiales  : champ des initiales de la dernière saisie, ou None s'il n'y en a pas.
Periode = namedtuple("Periode", "cle court titre nom de etiquette montant statut initiales")

TITRES_TRIMESTRES = (
    "1er trimestre (janvier à mars)", "2e trimestre (avril à juin)",
    "3e trimestre (juillet à septembre)", "4e trimestre (octobre à décembre)",
)


def periodes_mensuelles(montant, statut, initiales=None):
    """Les 12 mois. Champs donnés en modèles, « {} » = suffixe du mois
    (ex. "tva_{}" → tva_janvier)."""
    return [
        Periode(cle, court, capfirst(nom), nom, f"de {nom}", capfirst(nom),
                montant.format(cle), statut.format(cle),
                initiales.format(cle) if initiales else None)
        for cle, court, nom in tva_statuts.MOIS
    ]


def periodes_trimestrielles(montant, statut, initiales=None):
    """T1 à T4. Champs donnés en modèles, « {} » = numéro du trimestre
    (ex. "ca3t_t{}" → ca3t_t1, "urssaf_{}tri" → urssaf_1tri)."""
    return [
        Periode(f"t{n}", f"T{n}", titre, f"T{n}", f"du T{n}", f"T{n}",
                montant.format(n), statut.format(n),
                initiales.format(n) if initiales else None)
        for n, titre in enumerate(TITRES_TRIMESTRES, start=1)
    ]


# -------------------------
# PÉRIODE MISE EN AVANT ET RÈGLES D'INDICATEUR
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


def dernier_trimestre_echu(annee, aujourd_hui):
    """Numéro (1 à 4) du dernier trimestre échu (son dernier mois est terminé), ou None.

    Année passée : T4. Année en cours : ex. le 04/12/2026, T3 ; aucun de
    janvier à mars. Année future : aucun.
    """
    if annee < aujourd_hui.year:
        return 4
    if annee == aujourd_hui.year:
        return (aujourd_hui.month - 1) // 3 or None
    return None


# Index (à partir de 0) dans la liste des périodes, ou None.

def index_mois_echu(annee, aujourd_hui):
    mois = dernier_mois_echu(annee, aujourd_hui)
    return mois - 1 if mois else None


def index_trimestre_echu(annee, aujourd_hui):
    trimestre = dernier_trimestre_echu(annee, aujourd_hui)
    return trimestre - 1 if trimestre else None


def index_mois_en_cours(annee, aujourd_hui):
    """Mois en cours, seulement pour l'année en cours."""
    return aujourd_hui.month - 1 if annee == aujourd_hui.year else None


def index_trimestre_en_cours(annee, aujourd_hui):
    """Trimestre en cours, seulement pour l'année en cours."""
    return (aujourd_hui.month - 1) // 3 if annee == aujourd_hui.year else None


# -------------------------
# CELLULES ET INDICATEURS
# -------------------------

def cle_alphabetique(nom):
    """Clé de tri alphabétique d'un nom : sans majuscules ni accents
    (« Ébénisterie » se range avec les E, pas après Z)."""
    decompose = unicodedata.normalize("NFKD", nom or "")
    return "".join(c for c in decompose if not unicodedata.combining(c)).casefold()


# Période en texte (DES/DEB : référence + pastille) : longueur à la saisie.
LONGUEUR_TEXTE_PERIODE = 255


def _cellule_texte_periode(p, decl, index, courante):
    """Période en texte + pastille (référence d'une DES/DEB)."""
    statut = tva_statuts.normaliser(getattr(decl, p.statut) if decl else None)
    return {
        "type": "texte_statut",
        "cle": p.cle,
        "de": p.de,
        "valeur": (getattr(decl, p.montant) or "") if decl else "",
        "indication": f"Référence {p.de} : double-clic ou Entrée pour modifier",
        "statut": statut,
        "classe": tva_statuts.classe(statut),
        "libelle": tva_statuts.libelle(statut),
        "courant": index == courante,
    }


def cellules_periodes(periodes, decl, courante, montant_texte=False, texte=False):
    """Une cellule par période : montant, pastille et, s'il y a lieu, initiales.

    decl : la déclaration, ou None si elle n'existe pas encore (rien n'est
    créé à l'affichage). courante : index de la période mise en avant, ou None.
    montant_texte : montants enregistrés en texte (IS, CFE, CVAE) :
    affichage par apparence_montant_texte, texte enregistré dans data-valeur.
    texte : la période est un texte + pastille (DES/DEB : référence), le champ
    « montant » de la période est alors ce texte.
    """
    cellules = []
    for index, p in enumerate(periodes):
        if texte:
            cellules.append(_cellule_texte_periode(p, decl, index, courante))
            continue
        montant = getattr(decl, p.montant) if decl else None
        statut = tva_statuts.normaliser(getattr(decl, p.statut) if decl else None)
        if p.initiales is None:
            initiales = None  # pas d'initiales pour cette déclaration
        else:
            initiales = (getattr(decl, p.initiales) or "") if decl else ""
        if montant_texte:
            apparence = apparence_montant_texte(montant)
            affichage = {
                "montant": apparence["affichage"],
                "montant_brut": montant or "",
                "texte": True,
                "libre": apparence["libre"],
                "titre_valeur": apparence["titre"],
            }
        else:
            affichage = {"montant": format_montant(montant), "montant_brut": montant_brut(montant)}
        cellules.append({
            "type": "periode",
            "cle": p.cle,
            "de": p.de,
            **affichage,
            "statut": statut,
            "classe": tva_statuts.classe(statut),
            "libelle": tva_statuts.libelle(statut),
            "initiales": initiales,
            "courant": index == courante,
        })
    return cellules


def statut_periode(decl, periode):
    return tva_statuts.normaliser(getattr(decl, periode.statut) if decl else None)


def indicateurs_periodes(lignes, periodes, index):
    """Les 4 indicateurs : clients, puis acceptées, attente client et à faire
    pour la période d'index donné (aucune si None).

    lignes : [{"client", "declaration", …}] ; clients archivés exclus.
    """
    actives = [l for l in lignes if not l["client"].archive]
    indicateurs = {"clients": len(actives)}
    if index is not None:
        periode = periodes[index]
        statuts = [statut_periode(l["declaration"], periode) for l in actives]
        indicateurs.update({
            "periode": periode.etiquette,
            "acceptees": sum(s in tva_statuts.ACCEPTE for s in statuts),
            "attente_client": sum(s in tva_statuts.ATTENTE_CLIENT for s in statuts),
            "a_faire": sum(s == tva_statuts.A_FAIRE for s in statuts),
        })
    return indicateurs


def separer_archives(lignes):
    """Lignes du tableau principal et lignes du tableau des clients archivés
    (4.5b, gestion/_archives.html), dans le même ordre que `lignes`.

    lignes : [{"client", …}]. Renvoie (actives, archives).
    """
    actives = [l for l in lignes if not l["client"].archive]
    archives = [l for l in lignes if l["client"].archive]
    return actives, archives


def colonnes_periodes(periodes, courante, defiler=None, tri=None):
    """En-têtes des colonnes de périodes. defiler : index de la colonne vers
    laquelle le tableau défile à l'ouverture (data-defiler), ou None.
    tri : sorte de tri des périodes (TRI_NOMBRE par défaut)."""
    return [
        {"court": p.court, "titre": p.titre, "classe": "num", "largeur": None, "courant": i == courante,
         "defiler": i == defiler, "tri": tri or TRI_NOMBRE}
        for i, p in enumerate(periodes)
    ]


# -------------------------
# TRI DES COLONNES (4.3d, docs/theme.md § 5 : static/js/tri.js)
# -------------------------

# Sorte de tri d'une colonne (attribut data-tri-type de l'en-tête).
TRI_NOMBRE, TRI_DATE, TRI_TEXTE, TRI_MOIS = "nombre", "date", "texte", "mois"

_NOMBRE = re.compile(r"^-?\d+(\.\d+)?$")
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{4}))?$")
_MOIS_AFFICHE = re.compile(r"^(\d{1,2})/(\d{4})$")


def valeur_tri(affichage, sorte):
    """Valeur de tri d'une case (attribut data-tri), tirée de ce qui est affiché.

    Même règle que static/js/tri.js (valeurDeTri), qui la recalcule après un
    enregistrement :
    - nombre : « 1 240 » → "1240", « 1 240,50 » → "1240.50" ; un texte libre
      (« N/A ») est gardé tel quel (trié après les nombres) ;
    - date : « 15/03/2026 » → "2026-03-15" ; « 31/12 » (date de clôture) → "12-31" ;
    - mois : « 10/2026 » (dernier mois du suivi comptable) → "2026-10" ; tout
      autre texte (« 062026 », « 11/26 ») est gardé tel quel (trié après les mois) ;
    - texte : le texte, espaces de début et de fin retirés.
    Vide → "" (toujours en dernier).
    """
    texte = str(affichage if affichage is not None else "").strip()
    if not texte:
        return ""
    if sorte == TRI_NOMBRE:
        nombre = re.sub(r"[\s\u00a0\u202f€]", "", texte).replace(",", ".")
        return nombre if _NOMBRE.match(nombre) else texte
    if sorte == TRI_MOIS:
        mois = _MOIS_AFFICHE.match(texte)
        return f"{mois.group(2)}-{int(mois.group(1)):02d}" if mois else texte
    if sorte == TRI_DATE:
        date = _DATE.match(texte)
        if date:
            jour, mois, annee = date.groups()
            return f"{annee}-{int(mois):02d}-{int(jour):02d}" if annee else f"{int(mois):02d}-{int(jour):02d}"
    return texte


# Sorte de tri et texte affiché, par type de cellule (gestion/_cellule.html).
_TRI_CELLULE = {
    "periode": (TRI_NOMBRE, "montant"),
    "montant": (TRI_NOMBRE, "montant"),
    "montant_texte": (TRI_NOMBRE, "montant"),
    "total": (TRI_NOMBRE, "affichage"),
    "vehicules": (TRI_NOMBRE, "valeur"),
    "texte": (TRI_TEXTE, "valeur"),
    "texte_statut": (TRI_TEXTE, "valeur"),
    "date": (TRI_DATE, "affichage"),
    "date_statut": (TRI_DATE, "affichage"),
    "info": (TRI_DATE, "valeur"),  # date de clôture du client (« 31/12 »)
}


def ajouter_tri(cellules):
    """Pose la valeur de tri (clé « tri ») sur chaque cellule d'une ligne."""
    for c in cellules:
        sorte, cle = _TRI_CELLULE[c["type"]]
        c["tri"] = valeur_tri(c.get(cle), sorte)
    return cellules


# -------------------------
# BOUTON « MASQUER LES DÉCLARATIONS TRAITÉES » (4.3d)
# -------------------------

def bouton_masquer_traitees(periodes, index):
    """Bouton « Masquer… » (filtres.js, data-masquer-lignes) sur la période des
    indicateurs (index, le même que la page) : masque les lignes dont la
    pastille de cette période est Télétransmis, Accepté ou Non concerné (les
    clients archivés sont dans leur propre tableau depuis la 4.5b). None sans
    période d'indicateurs : pas de bouton."""
    if index is None:
        return None
    periode = periodes[index]
    nom = tva_statuts.NOM_MOIS.get(periode.cle, periode.etiquette)
    return {
        "colonne": periode.cle,
        "valeurs": " ".join(tva_statuts.TRAITE),
        "libelle": f"Masquer les déclarations traitées ({nom})",
        "libelle_actif": "Afficher toutes les déclarations",
    }


# -------------------------
# CELLULE MODIFIABLE : DESCRIPTIONS DES COLONNES DE PÉRIODES
# -------------------------

def statut_pastille(champ, initiales=None):
    """Pastille d'une période : les 7 statuts de dossiers/tva_statuts.py."""
    return Statut(champ, codes=tva_statuts.CODES, normaliser=tva_statuts.normaliser,
                  classe=tva_statuts.classe, libelle=tva_statuts.libelle, initiales=initiales)


def cellules_modifiables(periodes, montant_texte=False, texte=False):
    """{colonne: (libellé pour l'audit, {champ: description})} des périodes :
    montant en euros entiers (ou montant enregistré en texte, ou texte pour
    une période en texte) et pastille (dossiers/cellule.py)."""
    if texte:
        return {
            p.cle: (p.nom, {
                "texte": Texte(p.montant, longueur_max=LONGUEUR_TEXTE_PERIODE, nom="référence"),
                "statut": statut_pastille(p.statut),
            })
            for p in periodes
        }
    type_montant = MontantTexte if montant_texte else Montant
    return {
        p.cle: (p.nom, {
            "montant": type_montant(p.montant, initiales=p.initiales),
            "statut": statut_pastille(p.statut, initiales=p.initiales),
        })
        for p in periodes
    }
