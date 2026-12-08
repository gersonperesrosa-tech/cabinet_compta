"""Clients : liste, fiche, archives, recherche et hub."""

from datetime import date, datetime

from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.db.models.functions import Lower
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dossiers.audit import audit
from dossiers.statut_suivi import dernier_suivi

from ..forms import ClientForm
from ..models import (
    AnneeFiscale,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
)
from .fiscal_gestion import GESTIONS_FISCALES, total_affiche


def home(request):
    return HttpResponse("Bienvenue ! Le site fonctionne.")


# ----------------------------------------------------
#   CLIENTS
# ----------------------------------------------------


@login_required
def liste_clients(request):

    # --- Sécurité d'accès ---
    if request.user.is_superuser or request.user.is_staff:
        clients = Client.objects.filter(archive=False)

    elif Client.objects.filter(user=request.user).exists():
        clients = Client.objects.filter(user=request.user, archive=False)

    else:
        return redirect("access_denied")

    # --- Préchargement optimisé ---
    annee_en_cours = datetime.now().year

    tva_annee = TVAAnnee.objects.filter(annee=annee_en_cours).first()
    fiscale_annee = AnneeFiscale.objects.filter(annee=annee_en_cours).first()

    clients = clients.prefetch_related(
        Prefetch(
            "tvaclientannee_set",
            queryset=TVAClientAnnee.objects.filter(annee=tva_annee).select_related("module"),
            to_attr="tva_actuelle"
        ),
        Prefetch(
            "clientmodulefiscal_set",
            queryset=ClientModuleFiscal.objects.filter(annee=fiscale_annee).select_related("module"),
            to_attr="fiscal_actuel"
        )
    ).order_by(Lower("nom"))


    for client in clients:
        if hasattr(client, "tva_actuelle") and client.tva_actuelle:
            module = client.tva_actuelle[0].module  # le module TVA de l'année en cours
            client.regime_tva_auto = module.type  # ex : "CA3M"
        else:
            client.regime_tva_auto = "—"

    form = ClientForm()

    return render(request, "dossiers/liste_clients.html", {
        "clients": clients,
        "annee_en_cours": annee_en_cours,
        "form": form,
    })


@login_required
def ajouter_client(request):

    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("access_denied")

    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save()

            # ⭐ AUDIT
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : création du client {client.nom}",
                metadata={"client_id": client.id}
            )

            return redirect('fiche_client', client.id)
    else:
        form = ClientForm()

    return render(request, 'dossiers/clients/ajouter_client.html', {
        'form': form
    })


@login_required
@require_POST
def restaurer_client(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    if not (request.user.is_staff or request.user.is_superuser):
        return redirect("access_denied")

    client.archive = False
    client.save()

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Cabinet : restauration du client {client.nom}",
        metadata={"client_id": client.id}
    )

    return redirect('archives_clients')


@login_required
def archives_clients(request):
    clients = Client.objects.filter(archive=True).order_by("nom")

    # ⭐ AUDIT
    audit(
        client=None,
        user=request.user,
        action="Cabinet : consultation des clients archivés",
        metadata={}
    )

    return render(request, 'dossiers/archives_clients.html', {'clients': clients})


# ----------------------------------------------------
#   FICHE CLIENT (version mise à jour avec module_paie)
# ----------------------------------------------------


