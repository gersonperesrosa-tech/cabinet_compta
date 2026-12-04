from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import User
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from cabinet_compta.acces import TAG_MESSAGE
from cabinet_compta.suppression_utilisateur import motif_refus
from .etat_donnees import (
    bilan_mots_de_passe,
    etat_des_modeles,
    exporter_donnees,
    nombre_permissions_orphelines,
)
from .forms import UserAddForm, UserEditForm
from dossiers.audit import audit
from dossiers.cellule import format_montant
from dossiers.models import EmailLog


# Vérification : accès réservé au staff ou superuser
def admin_required(user):
    return user.is_superuser


def is_admin(user):
    return user.is_superuser

@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    return render(request, "administration/admin_dashboard.html")

def is_superadmin(user):
    return user.is_superuser

@login_required
@user_passes_test(is_superadmin)
def email_logs_list(request):
    logs = EmailLog.objects.order_by("-date_envoi")
    return render(request, "administration/email_logs_list.html", {"logs": logs})


@user_passes_test(admin_required)
def users_list(request):
    users = User.objects.all().order_by("username")
    return render(request, "administration/users_list.html", {"users": users})


@user_passes_test(admin_required)
def user_add(request):
    if request.method == "POST":
        form = UserAddForm(request.POST)

        if form.is_valid():

            # Sécurité : empêcher un staff de créer un superuser
            if not request.user.is_superuser and form.cleaned_data.get("is_superuser"):
                messages.error(request, "Vous ne pouvez pas créer un superutilisateur.")
                return redirect("admin_users_list")

            # Création de l'utilisateur
            form.save()
            messages.success(request, "Utilisateur créé avec succès.")
            return redirect("admin_users_list")

    else:
        form = UserAddForm()

    return render(request, "administration/user_add.html", {"form": form})


@user_passes_test(admin_required)
def user_edit(request, user_id):
    user_obj = get_object_or_404(User, id=user_id)

    if request.method == "POST":
        form = UserEditForm(request.POST, instance=user_obj)

        if form.is_valid():

            # Sécurité : un staff ne peut PAS rendre quelqu’un superuser
            if not request.user.is_superuser and form.cleaned_data.get("is_superuser"):
                messages.error(request, "Vous ne pouvez pas attribuer le statut superutilisateur.")
                return redirect("admin_users_list")

            form.save()
            messages.success(request, "Utilisateur mis à jour.")
            return redirect("admin_users_list")

    else:
        form = UserEditForm(instance=user_obj)

    return render(request, "administration/user_edit.html", {
        "form": form,
        "user": user_obj
    })

