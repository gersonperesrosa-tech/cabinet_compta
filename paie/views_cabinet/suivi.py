"""Paie (cabinet) : accueil, clients avec paie, suivi annuel, liste des mois."""

from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from dossiers.audit import audit

from ..models import Client, PaieMois


def dashboard_cabinet(request):
    return render(request, "paie/cabinet/dashboard.html")


# ----------------------------------------------------
#   CLIENTS AVEC PAIE
# ----------------------------------------------------


@login_required
def clients_paie(request):
    clients = (
        Client.objects
        .filter(module_paie=True)
        .annotate(
            nb_salaries_actifs=Count(
                "salaries",
                filter=Q(salaries__actif=True)
            )
        )
        .order_by("nom")
    )

    for c in clients:
        dernier = (
            PaieMois.objects
            .filter(client=c, bs_fait=True, dsn_faite=True)
            .order_by("-annee", "-mois")
            .first()
        )
        c.dernier_mois_traite = dernier

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action="Cabinet : consultation de la liste des clients paie",
        metadata={}
    )

    return render(request, "paie/cabinet/clients_paie.html", {
        "clients": clients,
    })


# ----------------------------------------------------
#   GESTION PAIE ANNUEL
# ----------------------------------------------------


@login_required
def cabinet_suivi_annuel(request):
    annee = request.GET.get("annee")
    if annee is None:
        annee = timezone.now().year
    else:
        annee = int(annee)

    annees = range(2023, timezone.now().year + 1)

    clients = (
        Client.objects
        .filter(module_paie=True)
        .order_by("nom")
    )

    mois_range = range(1, 13)

    for c in clients:
        suivi = []
        for m in mois_range:
            suivi.append(SimpleNamespace(
                mois=m,
                client=False,
                bs=False,
                dsn=False
            ))

        mois = PaieMois.objects.filter(client=c, annee=annee)

        for m in mois:
            item = suivi[m.mois - 1]
            item.client = m.client_valide
            item.bs = m.bs_fait
            item.dsn = m.dsn_faite
            item.bs_a_verifier = m.bs_a_verifier
            item.bs_verifie_par_cabinet = m.bs_verifie_par_cabinet

        c.suivi = suivi

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action=f"Cabinet : consultation du suivi annuel paie ({annee})",
        metadata={"annee": annee}
    )

    return render(request, "paie/cabinet/suivi_annuel.html", {
        "clients": clients,
        "annee": annee,
        "annees": annees,
        "mois_range": mois_range,
    })


# ----------------------------------------------------
#  LISTE DES MOIS DE PAIE
# ----------------------------------------------------

@login_required
def liste_mois_client(request, client_id):
    client = get_object_or_404(Client, id=client_id)
    mois_list = PaieMois.objects.filter(client=client).order_by('-annee', '-mois')

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : consultation de la liste des mois du client {client.nom}",
        metadata={"client_id": client.id}
    )

    return render(request, "paie/mois/liste_mois.html", {
        "client": client,
        "mois_list": mois_list,
    })
