"""Paie (cabinet) : salariés."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dossiers.audit import audit

from ..forms import SalarieForm
from ..models import Client, Salarie, VariablePaie


# ----------------------------------------------------
#   SALARIÉS (Gestion côté cabinet)
# ----------------------------------------------------


@login_required
def liste_salaries_client(request, client_id):
    client = get_object_or_404(Client, id=client_id)
    salaries = client.salaries.all().order_by("nom")

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : consultation de la liste des salariés du client {client.nom}",
        metadata={"client_id": client.id}
    )

    return render(request, "paie/salaries/liste.html", {
        "client": client,
        "salaries": salaries,
    })


@login_required
def creer_salarie(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    if request.method == "POST":
        form = SalarieForm(request.POST)
        if form.is_valid():
            salarie = form.save(commit=False)
            salarie.client = client
            salarie.save()

            # ⭐ AUDIT
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : création du salarié {salarie.nom}",
                metadata={"salarie_id": salarie.id}
            )

            return redirect("paie:cabinet_liste_salaries_client", client_id=client.id)
    else:
        form = SalarieForm()

    return render(request, "paie/salaries/creer.html", {
        "client": client,
        "form": form,
    })


@login_required
def modifier_salarie(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id)
    client = salarie.client

    if request.method == "POST":
        form = SalarieForm(request.POST, instance=salarie)
        if form.is_valid():
            form.save()

            # ⭐ AUDIT
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : modification du salarié {salarie.nom}",
                metadata={"salarie_id": salarie.id}
            )

            return redirect("paie:cabinet_liste_salaries_client", client_id=client.id)
    else:
        form = SalarieForm(instance=salarie)

    return render(request, "paie/salaries/modifier.html", {
        "client": client,
        "form": form,
        "salarie": salarie,
    })


@login_required
def sortie_salarie(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id)
    client = salarie.client

    if request.method == "POST":
        date_sortie = request.POST.get("date_sortie")

        if date_sortie:
            salarie.date_sortie = date_sortie
            salarie.actif = False
            salarie.save()

            # ⭐ AUDIT
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : sortie du salarié {salarie.nom}",
                metadata={"salarie_id": salarie.id, "date_sortie": date_sortie}
            )

        return redirect("paie:cabinet_liste_salaries_client", client_id=client.id)

    return redirect("paie:cabinet_modifier_salarie", salarie_id=salarie.id)


@login_required
@require_POST
def supprimer_salarie(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id)
    client = salarie.client

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : suppression du salarié {salarie.nom}",
        metadata={"salarie_id": salarie.id}
    )

    salarie.delete()
    return redirect("paie:cabinet_liste_salaries_client", client_id=client.id)


@login_required
def cabinet_fiche_salarie(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id)

    # ⭐ AUDIT
    audit(
        client=salarie.client,
        user=request.user,
        action=f"Cabinet : consultation de la fiche salarié {salarie.nom}",
        metadata={"salarie_id": salarie.id}
    )

    return render(request, "paie/cabinet/salaries/fiche_salarie.html", {
        "salarie": salarie
    })


@login_required
def cabinet_salarie_remunerations(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id)

    variables = VariablePaie.objects.filter(
        salarie=salarie
    ).select_related("paie_mois").order_by("-paie_mois__annee", "-paie_mois__mois")

    # ⭐ AUDIT
    audit(
        client=salarie.client,
        user=request.user,
        action=f"Cabinet : consultation des rémunérations du salarié {salarie.nom}",
        metadata={"salarie_id": salarie.id}
    )

    return render(request, "paie/cabinet/salaries/remunerations.html", {
        "salarie": salarie,
        "variables": variables,
    })
