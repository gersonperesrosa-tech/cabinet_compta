"""Clôture : années, inscriptions et tableaux Suivi Clôture, Juridique, ECF.

Un seul moteur pour les trois tableaux (phase 2c, ECF en 4.5a) : lignes
ClotureExperimentaleLigne (champ « tableau ») et cellules (texte + couleur).
Chaque tableau est décrit une fois dans TABLEAUX ; un tableau de plus du même
genre = une entrée, pas un nouveau moteur. Page commune : cloture/suivi.html
et static/cloture/js/suivi_cloture.js (Tabulator, docs/theme.md § 5 et § 7).
"""

import json
import re
from dataclasses import dataclass

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from dossiers.gestion_periodes import TRI_DATE, TRI_NOMBRE, TRI_TEXTE, cle_alphabetique, valeur_tri
from dossiers.models import Client
from dossiers.regime_tva import regimes_tva

from .models import (
    ClotureAnnee,
    ClotureExperimentaleCellule,
    ClotureExperimentaleLigne,
)

Ligne = ClotureExperimentaleLigne


# ----------------------------------------------------
#   DESCRIPTION DES TABLEAUX
# ----------------------------------------------------

@dataclass(frozen=True)
class Colonne:
    """Colonne de suivi : clé enregistrée en base, en-tête court, texte au survol."""
    cle: str
    libelle: str
    survol: str = ""

    def as_json(self):
        return {"cle": self.cle, "libelle": self.libelle, "survol": self.survol or self.libelle}


COLONNES_CLOTURE = tuple(Colonne(cle, libelle) for cle, libelle in (
    ("pre_revision", "Pré-révision"),
    ("relance_pieces", "Relance de pièces"),
    ("releve_bancaire", "Relevé bancaire"),
    ("revision_ad", "Révision AD"),
    ("plaquette", "Plaquette"),
    ("liasse", "Liasse"),
    ("ca12", "CA12"),
    ("is_ci", "IS/CI"),
    ("va1330", "VA1330"),
    ("def1329", "1329DEF"),
    ("decloyer", "DECLOYER"),
    ("das2", "DAS2"),
    ("dri", "DRI"),
    ("lab_maintien", "LAB/Maintien"),
    ("dossier_travail", "Dossier travail"),
    ("attestation", "Attestation"),
    ("cr_mission", "CR Mission"),
))
COLONNES_JURIDIQUE = tuple(Colonne(cle, libelle) for cle, libelle in (
    ("juridique_fait", "Juridique fait"),
    ("envoi_client", "Envoi client"),
    ("retour_client", "Retour client"),
    ("envoi_greffe", "Envoi greffe"),
    ("validation_greffe", "Validation greffe"),
))
COLONNES_ECF = (
    Colonne("fec_format", "1 Format FEC",
            "Conformité du FEC : format technique exigé par l'administration fiscale"),
    Colonne("fec_qualite", "2 Qualité FEC",
            "Qualité comptable du FEC : cohérence et fiabilité des écritures"),
    Colonne("caisse", "3 Caisse",
            "Logiciel ou système de caisse : certificat ou attestation de l'éditeur"),
    Colonne("conservation", "4 Conservation",
            "Conservation des documents : délais et modes de conservation"),
    Colonne("regime_resultats", "5 Régime résultats", "Régime d'imposition des résultats"),
    Colonne("regime_tva_ecf", "6 Régime TVA", "Régime d'imposition à la TVA"),
    Colonne("amortissements", "7 Amortissements", "Amortissements : calcul, durée, déductibilité"),
    Colonne("provisions", "8 Provisions", "Provisions : justification et déductibilité"),
    Colonne("charges_a_payer", "9 Charges à payer",
            "Charges à payer : existence, évaluation, rattachement à l'exercice"),
    Colonne("except_tva", "10 Except. / TVA", "Charges exceptionnelles et exigibilité de la TVA"),
    Colonne("compte_rendu", "Compte rendu", "Compte rendu de mission"),
)

# Colonnes d'identité (fixes, lecture seule) : libellé, survol, largeur en px,
# sorte de tri (None = non triable). Valeurs fournies par _identite().
IDENTITE = {
    "statut": ("Statut", "Statut du tableau", 44, None),
    "numero": ("N°", "Numéro du client", 64, TRI_NOMBRE),
    "client": ("Client", "Client", 260, TRI_TEXTE),
    "forme": ("Forme", "Forme juridique", 90, TRI_TEXTE),
    "cloture": ("Clôture", "Date de clôture", 80, TRI_DATE),
    "regime": ("Régime TVA", "Régime TVA (dernière inscription TVA du client)", 110, TRI_TEXTE),
}
IDENTITE_COMMUNE = ("statut", "numero", "client", "forme", "cloture")

