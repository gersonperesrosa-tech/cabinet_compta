"""Module fiscal : années, modules et clients inscrits."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dossiers.audit import audit

from ..models import AnneeFiscale, Client, ClientModuleFiscal, ModuleFiscal


# ----------------------------------------------------
#   MODULE FISCAL
# ----------------------------------------------------


@login_required
def fiscal_annees(request):
    annees = AnneeFiscale.objects.all().order_by("-annee")

    if request.method == "POST":
        nouvelle_annee = request.POST.get("annee")
        if nouvelle_annee:
            obj, created = AnneeFiscale.objects.get_or_create(annee=nouvelle_annee)

            if created:
                # ⭐ AUDIT : création année fiscale
                audit(
                    client=None,
                    user=request.user,
                    action=f"Cabinet : création de l'année fiscale {nouvelle_annee}",
                    metadata={"annee": nouvelle_annee}
                )

            messages.success(request, "Année fiscale créée.")
            return redirect("fiscal_annees")

    # ⭐ AUDIT : consultation des années fiscales
    audit(
        client=None,
        user=request.user,
        action="Cabinet : consultation des années fiscales",
        metadata={}
    )

    return render(request, "fiscal/annees.html", {
        "annees": annees,
    })


@login_required
def fiscal_modules(request, annee_id):
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    modules = ModuleFiscal.objects.all().order_by("nom")

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action=f"Cabinet : consultation des modules fiscaux pour l'année {annee.annee}",
        metadata={"annee": annee.annee}
    )

    return render(request, "fiscal/modules.html", {
        "annee": annee,
        "modules": modules,
    })


@login_required
def fiscal_clients_module(request, annee_id, module_id):
    annee = get_object_or_404(AnneeFiscale, id=annee_id)
    module = get_object_or_404(ModuleFiscal, id=module_id)

    cms = ClientModuleFiscal.objects.filter(
        annee=annee,
        module=module
    ).select_related("client")

    clients_ids = cms.values_list("client_id", flat=True)
    clients_disponibles = Client.objects.exclude(id__in=clients_ids).order_by("nom")

    if request.method == "POST":
        client_ids = request.POST.getlist("clients")

        for cid in client_ids:
            client = get_object_or_404(Client, id=cid)

            obj, created = ClientModuleFiscal.objects.get_or_create(
                client=client,
                module=module,
                annee=annee
            )

            if created:
                # ⭐ AUDIT : ajout client au module fiscal
                audit(
                    client=client,
                    user=request.user,
                    action=f"Cabinet : ajout du client {client.nom} au module fiscal {module.nom} ({annee.annee})",
                    metadata={"client_id": client.id, "module_id": module.id}
                )

        messages.success(
            request,
            f"{len(client_ids)} client(s) ajouté(s) au module {module.nom}."
        )
        return redirect(request.path)

    # ⭐ AUDIT : consultation des clients du module fiscal
    audit(
        client=None,
        user=request.user,
        action=f"Cabinet : consultation des clients du module fiscal {module.nom} ({annee.annee})",
        metadata={"module_id": module.id, "annee": annee.annee}
    )

    return render(request, "fiscal/clients_module.html", {
        "annee": annee,
        "module": module,
        "cms": cms,
        "clients_disponibles": clients_disponibles,
    })


@login_required
@require_POST
def fiscal_supprimer_client_module(request, cm_id):
    cm = get_object_or_404(ClientModuleFiscal, id=cm_id)
    annee_id = cm.annee.id
    module_id = cm.module.id
    client = cm.client

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : retrait du client {client.nom} du module fiscal {cm.module.nom} ({cm.annee.annee})",
        metadata={"client_id": client.id, "module_id": cm.module.id}
    )

    cm.delete()
    messages.success(request, "Client retiré du module.")

    return redirect("fiscal_clients_module", annee_id=annee_id, module_id=module_id)
