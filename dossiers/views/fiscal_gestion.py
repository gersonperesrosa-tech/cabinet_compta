"""Fiscalité et URSSAF : pages de gestion par périodes et saisie dans le tableau.

Sur le modèle de la TVA (tva_gestion.py) : un module est décrit une fois dans
GESTIONS_FISCALES (déclaration, périodes, indicateur, textes), la page est
construite par page_gestion_fiscale et affichée par fiscal/gestion/periodes.html.
Ce qui est commun avec la TVA : dossiers/gestion_periodes.py et les gabarits
gestion/_*.html.

Saisie : un seul point d'entrée pour toute la fiscalité, fiscal_cellule
(docs/theme.md § 6). Une ligne du tableau = un ClientModuleFiscal.
"""

from dataclasses import dataclass
from typing import Callable

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers import tva_statuts
from dossiers.cellule import (
    CelluleRefusee,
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
    cellules_modifiables,
    cellules_periodes,
    cle_alphabetique,
    colonnes_periodes,
    index_mois_echu,
    index_mois_en_cours,
    index_trimestre_echu,
    index_trimestre_en_cours,
    indicateurs_periodes,
    periodes_mensuelles,
    periodes_trimestrielles,
)
from dossiers.statut_suivi import statuts_suivi_comptable

from ..models import AnneeFiscale, ClientModuleFiscal, URSSAFMensuelle, URSSAFTrimestrielle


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
    periode_indicateur: Callable  # (année, aujourd'hui) → index des indicateurs, ou None
    note_indicateur: str         # sous les chiffres (« Dernier mois échu »)
    aucun_indicateur: str        # quand aucune période (« Aucun mois échu »)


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
    ),
    "URSSAF Trimestriel": GestionFiscale(
        module="URSSAF Trimestriel", titre="URSSAF trimestrielle", surtitre="Fiscal · URSSAF",
        libelle_clients="Clients URSSAF", inscrits="à l'URSSAF trimestrielle",
        modele=URSSAFTrimestrielle,
        periodes=periodes_trimestrielles("urssaf_{}tri", "statut_urssaf_{}tri"),
        url_gestion="urssaf_trimestriel_gestion",
        periode_courante=index_trimestre_en_cours, periode_indicateur=index_trimestre_echu,
        note_indicateur="Dernier trimestre échu", aucun_indicateur="Aucun trimestre échu",
    ),
}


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
    cms, declarations = _inscriptions(gestion, annee)
    lignes = [{"client": cm.client, "declaration": declarations.get(cm.pk)} for cm in cms]
    index = gestion.periode_indicateur(annee.annee, timezone.localdate())
    return indicateurs_periodes(lignes, gestion.periodes, index)


def page_gestion_fiscale(request, gestion):
    """Page de gestion d'un module fiscal par périodes (docs/theme.md § 6 et § 7).

    Ouvrir la page n'écrit rien : la déclaration est créée au premier
    enregistrement d'une cellule (fiscal_cellule).
    """
    annee = annee_fiscale_demandee(request)
    aujourd_hui = timezone.localdate()
    lignes = []
    courante = indicateur = None
    if annee is not None:
        courante = gestion.periode_courante(annee.annee, aujourd_hui)
        indicateur = gestion.periode_indicateur(annee.annee, aujourd_hui)

        # Clients archivés compris (grisés, lecture seule).
        cms, declarations = _inscriptions(gestion, annee)
        statuts = statuts_suivi_comptable([cm.client_id for cm in cms], annee.annee)

        for cm in cms:
            client = cm.client
            decl = declarations.get(cm.pk)
            lignes.append({
                "cm": cm,
                "client": client,
                "declaration": decl,
                "statut_suivi": statuts[client.pk],
                "recherche": f"{client.nom} {client.numero or ''}",
                "cellules": cellules_periodes(gestion.periodes, decl, courante),
            })
        # Tri alphabétique par nom de client (accents ignorés).
        lignes.sort(key=lambda l: (cle_alphabetique(l["client"].nom), l["cm"].pk))

    colonnes = colonnes_periodes(gestion.periodes, courante)
    return render(request, "fiscal/gestion/periodes.html", {
        "gestion": gestion,
        "annee": annee,
        "annees": AnneeFiscale.objects.all().order_by("-annee"),
        "lignes": lignes,
        "colonnes": colonnes,
        "nb_colonnes": 3 + len(colonnes),
        "indicateurs": indicateurs_periodes(lignes, gestion.periodes, indicateur),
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
CELLULES_FISCAL = {
    nom: cellules_modifiables(gestion.periodes) for nom, gestion in GESTIONS_FISCALES.items()
}


@login_required
@require_POST
def fiscal_cellule(request):
    """Enregistre une cellule d'un tableau de gestion fiscal (docs/theme.md § 6).

    JSON : {"ligne": id du ClientModuleFiscal, "colonne": ex. "janvier", "t2",
    "champ": "montant" | "statut", "valeur": …, "avant": valeur affichée}.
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
        )
        # Indicateurs de la page, mis à jour aussitôt (cellule.js, data-indicateur).
        reponse["indicateurs"] = indicateurs_fiscaux(gestion, cm.annee)
    except CelluleRefusee as erreur:
        return reponse_refus(erreur)
    return JsonResponse(reponse)