TABLEAUX = {
    Ligne.TABLEAU_CLOTURE: {
        "titre": "Suivi Clôture",
        "url_name": "tableau_experimental_cloture",
        "identite": IDENTITE_COMMUNE,
        "colonnes": COLONNES_CLOTURE,
        # Pas d'inscription : tous les clients de l'année ; la ligne n'est
        # créée qu'à la première saisie.
        "inscription": False,
    },
    Ligne.TABLEAU_JURIDIQUE: {
        "titre": "Juridique",
        "url_name": "suivi_juridique",
        "identite": IDENTITE_COMMUNE,
        "colonnes": COLONNES_JURIDIQUE,
        # Inscrit = une ligne de ce tableau existe (créée par « Ajouter… »).
        "inscription": True,
        "du": "du Juridique",
        "au": "au Juridique",
    },
    Ligne.TABLEAU_ECF: {
        "titre": "ECF",
        "url_name": "suivi_ecf",
        "identite": IDENTITE_COMMUNE + ("regime",),
        "colonnes": COLONNES_ECF,
        "inscription": True,
        "du": "de l'ECF",
        "au": "à l'ECF",
    },
}

# Tableaux à inscription (Juridique, ECF), dans l'ordre d'affichage.
TABLEAUX_INSCRITS = tuple(code for code, config in TABLEAUX.items() if config["inscription"])

COULEURS = ("none", "gray", "yellow", "orange", "light_green", "dark_green", "red")
COULEURS_PERMISES = set(COULEURS)
# Palette (ordre = ordre de tri) : code en base, classe du thème, nom au survol.
PALETTE = (
    ("gray", "gris", "Gris"),
    ("yellow", "jaune", "Jaune"),
    ("orange", "orange", "Orange"),
    ("light_green", "vert-clair", "Vert clair"),
    ("dark_green", "vert-fonce", "Vert foncé"),
    ("red", "rouge", "Rouge"),
    ("none", "", "Sans couleur"),
)

# Statut d'une ligne : code en base → classe de l'icône .status du thème.
CLASSES_STATUT = {
    Ligne.STATUT_NON_COMMENCE: "is-todo",
    Ligne.STATUT_EN_COURS: "is-doing",
    Ligne.STATUT_TERMINE: "is-done",
}
LIBELLES_STATUT = dict(Ligne.STATUT_CHOICES)


def _cles_colonnes(tableau):
    return [colonne.cle for colonne in TABLEAUX[tableau]["colonnes"]]


def _statut(couleurs):
    """Statut d'une ligne, même règle pour les trois tableaux :
    tout blanc = À faire ; tout gris ou vert foncé = Terminé ; sinon En cours."""
    if all(couleur == "none" for couleur in couleurs):
        return Ligne.STATUT_NON_COMMENCE
    if all(couleur in {"gray", "dark_green"} for couleur in couleurs):
        return Ligne.STATUT_TERMINE
    return Ligne.STATUT_EN_COURS


# ----------------------------------------------------
#   LIGNES D'UN TABLEAU
# ----------------------------------------------------

def _lignes_inscrites(cloture, tableau=None, client=None):
    """Inscription au Juridique ou à l'ECF = une ligne de ce tableau existe.
    Sans tableau : les lignes de tous les tableaux à inscription."""
    lignes = Ligne.objects.filter(cloture=cloture)
    lignes = lignes.filter(tableau=tableau) if tableau else lignes.filter(tableau__in=TABLEAUX_INSCRITS)
    return lignes.filter(client=client) if client is not None else lignes


def _inscrire(cloture, client, tableau):
    Ligne.objects.get_or_create(cloture=cloture, client=client, tableau=tableau)


