"""Régime TVA d'un client : une seule règle (Suivi comptable 4.4, ECF 4.5a).

Le régime affiché est celui du DERNIER TVAClientAnnee du client (année la plus
récente) : Mensuel, Trimestriel, Annuel, Franchise, Exo ; « — » sinon.
"""

from dossiers.models import TVAClientAnnee

LIBELLES_REGIME_TVA = {
    "CA3M": "Mensuel",
    "CA3T": "Trimestriel",
    "CA12": "Annuel",
    "FR": "Franchise",
    "EXO": "Exo",
}


def regimes_tva(ids):
    """{id du client: libellé du régime TVA} d'après son dernier TVAClientAnnee, en une requête."""
    regimes = {}
    inscriptions = (TVAClientAnnee.objects.filter(client_id__in=ids)
                    .select_related("module")
                    .order_by("client_id", "-annee__annee", "-pk")
                    .only("client_id", "module__type"))
    for tca in inscriptions:
        if tca.client_id not in regimes:
            regimes[tca.client_id] = LIBELLES_REGIME_TVA.get(tca.module.type, "—")
    return regimes
