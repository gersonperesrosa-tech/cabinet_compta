"""Connexion, mot de passe et profil."""

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from cabinet_compta.acces import accueil, est_client, est_partenaire

from ..forms import ProfileForm


# ----------------------------------------------------
#   LOGIN
# ----------------------------------------------------


class CustomLoginView(LoginView):
    template_name = "auth/login.html"

    def get_success_url(self):
        # Un compte sans rôle est renvoyé vers la connexion par AccesMiddleware.
        return reverse_lazy(accueil(self.request.user) or "user_space")


def logout_view(request):
    logout(request)
    return redirect("login")


# ----------------------------------------------------
#   Reset Mots de Passe
# ----------------------------------------------------


class CustomPasswordChangeView(PasswordChangeView):

    def get_template_names(self):
        user = self.request.user

        # Cabinet (staff ou superuser)
        if user.is_staff or user.is_superuser:
            return ["users/change_password_cabinet.html"]

        # Partenaire
        if est_partenaire(user):
            return ["users/change_password_partenaire.html"]

        # Client
        if est_client(user):
            return ["users/change_password_client.html"]

        # fallback
        return ["users/change_password_cabinet.html"]

    success_url = reverse_lazy("password_change_done")


class CustomPasswordChangeDoneView(PasswordChangeDoneView):

    def get_template_names(self):
        user = self.request.user

        if user.is_staff or user.is_superuser:
            return ["users/change_password_done_cabinet.html"]

        if est_partenaire(user):
            return ["users/change_password_done_partenaire.html"]

        if est_client(user):
            return ["users/change_password_done_client.html"]

        return ["users/change_password_done_cabinet.html"]


# ----------------------------------------------------
#   ESPACE UTILISATEUR
# ----------------------------------------------------


@login_required
def mon_profil(request):

    user = request.user

    # Sélection du bon template selon le groupe
    if user.is_staff or user.is_superuser:
        template = "users/profil_cabinet.html"
    elif est_partenaire(user):
        template = "users/profil_partenaire.html"
    else:
        template = "users/profil_client.html"

    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            return redirect("mon_profil")
    else:
        form = ProfileForm(instance=user)

    return render(request, template, {"form": form})