def _lignes_du_tableau(cloture, tableau, cellules=True):
    """Les lignes affichées, sans rien créer en base, par ordre alphabétique.

    Seuls les clients de l'année (cloture.clients) : la ligne d'un client
    retiré reste en base et revient s'il est réinscrit. Juridique et ECF :
    seuls les clients inscrits. Suivi Clôture : une ligne vide (créée à la
    première saisie) pour un client sans ligne. Un client archivé disparaît
    après l'année de son archivage."""
    enregistrees = Ligne.objects.filter(cloture=cloture, tableau=tableau)
    if cellules:
        enregistrees = enregistrees.prefetch_related("cellules")
    par_client = {ligne.client_id: ligne for ligne in enregistrees}
    clients = [c for c in cloture.clients.all() if c.visible_en_cloture(cloture.annee)]
    if TABLEAUX[tableau]["inscription"]:
        clients = [c for c in clients if c.pk in par_client]
    clients.sort(key=lambda c: (cle_alphabetique(c.nom), c.pk))
    lignes = []
    for client in clients:
        ligne = par_client.get(client.pk) or Ligne(cloture=cloture, client=client, tableau=tableau)
        ligne.client = client  # déjà chargé : aucune requête de plus
        lignes.append(ligne)
    return lignes


def indicateurs_tableau(lignes):
    """Nombres des cartes-filtres {tous, non_commence, en_cours, termine},
    clients archivés exclus. Même fonction pour la page et pour la réponse
    de la sauvegarde."""
    compte = {"tous": 0, **{code: 0 for code in CLASSES_STATUT}}
    for ligne in lignes:
        if ligne.client.archive:
            continue
        compte["tous"] += 1
        compte[ligne.statut_general] += 1
    return compte


def _identite(client, regime):
    """Valeurs affichées des colonnes d'identité et leurs valeurs de tri."""
    numero = "" if client.numero is None else str(client.numero)
    valeurs = {
        "numero": numero,
        "client": client.nom,
        "forme": client.forme_juridique or "",
        "cloture": client.date_cloture or "",
        "regime": regime,
    }
    tri = {cle: valeur_tri(valeurs[cle], IDENTITE[cle][3]) for cle in valeurs}
    tri["regime"] = "" if regime == "—" else tri["regime"]
    return valeurs, tri


def _serialiser(ligne, regime="—"):
    """Données d'une ligne pour Tabulator (texte seul, jamais de HTML)."""
    cles = _cles_colonnes(ligne.tableau)
    cellules = {c.colonne: c for c in ligne.cellules.all()} if ligne.pk else {}
    client = ligne.client
    valeurs, tri = _identite(client, regime)
    return {
        "id": client.pk,
        "client_id": client.pk,
        **valeurs,
        "tri": tri,
        "archive": client.archive,
        "url": "" if client.archive else reverse("fiche_client", args=[client.pk]),
        "version": ligne.version,
        "statut_code": ligne.statut_general,
        "statut": LIBELLES_STATUT[ligne.statut_general],
        "colors": {cle: cellules[cle].couleur if cle in cellules else "none" for cle in cles},
        **{cle: cellules[cle].texte if cle in cellules else "" for cle in cles},
    }


# ----------------------------------------------------
#   PAGES DES TABLEAUX
# ----------------------------------------------------

def _annee_affichee(request):
    """L'année demandée (?annee=2026), sinon la plus récente."""
    annees = list(ClotureAnnee.objects.order_by("-annee"))
    demandee = request.GET.get("annee")
    if demandee:
        cloture = next((a for a in annees if str(a.annee) == demandee), None)
    else:
        cloture = annees[0] if annees else None
    return annees, cloture


