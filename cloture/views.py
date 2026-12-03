from django.contrib.auth.decorators import login_required
import json

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from dossiers.models import Client
from .models import (
    ClotureAnnee,
    ClotureExperimentaleLigne,
    ClotureExperimentaleCellule,
)


def _lignes_juridique(cloture, client=None):
    """Inscription au juridique = une ligne du tableau Juridique existe."""
    lignes = ClotureExperimentaleLigne.objects.filter(
        cloture=cloture, tableau=ClotureExperimentaleLigne.TABLEAU_JURIDIQUE)
    return lignes.filter(client=client) if client is not None else lignes


def _inscrire_juridique(cloture, client):
    ClotureExperimentaleLigne.objects.get_or_create(
        cloture=cloture,
        client=client,
        tableau=ClotureExperimentaleLigne.TABLEAU_JURIDIQUE,
    )


EXPERIMENTAL_COLUMNS = (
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
)
JURIDIQUE_COLUMNS = (
    ("juridique_fait", "Juridique fait"),
    ("envoi_client", "Envoi client"),
    ("retour_client", "Retour client"),
    ("envoi_greffe", "Envoi greffe"),
    ("validation_greffe", "Validation greffe"),
)
EXPERIMENTAL_COLOR_ORDER = ("none", "gray", "yellow", "orange", "light_green", "dark_green", "red")
EXPERIMENTAL_COLORS = set(EXPERIMENTAL_COLOR_ORDER)

# Les deux tableaux partagent le même moteur (vue, template, sauvegarde) ;
# seuls le titre, l'adresse et les colonnes changent.
TABLEAUX = {
    ClotureExperimentaleLigne.TABLEAU_CLOTURE: {
        "titre": "Suivi Clôture",
        "url_name": "tableau_experimental_cloture",
        "colonnes": EXPERIMENTAL_COLUMNS,
    },
    ClotureExperimentaleLigne.TABLEAU_JURIDIQUE: {
        "titre": "Juridique",
        "url_name": "suivi_juridique",
        "colonnes": JURIDIQUE_COLUMNS,
    },
}


def _cles_colonnes(tableau):
    return [key for key, _label in TABLEAUX[tableau]["colonnes"]]


def _experimental_status(colors):
    """Applique les règles de statut dans l'ordre demandé."""
    if all(color == "none" for color in colors):
        return ClotureExperimentaleLigne.STATUT_NON_COMMENCE
    if all(color in {"gray", "dark_green"} for color in colors):
        return ClotureExperimentaleLigne.STATUT_TERMINE
    return ClotureExperimentaleLigne.STATUT_EN_COURS


def _experimental_status_label(status):
    return dict(ClotureExperimentaleLigne.STATUT_CHOICES)[status]


def _serialize_experimental_row(row):
    keys = _cles_colonnes(row.tableau)
    # Ligne pas encore en base : aucune cellule
    cells = {cell.colonne: cell for cell in row.cellules.all()} if row.pk else {}
    colors = {key: cells.get(key).couleur if key in cells else "none" for key in keys}
    return {
        "id": row.client_id,
        "client_id": row.client_id,
        "numero_client": row.client.numero,
        "client": row.client.nom,
        "archive": row.client.archive,
        "version": row.version,
        "colors": colors,
        "statut_general": _experimental_status_label(row.statut_general),
        "statut_code": row.statut_general,
        **{key: cells.get(key).texte if key in cells else "" for key in keys},
    }


# ----------------------------------------------------
#   Accueil des années
# ----------------------------------------------------

@login_required
def cloture_home(request):
    annees = ClotureAnnee.objects.all().order_by("-annee")
    return render(request, "cloture/home.html", {"annees": annees})


# ----------------------------------------------------
#   Création d'une année
# ----------------------------------------------------

@login_required
def cloture_create(request):
    # Récupérer les années existantes pour les afficher en bas du template
    annees = ClotureAnnee.objects.all().order_by("-annee")

    if request.method == "POST":
        annee = request.POST.get("annee")
        if annee:
            cloture = ClotureAnnee.objects.create(annee=annee)
            return redirect("cloture_detail", cloture_id=cloture.id)

    return render(request, "cloture/create.html", {
        "annees": annees,
    })


# ----------------------------------------------------
#   Détail d'une année
# ----------------------------------------------------

