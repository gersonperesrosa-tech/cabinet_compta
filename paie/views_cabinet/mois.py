"""Paie (cabinet) : création, validation et relance des mois."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers.audit import audit
from dossiers.models import NotificationPaie
from dossiers.notifications import (
    envoyer_notifications_bs_verifie,
    envoyer_notifications_paie,
    envoyer_relance_client,
)

from ..models import Client, PaieMois


# ----------------------------------------------------
#   CREATION DU MOIS DE PAIE
# ----------------------------------------------------

@login_required
@require_POST
def creer_mois_paie(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    today = timezone.now()
    annee = today.year
    mois = today.month

    paie_mois, created = PaieMois.objects.get_or_create(
        client=client,
        annee=annee,
        mois=mois
    )

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : création du mois {mois}/{annee}",
        metadata={"mois_id": paie_mois.id}
    )

    return redirect("paie:variables_paie_salaries", paie_mois_id=paie_mois.id)


@login_required
@require_POST
def creer_mois_suivant(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    dernier = PaieMois.objects.filter(client=client).order_by("-annee", "-mois").first()

    if not dernier:
        nouveau_mois = 1
        nouvelle_annee = timezone.now().year
    else:
        if dernier.mois == 12:
            nouveau_mois = 1
            nouvelle_annee = dernier.annee + 1
        else:
            nouveau_mois = dernier.mois + 1
            nouvelle_annee = dernier.annee

    nouveau = PaieMois.objects.create(
        client=client,
        mois=nouveau_mois,
        annee=nouvelle_annee
    )

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : création du mois {nouveau_mois}/{nouvelle_annee}",
        metadata={"mois_id": nouveau.id}
    )

    return redirect("paie:liste_mois_client", client_id=client.id)


@login_required
def valider_mois_client(request, paie_mois_id):
    paie_mois = get_object_or_404(PaieMois, id=paie_mois_id)

    if request.method == "POST":

        paie_mois.client_valide = True
        paie_mois.date_validation_client = timezone.now()
        paie_mois.save()

        # ⭐ AUDIT : validation du mois
        audit(
            client=paie_mois.client,
            user=request.user,
            action=f"Cabinet : validation du mois {paie_mois.mois}/{paie_mois.annee} pour le client",
            metadata={"mois_id": paie_mois.id}
        )

        # Calcul du mois suivant
        annee = paie_mois.annee
        mois = paie_mois.mois + 1
        if mois == 13:
            mois = 1
            annee += 1

        suivant, created = PaieMois.objects.get_or_create(
            client=paie_mois.client,
            annee=annee,
            mois=mois
        )

        # ⭐ AUDIT : création automatique du mois suivant
        audit(
            client=paie_mois.client,
            user=request.user,
            action=f"Cabinet : création automatique du mois {mois}/{annee}",
            metadata={"mois_id": suivant.id}
        )

        NotificationPaie.objects.create(
            client=paie_mois.client,
            paie_mois=paie_mois,
            lu_cabinet=False,
            lu_partenaire=False
        )

        # ⭐ AUDIT : notification envoyée
        audit(
            client=paie_mois.client,
            user=request.user,
            action=f"Cabinet : notification envoyée pour le mois {paie_mois.mois}/{paie_mois.annee}",
            metadata={"mois_id": paie_mois.id}
        )

        messages.success(
            request,
            "Mois validé. Le mois suivant a été créé automatiquement et une notification a été envoyée au cabinet."
        )

        return redirect("paie:variables_paie_salaries", paie_mois_id=paie_mois.id)

    return redirect("paie:variables_paie_salaries", paie_mois_id=paie_mois.id)


@login_required
@require_POST
def devalider_mois(request, paie_mois_id):
    paie_mois = get_object_or_404(PaieMois, id=paie_mois_id)

    paie_mois.client_valide = False
    paie_mois.date_validation_client = None
    paie_mois.bs_fait = False
    paie_mois.date_bs_fait = None
    paie_mois.dsn_faite = False
    paie_mois.date_dsn_faite = None
    paie_mois.save()

    # ⭐ AUDIT
    audit(
        client=paie_mois.client,
        user=request.user,
        action=f"Cabinet : dévalidation du mois {paie_mois.mois}/{paie_mois.annee}",
        metadata={"mois_id": paie_mois.id}
    )

    messages.success(request, "Le mois a été dévalidé. Le client peut à nouveau modifier les variables.")
    return redirect("paie:liste_mois_client", client_id=paie_mois.client.id)


@login_required
@require_POST
def relancer_mois_client(request, paie_mois_id):
    mois = get_object_or_404(PaieMois, id=paie_mois_id)

    if mois.client_valide:
        messages.warning(request, "Ce mois est déjà validé par le client.")
        return redirect("paie:liste_mois_client", client_id=mois.client.id)

    envoyer_relance_client(mois)

    # ⭐ AUDIT
    audit(
        client=mois.client,
        user=request.user,
        action=f"Cabinet : relance envoyée pour le mois {mois.mois}/{mois.annee}",
        metadata={"mois_id": mois.id}
    )

    messages.success(request, "Relance envoyée au client.")
    return redirect("paie:liste_mois_client", client_id=mois.client.id)


# ----------------------------------------------------
#  FORCER LA VALIDATION DU MOIS
# ----------------------------------------------------

@login_required
@require_POST
def forcer_validation_mois(request, paie_mois_id):
    paie_mois = get_object_or_404(PaieMois, id=paie_mois_id)

    bs_forced = False
    dsn_forced = False

    if not paie_mois.bs_fait:
        paie_mois.bs_fait = True
        paie_mois.date_bs_fait = timezone.now()
        paie_mois.bs_force = True
        bs_forced = True

    if not paie_mois.dsn_faite:
        paie_mois.dsn_faite = True
        paie_mois.date_dsn_faite = timezone.now()
        paie_mois.dsn_force = True
        dsn_forced = True

    paie_mois.save()

    # ⭐ AUDIT
    audit(
        client=paie_mois.client,
        user=request.user,
        action=f"Cabinet : validation forcée du mois {paie_mois.mois}/{paie_mois.annee}",
        metadata={
            "mois_id": paie_mois.id,
            "bs_forced": bs_forced,
            "dsn_forced": dsn_forced
        }
    )

    messages.success(request, "Validation forcée appliquée (uniquement ce qui manquait).")
    return redirect("paie:liste_mois_client", client_id=paie_mois.client.id)


# ----------------------------------------------------
#  VALIDER LE MOIS POUR LE CLIENT (AVEC DEPART DE MAILS)
# ----------------------------------------------------


@login_required
@require_POST
def valider_pour_client(request, paie_mois_id):
    mois = get_object_or_404(PaieMois, id=paie_mois_id)

    if mois.client_valide:
        messages.warning(request, "Ce mois est déjà validé par le client.")
        return redirect("paie:liste_mois_client", client_id=mois.client.id)

    mois.client_valide = True
    mois.client_valide_par_cabinet = True
    mois.date_validation_par_cabinet = timezone.now()
    mois.save()

    envoyer_notifications_paie(mois)

    # ⭐ AUDIT
    audit(
        client=mois.client,
        user=request.user,
        action=f"Cabinet : validation du mois {mois.mois}/{mois.annee} pour le client",
        metadata={"mois_id": mois.id}
    )

    messages.success(request, "Le mois a été validé pour le client et les notifications ont été envoyées.")
    return redirect("paie:liste_mois_client", client_id=mois.client.id)


@login_required
@require_POST
def paie_bs_verifie_par_cabinet(request, paie_id):
    paie = get_object_or_404(PaieMois, id=paie_id)

    paie.bs_verifie_par_cabinet = True
    paie.date_bs_verifie_par_cabinet = timezone.now()
    paie.save()

    envoyer_notifications_bs_verifie(paie)

    # ⭐ AUDIT
    audit(
        client=paie.client,
        user=request.user,
        action=f"Cabinet : BS vérifié pour le mois {paie.mois}/{paie.annee}",
        metadata={"mois_id": paie.id}
    )

    messages.success(request, "Le BS a été vérifié par le cabinet.")
    return redirect("paie:liste_mois_client", paie.client.id)