def _afficher_tableau(request, tableau):
    config = TABLEAUX[tableau]
    annees, cloture = _annee_affichee(request)
    lignes = _lignes_du_tableau(cloture, tableau) if cloture else []
    regimes = regimes_tva([l.client_id for l in lignes]) if "regime" in config["identite"] else {}
    indicateurs = indicateurs_tableau(lignes)
    cartes = [
        {"valeur": "", "libelle": "Tous", "cle": "tous"},
        {"valeur": Ligne.STATUT_TERMINE, "libelle": "Terminés", "fond": "ok"},
        {"valeur": Ligne.STATUT_EN_COURS, "libelle": "En cours", "fond": "wait"},
        {"valeur": Ligne.STATUT_NON_COMMENCE, "libelle": "À faire", "fond": "neutral"},
    ]
    for carte in cartes:
        cle = carte.get("cle") or carte["valeur"]
        carte.update(cle=cle, nombre=indicateurs[cle], classe=CLASSES_STATUT.get(carte["valeur"], ""),
                     libelle_statut=LIBELLES_STATUT.get(carte["valeur"], ""))

    colonnes_identite = [
        {"cle": cle, "libelle": IDENTITE[cle][0], "survol": IDENTITE[cle][1],
         "largeur": IDENTITE[cle][2], "tri": IDENTITE[cle][3] or ""}
        for cle in config["identite"]
    ]
    return render(request, "cloture/suivi.html", {
        "tableau": tableau,
        "titre": config["titre"],
        "url_tableau": config["url_name"],
        "annees": annees,
        "cloture": cloture,
        "cartes": cartes,
        "palette": PALETTE,
        "donnees": {
            "tableau": tableau,
            "titre": config["titre"],
            "cloture_id": cloture.pk if cloture else None,
            "url_sauvegarde": reverse("sauvegarder_cellule_experimentale"),
            "identite": colonnes_identite,
            "colonnes": [colonne.as_json() for colonne in config["colonnes"]],
            "couleurs": [code for code, _classe, _nom in PALETTE],
            "classes": {code: classe for code, classe, _nom in PALETTE},
            "statuts": {code: {"classe": CLASSES_STATUT[code], "libelle": LIBELLES_STATUT[code]}
                        for code in CLASSES_STATUT},
            # Clients archivés (encore visibles cette année) : second tableau,
            # replié, saisie permise (4.5b) ; hors cartes-filtres.
            "lignes": [_serialiser(l, regimes.get(l.client_id, "—")) for l in lignes if not l.client.archive],
            "archives": [_serialiser(l, regimes.get(l.client_id, "—")) for l in lignes if l.client.archive],
        },
    })


@login_required
@ensure_csrf_cookie
def tableau_experimental_cloture(request):
    """Suivi Clôture (nom d'URL d'origine gardé)."""
    return _afficher_tableau(request, Ligne.TABLEAU_CLOTURE)


@login_required
@ensure_csrf_cookie
def suivi_juridique(request):
    return _afficher_tableau(request, Ligne.TABLEAU_JURIDIQUE)


@login_required
@ensure_csrf_cookie
def suivi_ecf(request):
    return _afficher_tableau(request, Ligne.TABLEAU_ECF)


# ----------------------------------------------------
#   SAUVEGARDE D'UNE CELLULE (adresse inchangée : un onglet ouvert continue)
# ----------------------------------------------------