@login_required
def cloture_detail(request, cloture_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)

    # client_id -> vrai si une cellule a un texte ou une couleur
    juridiques = {
        ligne.client_id: any(c.texte or c.couleur != "none" for c in ligne.cellules.all())
        for ligne in _lignes_juridique(cloture).prefetch_related("cellules")
    }

    clients_data = []
    for client in cloture.clients.order_by("nom"):
        clients_data.append({
            "client": client,
            "juridique": client.id in juridiques,
            "juridique_renseigne": juridiques.get(client.id, False),
        })

    return render(request, "cloture/detail.html", {
        "cloture": cloture,
        "clients_data": clients_data,
    })


# ----------------------------------------------------
#   Ajout de clients (clôture, et juridique si coché)
# ----------------------------------------------------

@login_required
def cloture_add_clients(request, cloture_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    # Les clients déjà inscrits à cette année ne sont pas proposés
    clients = Client.objects.filter(archive=False) \
        .exclude(id__in=cloture.clients.values("id")) \
        .order_by("nom")

    if request.method == "POST":
        ids_cloture = set(request.POST.getlist("cloture"))
        ids_juridique = set(request.POST.getlist("juridique"))

        with transaction.atomic():
            for client in clients:
                # Pas de juridique sans clôture : seule la case Clôture inscrit
                if str(client.id) not in ids_cloture:
                    continue

                # Ajout du client à l'année (sa ligne du Suivi Clôture n'est
                # créée qu'à la première saisie)
                cloture.clients.add(client)

                if str(client.id) in ids_juridique:
                    _inscrire_juridique(cloture, client)

        return redirect("cloture_detail", cloture_id=cloture.id)

    return render(request, "cloture/add_clients.html", {
        "cloture": cloture,
        "clients": clients,
    })


# ----------------------------------------------------
#   Inscription / retrait du juridique
# ----------------------------------------------------

@login_required
@require_POST
def cloture_add_juridique(request, cloture_id, client_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    # 404 si le client n'est pas inscrit en clôture cette année
    client = get_object_or_404(cloture.clients, id=client_id)

    _inscrire_juridique(cloture, client)

    return redirect("cloture_detail", cloture_id=cloture.id)


@login_required
@require_POST
def cloture_remove_juridique(request, cloture_id, client_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    client = get_object_or_404(Client, id=client_id)

    # La ligne et ses cellules (confirmation demandée dans la page)
    _lignes_juridique(cloture, client).delete()

    return redirect("cloture_detail", cloture_id=cloture.id)


# ----------------------------------------------------
#   Retrait d'un client de l'année (et de son juridique)
# ----------------------------------------------------

@login_required
@require_POST
def cloture_remove_client(request, cloture_id, client_id):
    cloture = get_object_or_404(ClotureAnnee, id=cloture_id)
    client = get_object_or_404(Client, id=client_id)

    with transaction.atomic():
        cloture.clients.remove(client)
        # Le Juridique part avec le client ; sa ligne du Suivi Clôture reste.
        _lignes_juridique(cloture, client).delete()

    return redirect("cloture_detail", cloture_id=cloture.id)


# ----------------------------------------------------
#   Suivi Clôture et Juridique (anciennement « tableau expérimental »)
# ----------------------------------------------------

def _lignes_du_tableau(cloture, tableau):
    """Les lignes à afficher, sans rien créer en base."""
    saved_rows = {
        row.client_id: row
        for row in ClotureExperimentaleLigne.objects.filter(cloture=cloture, tableau=tableau)
        .select_related("client")
        .prefetch_related("cellules")
    }
    if tableau == ClotureExperimentaleLigne.TABLEAU_JURIDIQUE:
        # Juridique : seuls les clients inscrits (une ligne existe).
        rows = sorted(saved_rows.values(), key=lambda row: (row.client.nom, row.client_id))
    else:
        # Suivi Clôture : les lignes enregistrées, plus une ligne vide (créée à
        # la première saisie seulement) pour les autres clients de la clôture.
        clients = Client.objects.filter(
            Q(id__in=cloture.clients.values("id")) | Q(id__in=list(saved_rows))
        ).order_by("nom", "id")
        rows = [
            saved_rows.get(client.id)
            or ClotureExperimentaleLigne(cloture=cloture, client=client, tableau=tableau)
            for client in clients
        ]
    # Un client archivé disparaît après l'année de son archivage.
    return [row for row in rows if row.client.visible_en_cloture(cloture.annee)]


def _afficher_tableau(request, tableau):
    config = TABLEAUX[tableau]
    annees = ClotureAnnee.objects.order_by("-annee")
    selected_year = request.GET.get("annee")
    cloture = None
    if selected_year:
        cloture = ClotureAnnee.objects.filter(annee=selected_year).first()
    elif annees.exists():
        cloture = annees.first()
        selected_year = str(cloture.annee)

    rows = _lignes_du_tableau(cloture, tableau) if cloture else []

    return render(request, "cloture/tableau_experimental.html", {
        "tableau": tableau,
        "titre": config["titre"],
        "url_tableau": config["url_name"],
        "annees": annees,
        "selected_year": selected_year,
        "selected_cloture_id": cloture.id if cloture else None,
        "table_rows": [_serialize_experimental_row(row) for row in rows],
        "experimental_columns": config["colonnes"],
        "experimental_color_order": EXPERIMENTAL_COLOR_ORDER,
    })


@login_required
@ensure_csrf_cookie
def tableau_experimental_cloture(request):
    return _afficher_tableau(request, ClotureExperimentaleLigne.TABLEAU_CLOTURE)


@login_required
@ensure_csrf_cookie
def suivi_juridique(request):
    return _afficher_tableau(request, ClotureExperimentaleLigne.TABLEAU_JURIDIQUE)


@login_required
@require_POST
def sauvegarder_cellule_experimentale(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Données de sauvegarde invalides."}, status=400)

    # Un onglet resté ouvert sur l'ancienne page n'envoie pas le tableau.
    tableau = payload.get("tableau", ClotureExperimentaleLigne.TABLEAU_CLOTURE)
    if tableau not in TABLEAUX:
        return JsonResponse({"error": "Tableau inconnu."}, status=400)
    column_keys = _cles_colonnes(tableau)

    client_id = payload.get("client_id")
    column = payload.get("column")
    text = payload.get("text")
    color = payload.get("color")
    expected_version = payload.get("version")
    try:
        cloture_id = int(payload.get("cloture_id"))
        client_id = int(client_id)
        expected_version = int(expected_version)
    except (TypeError, ValueError):
        return JsonResponse({"error": "Identifiant ou version invalide."}, status=400)

    if column not in column_keys or color not in EXPERIMENTAL_COLORS:
        return JsonResponse({"error": "Colonne ou couleur non autorisée."}, status=400)
    if not isinstance(text, str):
        return JsonResponse({"error": "Le texte doit être une chaîne."}, status=400)
    if len(text) > 10000:
        return JsonResponse({"error": "Le texte est trop long."}, status=400)

    with transaction.atomic():
        cloture = get_object_or_404(ClotureAnnee, pk=cloture_id)
        # Cette vérification interdit toute écriture sur un client hors du
        # périmètre réel de l'année de clôture.
        client = get_object_or_404(cloture.clients, pk=client_id)
        # Exception à la lecture seule des clients archivés, propre à ces deux
        # tableaux : la saisie reste possible tant que le client y est visible
        # (année de clôture <= année d'archivage). Le middleware d'archivage
        # ne lit que l'adresse, pas ce corps JSON : la règle est ici.
        if not client.visible_en_cloture(cloture.annee):
            return JsonResponse(
                {"error": "Ce client est archivé avant cette année de clôture : modification impossible."},
                status=403,
            )
        lignes = ClotureExperimentaleLigne.objects.select_for_update()
        if tableau == ClotureExperimentaleLigne.TABLEAU_JURIDIQUE:
            # Pas de saisie sans inscription au juridique.
            row = get_object_or_404(lignes, cloture=cloture, client=client, tableau=tableau)
        else:
            row, _created = lignes.get_or_create(cloture=cloture, client=client, tableau=tableau)
        if row.version != expected_version:
            row = ClotureExperimentaleLigne.objects.select_related("client").prefetch_related("cellules").get(pk=row.pk)
            return JsonResponse({
                "error": "Cette ligne a été modifiée dans un autre onglet. Actualisez-la avant de continuer.",
                "row": _serialize_experimental_row(row),
            }, status=409)

        cell, _created = ClotureExperimentaleCellule.objects.get_or_create(
            ligne=row,
            colonne=column,
            defaults={"texte": text, "couleur": color},
        )
        if not _created:
            cell.texte = text
            cell.couleur = color
            cell.save(update_fields=("texte", "couleur", "updated_at"))

        colors = dict(row.cellules.values_list("colonne", "couleur"))
        colors[column] = color
        row.statut_general = _experimental_status([
            colors.get(key, "none") for key in column_keys
        ])
        row.version += 1
        row.save(update_fields=("statut_general", "version", "updated_at"))

    return JsonResponse({
        "version": row.version,
        "statut_code": row.statut_general,
        "statut_general": _experimental_status_label(row.statut_general),
    })
