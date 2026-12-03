"""Paie (cabinet) : variables de paie."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.db import models
from django.shortcuts import get_object_or_404, redirect, render

from dossiers.audit import audit
from dossiers.brouillon import ligne_ou_brouillon

from ..models import PaieMois, Salarie, VariablePaie


# ----------------------------------------------------
#   VARIABLES DE PAIE
# ----------------------------------------------------


@login_required
def variables_paie_salaries(request, paie_mois_id):
    paie_mois = get_object_or_404(PaieMois, id=paie_mois_id)

    # ⭐ AUDIT
    audit(
        client=paie_mois.client,
        user=request.user,
        action=f"Cabinet : consultation des variables du mois {paie_mois.mois}/{paie_mois.annee}",
        metadata={"mois_id": paie_mois.id}
    )

    date_debut_mois = date(paie_mois.annee, paie_mois.mois, 1)

    salaries = Salarie.objects.filter(
        client=paie_mois.client
    ).filter(
        models.Q(actif=True) |
        models.Q(date_sortie__isnull=True) |
        models.Q(date_sortie__gte=date_debut_mois)
    ).order_by("nom")

    variables_dict = {
        v.salarie_id: v
        for v in VariablePaie.objects.filter(paie_mois=paie_mois)
    }

    return render(request, "paie/variables/liste_salaries.html", {
        "paie_mois": paie_mois,
        "salaries": salaries,
        "variables_dict": variables_dict,
    })


@login_required
def saisie_variables_salarie(request, paie_mois_id, salarie_id):
    paie_mois = get_object_or_404(PaieMois, id=paie_mois_id)
    salarie = get_object_or_404(Salarie, id=salarie_id)

    variables = ligne_ou_brouillon(
        request, VariablePaie, paie_mois=paie_mois, salarie=salarie
    )

    if request.method == "POST":
        variables.heures_sup_25 = request.POST.get("heures_sup_25", "")
        variables.heures_sup_50 = request.POST.get("heures_sup_50", "")
        variables.primes = request.POST.get("primes", "")
        variables.conges_debut = request.POST.get("conges_debut", "")
        variables.conges_fin = request.POST.get("conges_fin", "")
        variables.absences_maladie = request.POST.get("absences_maladie", "")
        variables.absences_autres = request.POST.get("absences_autres", "")
        variables.acomptes = request.POST.get("acomptes", "")
        variables.autres_infos = request.POST.get("autres_infos", "")
        variables.save()

        # ⭐ AUDIT : modification
        audit(
            client=paie_mois.client,
            user=request.user,
            action=f"Cabinet : modification des variables du salarié {salarie.nom} pour {paie_mois.mois}/{paie_mois.annee}",
            metadata={"mois_id": paie_mois.id, "salarie_id": salarie.id}
        )

        return redirect("paie:variables_paie_salaries", paie_mois_id=paie_mois.id)

    # ⭐ AUDIT : consultation
    audit(
        client=paie_mois.client,
        user=request.user,
        action=f"Cabinet : consultation des variables du salarié {salarie.nom} pour {paie_mois.mois}/{paie_mois.annee}",
        metadata={"mois_id": paie_mois.id, "salarie_id": salarie.id}
    )

    return render(request, "paie/variables/saisie.html", {
        "paie_mois": paie_mois,
        "salarie": salarie,
        "variables": variables,
    })