@login_required
@require_POST
def sauvegarder_cellule_experimentale(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Données de sauvegarde invalides."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Données de sauvegarde invalides."}, status=400)

    # Un onglet resté ouvert sur l'ancienne page n'envoie pas le tableau.
    tableau = payload.get("tableau", Ligne.TABLEAU_CLOTURE)
    if tableau not in TABLEAUX:
        return JsonResponse({"error": "Tableau inconnu."}, status=400)
    cles = _cles_colonnes(tableau)

    column = payload.get("column")
    text = payload.get("text")
    color = payload.get("color")
    try:
        cloture_id = int(payload.get("cloture_id"))
        client_id = int(payload.get("client_id"))
        expected_version = int(payload.get("version"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Identifiant ou version invalide."}, status=400)

    if column not in cles or color not in COULEURS_PERMISES:
        return JsonResponse({"error": "Colonne ou couleur non autorisée."}, status=400)
    if not isinstance(text, str):
        return JsonResponse({"error": "Le texte doit être une chaîne."}, status=400)
    if len(text) > 10000:
        return JsonResponse({"error": "Le texte est trop long."}, status=400)

    with transaction.atomic():
        cloture = get_object_or_404(ClotureAnnee, pk=cloture_id)
        # Aucune écriture hors des clients de l'année de clôture.
        client = get_object_or_404(cloture.clients, pk=client_id)
        # Exception à la lecture seule des clients archivés, propre à ces
        # tableaux : la saisie reste possible tant que le client y est visible
        # (année de clôture <= année d'archivage). Le middleware d'archivage
        # ne lit que l'adresse, pas ce corps JSON : la règle est ici.
        if not client.visible_en_cloture(cloture.annee):
            return JsonResponse(
                {"error": "Ce client est archivé avant cette année de clôture : modification impossible."},
                status=403,
            )
        lignes = Ligne.objects.select_for_update()
        if TABLEAUX[tableau]["inscription"]:
            # Pas de saisie sans inscription (Juridique, ECF).
            row = lignes.filter(cloture=cloture, client=client, tableau=tableau).first()
            if row is None:
                return JsonResponse(
                    {"error": f"Ce client n'est pas inscrit {TABLEAUX[tableau]['au']} cette année."},
                    status=404,
                )
        else:
            row, _created = lignes.get_or_create(cloture=cloture, client=client, tableau=tableau)
        if row.version != expected_version:
            row = Ligne.objects.select_related("client").prefetch_related("cellules").get(pk=row.pk)
            regime = regimes_tva([client.pk]).get(client.pk, "—")
            return JsonResponse({
                "error": "Cette ligne a été modifiée dans un autre onglet. Elle a été actualisée.",
                "row": _serialiser(row, regime),
            }, status=409)

        cell, created = ClotureExperimentaleCellule.objects.get_or_create(
            ligne=row, colonne=column, defaults={"texte": text, "couleur": color},
        )
        if not created:
            cell.texte = text
            cell.couleur = color
            cell.save(update_fields=("texte", "couleur", "updated_at"))

        couleurs = dict(row.cellules.values_list("colonne", "couleur"))
        couleurs[column] = color
        row.statut_general = _statut([couleurs.get(cle, "none") for cle in cles])
        row.version += 1
        row.save(update_fields=("statut_general", "version", "updated_at"))

    return JsonResponse({
        "version": row.version,
        "statut_code": row.statut_general,
        "statut": LIBELLES_STATUT[row.statut_general],
        "indicateurs": indicateurs_tableau(_lignes_du_tableau(cloture, tableau, cellules=False)),
    })


# ----------------------------------------------------
#   ANNÉES DE CLÔTURE
# ----------------------------------------------------

ANNEE_VALIDE = re.compile(r"^\d{4}$")


@login_required
def cloture_home(request):
    """Page unique des années : liste et formulaire de création."""
    annees = []
    for cloture in ClotureAnnee.objects.order_by("-annee").prefetch_related("clients"):
        inscrits = dict.fromkeys(TABLEAUX_INSCRITS, 0)
        for tableau in _lignes_inscrites(cloture).values_list("tableau", flat=True):
            inscrits[tableau] += 1
        annees.append({"cloture": cloture, "clients": len(cloture.clients.all()),
                       "juridique": inscrits[Ligne.TABLEAU_JURIDIQUE], "ecf": inscrits[Ligne.TABLEAU_ECF]})
    return render(request, "cloture/home.html", {"annees": annees})


@login_required
def cloture_create(request):
    """Création d'une année (POST du formulaire de cloture_home). Ouverte par
    un lien, l'adresse mène à la page des années."""
    if request.method != "POST":
        return redirect("cloture_home")
    annee = (request.POST.get("annee") or "").strip()
    if not ANNEE_VALIDE.match(annee):
        messages.error(request, "L'année doit comporter 4 chiffres (ex. 2026).")
        return redirect("cloture_home")
    if ClotureAnnee.objects.filter(annee=int(annee)).exists():
        messages.error(request, f"L'année {annee} existe déjà.")
        return redirect("cloture_home")
    cloture = ClotureAnnee.objects.create(annee=int(annee))
    messages.success(request, f"Année {annee} créée. Ajoutez-y des clients.")
    return redirect("cloture_detail", cloture_id=cloture.id)


def _renseignee(ligne):
    return any(c.texte or c.couleur != "none" for c in ligne.cellules.all())


def _message_retrait_client(client, inscriptions):
    """Confirmation du retrait d'un client : prévient des données supprimées."""
    message = f"Retirer {client.nom} de cette année de clôture ?"
    remplies = [TABLEAUX[t]["titre"] for t, info in inscriptions.items() if info["renseigne"]]
    inscrites = [TABLEAUX[t]["titre"] for t, info in inscriptions.items() if info["inscrit"]]
    if remplies:
        message += (f" Attention : ses lignes {' et '.join(remplies)} contiennent des données,"
                    " elles seront supprimées.")
    elif inscrites:
        message += f" Ses lignes {' et '.join(inscrites)} (vides) seront supprimées."
    return message + " Sa ligne du Suivi Clôture est gardée et reviendra s'il est réinscrit."


@login_required
def cloture_detail(request, cloture_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    # (tableau, client_id) → vrai si une cellule a un texte ou une couleur
    inscrites = {
        (ligne.tableau, ligne.client_id): _renseignee(ligne)
        for ligne in _lignes_inscrites(cloture).prefetch_related("cellules")
    }
    lignes = []
    for client in sorted(cloture.clients.all(), key=lambda c: (cle_alphabetique(c.nom), c.pk)):
        inscriptions = {}
        for tableau in TABLEAUX_INSCRITS:
            inscrit = (tableau, client.pk) in inscrites
            renseigne = inscrites.get((tableau, client.pk), False)
            retrait = f"Retirer {client.nom} {TABLEAUX[tableau]['du']} ?"
            if renseigne:
                retrait += " Attention : sa ligne contient des données, elles seront supprimées."
            inscriptions[tableau] = {
                "inscrit": inscrit, "renseigne": renseigne, "confirmer": retrait,
                "url_ajouter": reverse(f"cloture_add_{tableau}", args=[cloture.pk, client.pk]),
                "url_retirer": reverse(f"cloture_remove_{tableau}", args=[cloture.pk, client.pk]),
            }
        lignes.append({
            "client": client,
            "recherche": f"{client.nom} {client.numero or ''}",
            "inscriptions": [(TABLEAUX[t]["titre"], inscriptions[t]) for t in TABLEAUX_INSCRITS],
            "confirmer_retrait": _message_retrait_client(client, inscriptions),
        })
    tableaux = [(config["titre"], reverse(config["url_name"]) + f"?annee={cloture.annee}")
                for config in TABLEAUX.values()]
    return render(request, "cloture/detail.html", {
        "cloture": cloture,
        "lignes": lignes,
        "tableaux": tableaux,
        "titres_inscrits": [TABLEAUX[t]["titre"] for t in TABLEAUX_INSCRITS],
    })


@login_required
def cloture_add_clients(request, cloture_id):
    """Ajout de clients à l'année ; Juridique et ECF seulement avec la clôture."""
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    # Les clients déjà inscrits à cette année ne sont pas proposés.
    clients = sorted(
        Client.objects.filter(archive=False).exclude(id__in=cloture.clients.values("id")),
        key=lambda c: (cle_alphabetique(c.nom), c.pk),
    )

    if request.method == "POST":
        ids_cloture = set(request.POST.getlist("cloture"))
        ids_inscrits = {tableau: set(request.POST.getlist(tableau)) for tableau in TABLEAUX_INSCRITS}
        ajoutes = 0
        with transaction.atomic():
            for client in clients:
                # Pas de Juridique ni d'ECF sans clôture : seule la case Clôture inscrit.
                if str(client.id) not in ids_cloture:
                    continue
                # Sa ligne du Suivi Clôture n'est créée qu'à la première saisie.
                cloture.clients.add(client)
                ajoutes += 1
                for tableau, ids in ids_inscrits.items():
                    if str(client.id) in ids:
                        _inscrire(cloture, client, tableau)
        if ajoutes:
            messages.success(request, f"{ajoutes} client{'s' if ajoutes > 1 else ''} ajouté{'s' if ajoutes > 1 else ''}.")
        return redirect("cloture_detail", cloture_id=cloture.id)

    return render(request, "cloture/add_clients.html", {
        "cloture": cloture,
        "libelle_retour": f"à la clôture {cloture.annee}",
        "lignes": [{"client": c, "recherche": f"{c.nom} {c.numero or ''}"} for c in clients],
    })


# ----------------------------------------------------
#   INSCRIPTION / RETRAIT DU JURIDIQUE ET DE L'ECF (même code)
# ----------------------------------------------------

@login_required
@require_POST
def cloture_ajouter_inscription(request, cloture_id, client_id, tableau):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    # 404 si le client n'est pas inscrit en clôture cette année
    client = get_object_or_404(cloture.clients, id=client_id)
    _inscrire(cloture, client, tableau)
    return redirect("cloture_detail", cloture_id=cloture.id)


@login_required
@require_POST
def cloture_retirer_inscription(request, cloture_id, client_id, tableau):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    client = get_object_or_404(Client, id=client_id)
    # La ligne et ses cellules (confirmation demandée dans la page)
    _lignes_inscrites(cloture, tableau, client).delete()
    return redirect("cloture_detail", cloture_id=cloture.id)


@login_required
@require_POST
def cloture_remove_client(request, cloture_id, client_id):
    """Retrait d'un client de l'année : ses lignes Juridique et ECF partent
    avec lui ; sa ligne du Suivi Clôture reste (non affichée)."""
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    client = get_object_or_404(Client, id=client_id)
    with transaction.atomic():
        cloture.clients.remove(client)
        _lignes_inscrites(cloture, client=client).delete()
    return redirect("cloture_detail", cloture_id=cloture.id)

