"""Contrôle d'accès central, fermé par défaut.

Une URL qui n'est dans aucune des listes ci-dessous est réservée au personnel
du cabinet (is_staff ou is_superuser). Pour ouvrir une page aux clients, aux
partenaires ou à tout le monde, il faut donc ajouter son nom ici.

Les noms sont ceux de urls.py, avec le préfixe de l'app s'il existe
(« paie:client_salaries »).
"""

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from django.urls import Resolver404, resolve
from django.views.static import serve


# Sans connexion
URLS_PUBLIQUES = {
    "login",  # la racine « / », /login/ et /dossiers/login/
    "logout",
    "password_reset",
    "password_reset_done",
    "password_reset_confirm",
    "password_reset_complete",
    "cron_ping",
}

# Toute personne connectée
URLS_CONNECTES = {
    "mon_profil",
    "change_password",
    "password_change_done",
    "access_denied",
}

# Clients (groupe « client ») et personnel du cabinet : paie/views_client.py
URLS_CLIENT = {
    "paie:paie_client_dashboard",
    "paie:client_salaries",
    "paie:client_fiche_salarie",
    "paie:client_salarie_remunerations",
    "paie:client_liste_mois",
    "paie:client_creer_mois_suivant",
    "paie:client_mois_detail",
    "paie:client_valider_mois",
    "paie:client_variables_salarie",
}

# Partenaires (groupe « partenaire ») et personnel du cabinet : paie/views_partenaire.py
URLS_PARTENAIRE = {
    "paie:partenaire_dashboard",
    "paie:partenaire_liste_clients",
    "paie:partenaire_mois_client",
    "paie:partenaire_variables_mois",
    "paie:partenaire_detail_salarie_mois",
    "paie:partenaire_bs_fait",
    "paie:partenaire_dsn_faite",
    "paie:partenaire_bs_a_verifier",
    "paie:notification_lue",
}

# Les pages n'affichent que les messages portant cette étiquette (voir
# templates/acces_messages.html), pour ne pas ressortir d'anciens messages.
TAG_MESSAGE = "acces"


def est_cabinet(user):
    return user.is_staff or user.is_superuser


def est_client(user):
    return user.groups.filter(name__iexact="client").exists()


def est_partenaire(user):
    return user.groups.filter(name__iexact="partenaire").exists()


def accueil(user):
    """Nom d'URL de la page d'accueil de cet utilisateur, None s'il n'a aucun rôle."""
    if est_cabinet(user):
        return "user_space"
    if est_client(user):
        return "paie:paie_client_dashboard"
    if est_partenaire(user):
        return "paie:partenaire_dashboard"
    return None


def message_acces(request, texte):
    messages.error(request, texte, extra_tags=TAG_MESSAGE)


def peut_ouvrir(user, nom_url):
    """`user` (connecté) a-t-il le droit d'ouvrir l'URL portant ce nom ?"""
    if nom_url in URLS_PUBLIQUES or nom_url in URLS_CONNECTES:
        return True
    if est_cabinet(user):
        return True
    if nom_url in URLS_CLIENT:
        return est_client(user)
    if nom_url in URLS_PARTENAIRE:
        return est_partenaire(user)
    return False


class AccesMiddleware:
    """À placer après MessageMiddleware et avant les middlewares maison."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.refus(request) or self.get_response(request)

    def refus(self, request):
        """La redirection à renvoyer, ou None si la page est autorisée."""
        try:
            # path_info (et non path) : c'est ce que Django utilise pour choisir la vue.
            match = resolve(request.path_info)
        except Resolver404:
            return None

        # L'admin Django a déjà son propre contrôle. `serve` ne sert que les
        # fichiers statiques, en local (DEBUG).
        if "admin" in match.app_names or match.func is serve:
            return None

        if match.view_name in URLS_PUBLIQUES:
            return None

        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())

        if peut_ouvrir(request.user, match.view_name):
            return None

        page_accueil = accueil(request.user)
        if page_accueil is None:
            logout(request)
            message_acces(
                request,
                "Votre compte n'a accès à aucune page. Contactez le cabinet.",
            )
            return redirect("login")

        message_acces(request, "Vous n'avez pas accès à cette page.")
        return redirect(page_accueil)