@require_POST
@user_passes_test(admin_required)
def user_toggle_active(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_active = not user.is_active
    user.save()
    messages.success(request, "Statut du compte mis à jour.", extra_tags=TAG_MESSAGE)
    return redirect("admin_users_list")

@require_POST
@user_passes_test(admin_required)
def user_delete(request, user_id):
    user = get_object_or_404(User, id=user_id)

    # Sécurité : empêcher la suppression du superuser
    if user.is_superuser:
        messages.error(request, "Impossible de supprimer un superutilisateur.", extra_tags=TAG_MESSAGE)
        return redirect("admin_users_list")

    # Optionnel : empêcher un staff de supprimer un autre staff
    if user.is_staff and not request.user.is_superuser:
        messages.error(request, "Vous ne pouvez pas supprimer un utilisateur staff.", extra_tags=TAG_MESSAGE)
        return redirect("admin_users_list")

    # Un compte lié à des données se désactive, il ne se supprime pas.
    motif = motif_refus(user)
    if motif:
        messages.error(request, motif, extra_tags=TAG_MESSAGE)
        return redirect("admin_users_list")

    user.delete()
    messages.success(request, "Utilisateur supprimé avec succès.", extra_tags=TAG_MESSAGE)
    return redirect("admin_users_list")


from django.contrib.auth.models import Group, Permission
from django.contrib.auth.decorators import user_passes_test

def admin_required(user):
    return user.is_superuser


@user_passes_test(admin_required)
def groups_list(request):
    groups = Group.objects.all().order_by("name")
    return render(request, "administration/groups_list.html", {"groups": groups})


@user_passes_test(admin_required)
def group_edit(request, group_id):
    group = get_object_or_404(Group, id=group_id)
    permissions = Permission.objects.all()

    if request.method == "POST":
        group.name = request.POST.get("name")
        perms = request.POST.getlist("permissions")
        group.permissions.set(perms)
        group.save()

        messages.success(request, "Groupe mis à jour.")
        return redirect("admin_groups_list")

    return render(request, "administration/group_edit.html", {
        "group": group,
        "permissions": permissions,
    })

def access_denied(request):
    return render(request, "administration/access_denied.html")



# ----------------------------------------------------
#   ÉTAT DES DONNÉES ET SAUVEGARDE
# ----------------------------------------------------

def superutilisateur_requis(vue):
    """403 pour tout compte connecté qui n'est pas superutilisateur."""
    @wraps(vue)
    def interne(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return vue(request, *args, **kwargs)
    return login_required(interne)


@superutilisateur_requis
def etat_donnees(request):
    return render(request, "administration/etat_donnees.html", {
        "modeles": etat_des_modeles(),
        "mots_de_passe": bilan_mots_de_passe(),
        "permissions_orphelines": nombre_permissions_orphelines(),
    })


@superutilisateur_requis
@require_POST
@never_cache
def etat_donnees_export(request):
    contenu = exporter_donnees()
    nom = f"expertea-sauvegarde-{timezone.localtime():%Y-%m-%d-%H%M}.json.gz"
    audit(
        None, request.user, "Export de la sauvegarde des données",
        metadata={"fichier": nom}, app="administration",
    )
    reponse = HttpResponse(contenu, content_type="application/gzip")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


# ----------------------------------------------------
#   PLANCHE DU THÈME (phase 3)
# ----------------------------------------------------

MOIS_COURTS = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin",
               "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]

# Pastilles de déclaration (docs/theme.md § 5) : (classe CSS, libellé)
PASTILLES = [
    ("", "À faire"),
    ("a-envoyer", "À envoyer client"),
    ("envoye", "Envoyé client"),
    ("teletransmis", "Télétransmis"),
    ("accepte", "Accepté"),
    ("rejete", "Rejeté"),
    ("non-concerne", "Non concerné"),
]

# Cellules colorées : (classe CSS, nom, exemple de texte)
CELLULES_COLOREES = [
    ("", "Vide", ""),
    ("gris", "Gris", "N/A"),
    ("jaune", "Jaune", "En cours"),
    ("orange", "Orange", "Relance"),
    ("vert-clair", "Vert clair", "Envoyé"),
    ("vert-fonce", "Vert foncé", "Fait"),
    ("rouge", "Rouge", "Bloqué"),
]


def _lignes_de_demonstration(mois_courant):
    """Fausses lignes de TVA mensuelle pour la planche : aucune donnée réelle."""
    clients = [
        ("is-done", "Terminé", "MD", "1042", "Boulangerie des Oliviers", "15"),
        ("is-doing", "En cours", "JB", "1107", "Cabinet Médical du Port", "19"),
        ("is-todo", "À faire", "MD", "1153", "Transports Lavande et Fils, société au nom très long", "21"),
        ("is-done", "Terminé", "SL", "1201", "Atelier Calanques", "24"),
    ]
    lignes = []
    for i, (statut, statut_libelle, resp, numero, nom, echeance) in enumerate(clients):
        cellules = []
        for m in range(12):
            if m < mois_courant:
                pastille = PASTILLES[4] if (m + i) % 5 else PASTILLES[3]
                montant = format_montant((i + 1) * 1000 + m * 137)
                initiales = resp
            elif m == mois_courant:
                pastille = PASTILLES[(i + 1) % 4]
                montant = "" if i == 2 else format_montant((i + 2) * 640)
                initiales = "" if i == 2 else resp
            else:
                pastille, montant, initiales = PASTILLES[0], "", ""
            cellules.append({
                "pastille": pastille[0], "pastille_libelle": pastille[1],
                "montant": montant, "initiales": initiales, "courant": m == mois_courant,
            })
        lignes.append({
            "statut": statut, "statut_libelle": statut_libelle, "resp": resp,
            "numero": numero, "nom": nom, "echeance": echeance, "archive": False,
            "cellules": cellules,
        })
    lignes.append({
        "statut": "is-todo", "statut_libelle": "À faire", "resp": "JB", "numero": "0987",
        "nom": "Ancienne SCI du Vallon", "echeance": "15", "archive": True,
        "cellules": [{"pastille": "non-concerne", "pastille_libelle": "Non concerné",
                      "montant": "", "initiales": "", "courant": m == mois_courant}
                     for m in range(12)],
    })
    return lignes


@superutilisateur_requis
def theme(request):
    """Planche de référence du nouveau thème (docs/theme.md), avec de fausses données."""
    from dossiers.templatetags.theme import ICONES

    mois_courant = timezone.localdate().month - 1
    return render(request, "administration/theme.html", {
        "mois": [{"nom": nom, "courant": i == mois_courant} for i, nom in enumerate(MOIS_COURTS)],
        "lignes": _lignes_de_demonstration(mois_courant),
        "pastilles": PASTILLES,
        "cellules_colorees": CELLULES_COLOREES,
        "icones": sorted(ICONES),
        "couleurs_base": [
            "marine", "marine-hover", "marine-soft", "text", "text-2", "muted", "faint",
            "page", "card", "head", "hover", "current-col", "line", "line-soft",
            "field-line", "neutral-soft",
        ],
        # (nom, classe de badge, variables texte / fond pâle / fort)
        "etats": [
            ("ok", "ok", ["ok-text", "ok-soft", "ok-strong"]),
            ("attente", "wait", ["wait-text", "wait-soft", "wait-strong"]),
            ("relance", "warn", ["warn-text", "warn-soft", "warn-strong"]),
            ("bloqué", "bad", ["bad-text", "bad-soft", "bad-strong"]),
            ("neutre", "neutral", ["neutral-text", "neutral-pale", "neutral-strong"]),
        ],
    })
