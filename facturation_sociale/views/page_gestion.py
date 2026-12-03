"""Liste de travail du mois (lecture seule)."""

from django.shortcuts import render

from ..decorators import acces_cabinet
from ..models import PrestationSociale



@acces_cabinet
def gestion(request):
    from datetime import date
    from decimal import Decimal

    # ---------------------------------------------------------
    # PÉRIODE
    # ---------------------------------------------------------

    today = date.today()

    try:
        mois = int(request.GET.get("mois", today.month))
        annee = int(request.GET.get("annee", today.year))
    except (TypeError, ValueError):
        mois = today.month
        annee = today.year

    if mois < 1 or mois > 12:
        mois = today.month

    if annee < 2000 or annee > 2100:
        annee = today.year


    mois_noms = [
        "",
        "Janvier",
        "Février",
        "Mars",
        "Avril",
        "Mai",
        "Juin",
        "Juillet",
        "Août",
        "Septembre",
        "Octobre",
        "Novembre",
        "Décembre",
    ]


    # Mois précédent
    if mois == 1:
        mois_precedent = 12
        annee_precedente = annee - 1
    else:
        mois_precedent = mois - 1
        annee_precedente = annee


    # Mois suivant
    if mois == 12:
        mois_suivant = 1
        annee_suivante = annee + 1
    else:
        mois_suivant = mois + 1
        annee_suivante = annee


    # ---------------------------------------------------------
    # PRESTATIONS DE LA PÉRIODE
    # ---------------------------------------------------------

    prestations = list(
        PrestationSociale.objects
        .filter(
            mois=mois,
            annee=annee,
        )
        .select_related(
            "client",
            "prestation",
            "prestataire",
        )
        .order_by(
            "client__nom",
            "prestation__nom",
            "prestataire__nom",
        )
    )


    # ---------------------------------------------------------
    # SYNTHÈSES (tout le mois)
    # ---------------------------------------------------------

    zero = Decimal("0.00")
    colonnes = ("total", "deja_facture", "reste", "cout", "marge")

    def cumuler(cumul, ligne):
        cumul["total"] += ligne.montant_facture
        cle = "deja_facture" if ligne.deja_facturee else "reste"
        cumul[cle] += ligne.montant_facture
        cumul["cout"] += ligne.cout_total
        cumul["marge"] += ligne.marge

    totaux = dict.fromkeys(colonnes, zero)
    clients_dict = {}
    prestations_dict = {}

    for ligne in prestations:
        client_data = clients_dict.setdefault(
            ligne.client_id,
            {"client": ligne.client, "lignes": [], **dict.fromkeys(colonnes, zero)},
        )
        prestation_data = prestations_dict.setdefault(
            ligne.prestation_id,
            {
                "prestation": ligne.prestation,
                "quantite": zero,
                **dict.fromkeys(colonnes, zero),
            },
        )

        client_data["lignes"].append(ligne)
        prestation_data["quantite"] += ligne.quantite

        for cumul in (totaux, client_data, prestation_data):
            cumuler(cumul, ligne)

    for client_data in clients_dict.values():
        client_data["statut"] = (
            "a_facturer" if client_data["reste"] > 0 else "tout_facture"
        )

    synthese_clients = list(clients_dict.values())
    nombre_clients = len(synthese_clients)
    nombre_clients_a_facturer = sum(
        item["statut"] == "a_facturer" for item in synthese_clients
    )

    synthese_prestations = sorted(
        prestations_dict.values(),
        key=lambda item: item["prestation"].nom.lower(),
    )


    # ---------------------------------------------------------
    # FILTRE (ne concerne que le tableau des clients)
    # ---------------------------------------------------------

    a_facturer = request.GET.get("a_facturer") == "1"

    if a_facturer:
        synthese_clients = [
            item for item in synthese_clients
            if item["statut"] == "a_facturer"
        ]

    # Le pied de tableau additionne les clients affichés.
    totaux_affiches = {
        colonne: sum((item[colonne] for item in synthese_clients), zero)
        for colonne in colonnes
    }


    # ---------------------------------------------------------
    # CONTEXTE
    # ---------------------------------------------------------

    context = {
        "mois": mois,
        "annee": annee,
        "mois_nom": mois_noms[mois],

        "mois_precedent": mois_precedent,
        "annee_precedente": annee_precedente,

        "mois_suivant": mois_suivant,
        "annee_suivante": annee_suivante,

        "total_prestations": totaux["total"],
        "total_deja_facture": totaux["deja_facture"],
        "total_reste": totaux["reste"],
        "total_cout": totaux["cout"],
        "total_marge": totaux["marge"],
        "nombre_clients": nombre_clients,
        "nombre_clients_a_facturer": nombre_clients_a_facturer,

        "a_facturer": a_facturer,
        "totaux_affiches": totaux_affiches,
        "synthese_clients": synthese_clients,
        "synthese_prestations": synthese_prestations,
    }

    return render(
        request,
        "facturation_sociale/gestion.html",
        context,
    )