@login_required
def fiche_client(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    # --- Sécurité d'accès ---
    if not (request.user.is_staff or request.user.is_superuser):
        if client.user != request.user:
            return redirect("access_denied")

    current_year = date.today().year

    # ----------------------------------------------------
    # 1) RÉGIME D’IMPOSITION (IS)
    # ----------------------------------------------------
    module_is = ClientModuleFiscal.objects.filter(
        client=client,
        module__nom="IS",
        annee__annee=current_year
    ).first()

    if module_is:
        regime_imposition_auto = "IS"
    else:
        regime_imposition_auto = None

    # ----------------------------------------------------
    # 2) RÉGIME TVA (année en cours)
    # ----------------------------------------------------
    tva_modules = TVAClientAnnee.objects.filter(
        client=client,
        annee__annee=current_year
    )

    if tva_modules.count() == 1:
        regime_tva_auto = tva_modules.first().module.type
        tva_multiple = False
    elif tva_modules.count() > 1:
        regime_tva_auto = None
        tva_multiple = True
    else:
        regime_tva_auto = None
        tva_multiple = False

    # ----------------------------------------------------
    # 3) TRAITEMENT DU FORMULAIRE
    # ----------------------------------------------------
    if request.method == "POST":
        form = ClientForm(request.POST, instance=client)

        if form.is_valid():
            client = form.save(commit=False)

            client.module_paie = "module_paie" in request.POST

            if regime_imposition_auto:
                client.regime_imposition = regime_imposition_auto

            if regime_tva_auto:
                client.regime_tva = regime_tva_auto

            client.save()

            # ⭐ AUDIT : modification du client
            audit(
                client=client,
                user=request.user,
                action=f"Cabinet : modification de la fiche client {client.nom}",
                metadata={"client_id": client.id}
            )

            return redirect("liste_clients")

    else:
        form = ClientForm(instance=client)

        # ⭐ AUDIT : consultation de la fiche client
        audit(
            client=client,
            user=request.user,
            action=f"Cabinet : consultation de la fiche client {client.nom}",
            metadata={"client_id": client.id}
        )

    # ----------------------------------------------------
    # 4) RENDER
    # ----------------------------------------------------
    return render(request, "clients/fiche_client.html", {
        "form": form,
        "client": client,
        "regime_imposition_auto": regime_imposition_auto,
        "regime_tva_auto": regime_tva_auto,
        "tva_multiple": tva_multiple,
        "current_year": current_year,
    })


# ----------------------------------------------------
#  RECHERCHE GLOBALE PAR CLIENT
# ----------------------------------------------------

@login_required
def client_search(request):
    q = request.GET.get("q", "").strip()

    if not q:
        return render(request, "dossiers/client_search.html", {"query": q})

    clients = Client.objects.filter(nom__icontains=q, archive=False)

    if clients.count() == 1:
        return redirect("client_hub", client_id=clients.first().id)

    return render(request, "dossiers/client_search.html", {
        "query": q,
        "clients": clients,
    })


@login_required
def client_hub(request, client_id):
    from datetime import date

    annee = date.today().year
    client = get_object_or_404(Client, id=client_id)

    # -------------------------
    # SUIVI COMPTABLE
    # -------------------------
    # Dernier suivi du client, quelle que soit l'année (dossiers/statut_suivi.py)
    suivi_comptable = dernier_suivi(client)

    # -------------------------
    # TVA — MODULES
    # -------------------------
    tva_modules = TVAClientAnnee.objects.filter(
        client=client,
        annee__annee=annee
    ).select_related("module")

    tva_ca3m = None
    tva_ca3t = None
    tva_ca12 = None

    for tva in tva_modules:
        if tva.module.type == "CA3M":
            tva_ca3m = TVADeclaration.objects.filter(tva_client_annee=tva).first()

        elif tva.module.type == "CA3T":
            tva_ca3t = TVADeclaration.objects.filter(tva_client_annee=tva).first()

        elif tva.module.type == "CA12":
            tva_ca12 = TVADeclaration.objects.filter(tva_client_annee=tva).first()

    # -------------------------
    # MODULES FISCAUX
    # -------------------------
    def get_fiscal_module(nom):
        module = ModuleFiscal.objects.filter(nom=nom).first()
        if not module:
            return None, None

        cmf = ClientModuleFiscal.objects.filter(
            client=client,
            module=module,
            annee__annee=annee
        ).first()

        if not cmf:
            return None, None

        mapping = {
            "IS": getattr(cmf, "is_declaration", None),
            "CFE": getattr(cmf, "cfe_declaration", None),
            "CVAE": getattr(cmf, "cvae_declaration", None),
            "TVS": getattr(cmf, "tvs_declaration", None),
            "DESDEB": getattr(cmf, "desdeclaration", None),  # ✔ CORRECT
            "Dividendes": getattr(cmf, "dividendes_declaration", None),
        }

        return cmf, mapping.get(nom)

    is_module, is_decl = get_fiscal_module("IS")
    cfe_module, cfe_decl = get_fiscal_module("CFE")
    cvae_module, cvae_decl = get_fiscal_module("CVAE")
    # Totaux IS, CFE, CVAE : même calcul que les pages de gestion (jamais total_*).
    totaux_fiscaux = {
        "is_total": total_affiche(GESTIONS_FISCALES["IS"], is_decl),
        "cfe_total": total_affiche(GESTIONS_FISCALES["CFE"], cfe_decl),
        "cvae_total": total_affiche(GESTIONS_FISCALES["CVAE"], cvae_decl),
    }
    tvs_module, tvs_decl = get_fiscal_module("TVS")
    desdeb_module, desdeb_decl = get_fiscal_module("DESDEB")
    dividendes_module, dividendes_decl = get_fiscal_module("Dividendes")

    return render(request, "dossiers/client_hub.html", {
        "client": client,
        "annee": annee,

        "suivi_comptable": suivi_comptable,

        "tva_modules": tva_modules,
        "tva_ca3m": tva_ca3m,
        "tva_ca3t": tva_ca3t,
        "tva_ca12": tva_ca12,

        "is_decl": is_decl,
        "cfe_decl": cfe_decl,
        "cvae_decl": cvae_decl,
        "tvs_decl": tvs_decl,

        "desdeb_decl": desdeb_decl,
        "dividendes_decl": dividendes_decl,
        **totaux_fiscaux,
    })


    # -------------------------
    # ARCHIVAGE
    # -------------------------

def client_archive_interdit(request):
    return render(request, "client_archive_interdit.html")
