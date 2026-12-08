"""Suivi comptable : une seule page, tableau modifiable (phase 4.4, docs/theme.md § 7).

Une ligne par client non archivé ayant le module « saisie comptable ». Les
données sont celles du DERNIER suivi du client (année la plus récente,
dossiers/statut_suivi.py : derniers_suivis) ; toutes les modifications portent
sur cette ligne. Un client sans suivi a une ligne vide : la ligne SuiviComptable
est créée, pour l'année en cours, au premier enregistrement d'une cellule
seulement (jamais à l'ouverture de la page).

Saisie : composant commun (static/js/cellule.js, dossiers/cellule.py), point
d'entrée unique suivi_cellule, colonnes déclarées dans CELLULES_SUIVI.
"""

from django.contrib.auth.decorators import login_required
from django.http import HttpResponsePermanentRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from dossiers.cellule import (
    Case,
    CelluleRefusee,
    Date,
    Mois,
    Montant,
    Statut,
    Texte,
    arrondi_euro,
    date_brute,
    description_declaree,
    enregistrer,
    entier,
    format_date,
    format_montant,
    lire_donnees,
    montant_brut,
    reponse_refus,
    texte,
    verifier_cabinet,
    verifier_client_modifiable,
)
from dossiers.gestion_periodes import TRI_DATE, TRI_MOIS, TRI_NOMBRE, TRI_TEXTE, cle_alphabetique, valeur_tri
from dossiers.statut_suivi import (
    A_FAIRE,
    CLASSES_ICONE,
    EN_COURS,
    LIBELLES,
    TERMINE,
    derniers_suivis,
    nouveau_statut,
    statut_affiche,
)

from ..models import Client, SuiviComptable, TVAClientAnnee

# Régime TVA affiché : module du dernier TVAClientAnnee du client.
LIBELLES_REGIME_TVA = {
    "CA3M": "Mensuel",
    "CA3T": "Trimestriel",
    "CA12": "Annuel",
    "FR": "Franchise",
    "EXO": "Exo",
}

# Ordre des statuts : palette, cartes-filtres.
ORDRE_STATUTS = (A_FAIRE, EN_COURS, TERMINE)


def clients_suivis():
    """Clients de la page : non archivés, module « saisie comptable » activé."""
    return Client.objects.filter(archive=False, module_saisie=True)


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


def indicateurs_suivi(statuts):
    """Nombres des cartes-filtres : {tous, termine, en_cours, a_faire}.

    statuts : {id du client: statut affiché}. Même fonction pour la page et pour
    la réponse de suivi_cellule (cellule.js, data-indicateur).
    """
    compte = {"tous": len(statuts), A_FAIRE: 0, EN_COURS: 0, TERMINE: 0}
    for statut in statuts.values():
        compte[statut] += 1
    return compte


def indicateurs_de_la_page():
    """Indicateurs relus en base après un enregistrement (mêmes clients que la page)."""
    ids = list(clients_suivis().values_list("pk", flat=True))
    suivis = derniers_suivis(ids, champs=("statut", "statut_mois"))
    return indicateurs_suivi({i: statut_affiche(suivis.get(i)) for i in ids})


# ----------------------------------------------------
#   PAGE
# ----------------------------------------------------

def _texte(valeur):
    return "" if valeur is None else str(valeur)


def _ligne(client, suivi, regime):
    """Valeurs affichées d'une ligne (client sans suivi : cellules vides)."""
    statut = statut_affiche(suivi)
    maj = suivi.date_maj_compta if suivi else None
    mois = (suivi.dernier_mois_traite or "") if suivi else ""
    ca = suivi.ca_actuel if suivi else None
    ca_affiche = format_montant(arrondi_euro(ca)) if ca is not None else ""
    echeance = _texte(client.jour_echeance_tva)
    periodicite = client.get_periodicite_display() or ""
    return {
        "client": client,
        "recherche": f"{client.nom} {client.numero or ''}",
        "statut": statut,
        "statut_classe": CLASSES_ICONE[statut],
        "statut_libelle": LIBELLES[statut],
        "numero": _texte(client.numero),
        "periodicite": periodicite,
        "forme": client.forme_juridique or "",
        "cloture": client.date_cloture or "",
        "regime": regime,
        "echeance": echeance,
        "maj": format_date(maj),
        "maj_brut": date_brute(maj),
        "mois": mois,
        "saisi_par": (suivi.saisi_par or "") if suivi else "",
        "verifie": bool(suivi and suivi.verifie),
        "ca": ca_affiche,
        "ca_brut": montant_brut(ca),
        "commentaire": (suivi.commentaire or "") if suivi else "",
        "tri": {
            "periodicite": valeur_tri(periodicite, TRI_TEXTE),
            "forme": valeur_tri(client.forme_juridique, TRI_TEXTE),
            "cloture": valeur_tri(client.date_cloture, TRI_DATE),
            "regime": valeur_tri(regime if regime != "—" else "", TRI_TEXTE),
            "echeance": valeur_tri(echeance, TRI_NOMBRE),
            "maj": valeur_tri(format_date(maj), TRI_DATE),
            "mois": valeur_tri(mois, TRI_MOIS),
            "ca": valeur_tri(ca_affiche, TRI_NOMBRE),
        },
    }


@login_required
def liste_suivi_comptable(request):
    """Page unique du suivi comptable. Nombre de requêtes fixe ; rien n'est écrit."""
    clients = sorted(clients_suivis(), key=lambda c: (cle_alphabetique(c.nom), c.pk))
    ids = [c.pk for c in clients]
    suivis = derniers_suivis(ids)
    regimes = regimes_tva(ids)
    lignes = [_ligne(c, suivis.get(c.pk), regimes.get(c.pk, "—")) for c in clients]
    indicateurs = indicateurs_suivi({l["client"].pk: l["statut"] for l in lignes})
    cartes = [
        {"valeur": "", "libelle": "Tous", "cle": "tous"},
        {"valeur": TERMINE, "libelle": "Terminés", "cle": TERMINE, "fond": "ok"},
        {"valeur": EN_COURS, "libelle": "En cours", "cle": EN_COURS, "fond": "wait"},
        {"valeur": A_FAIRE, "libelle": "À faire", "cle": A_FAIRE, "fond": "neutral"},
    ]
    for carte in cartes:
        carte["nombre"] = indicateurs[carte["cle"]]
    return render(request, "suivi/liste.html", {
        "lignes": lignes,
        "indicateurs": indicateurs,
        "cartes": cartes,
        "palette_statuts": [(code, CLASSES_ICONE[code], LIBELLES[code]) for code in ORDRE_STATUTS],
    })


def suivi_comptable_ancienne_adresse(request, client_id, annee):
    """Ancienne fiche du suivi comptable (supprimée en 4.4) → la page unique."""
    return HttpResponsePermanentRedirect(reverse("liste_suivi_comptable"))


# ----------------------------------------------------
#   SAISIE DANS LE TABLEAU
# ----------------------------------------------------

class StatutSuivi(Statut):
    """Statut du suivi comptable : comparé au statut AFFICHÉ (règle mensuelle),
    écrit par nouveau_statut (statut + statut_mois), dossiers/statut_suivi.py."""

    def lire_ligne(self, ligne):
        return statut_affiche(ligne)

    def ecrire_ligne(self, ligne, valeur):
        nouveau_statut(ligne, valeur)
        return ["statut", "statut_mois"]


STATUT_SUIVI = StatutSuivi(
    "statut",
    codes=ORDRE_STATUTS,
    normaliser=lambda code: code if code in LIBELLES else A_FAIRE,
    classe=CLASSES_ICONE.get,
    libelle=LIBELLES.get,
    nom=None,
)

# {colonne: (libellé pour l'audit, {champ envoyé par cellule.js: description})}
CELLULES_SUIVI = {
    "statut": ("statut", {"statut": STATUT_SUIVI}),
    "maj": ("MAJ compta", {"date": Date("date_maj_compta")}),
    "dernier_mois": ("dernier mois", {"mois": Mois("dernier_mois_traite")}),
    "saisi_par": ("saisi par", {"texte": Texte("saisi_par", longueur_max=100)}),
    "verifie": ("vérification", {"case": Case("verifie")}),
    "ca": ("CA actuel", {"montant": Montant("ca_actuel", centimes=True, nom=None)}),
    "commentaire": ("commentaire", {"texte": Texte("commentaire", longueur_max=500)}),
}


@login_required
@require_POST
def suivi_cellule(request):
    """Enregistre une cellule de la page du suivi comptable (docs/theme.md § 6).

    JSON : {"ligne": id du client, "colonne": ex. "dernier_mois",
    "champ": "statut" | "date" | "mois" | "texte" | "case" | "montant",
    "valeur": …, "avant": valeur affichée}. La ligne modifiée est le dernier
    suivi du client ; sans suivi, elle est créée pour l'année en cours au
    premier enregistrement (rien n'est créé si la valeur ne change pas).
    Réservé au cabinet ; client archivé ou sans module « saisie comptable »
    refusé (le middleware ne lit pas le corps JSON). Audit : dossiers/cellule.py.
    """
    try:
        verifier_cabinet(request.user)
        donnees = lire_donnees(request)
        client = Client.objects.filter(pk=entier(donnees, "ligne")).first()
        if client is None:
            raise CelluleRefusee("Client introuvable. Rechargez la page.", 404)
        verifier_client_modifiable(client)
        if not client.module_saisie:
            raise CelluleRefusee("Ce client n'a pas le module « saisie comptable ».")
        libelle_colonne, description = description_declaree(
            CELLULES_SUIVI, texte(donnees, "colonne"), texte(donnees, "champ"))

        dernier = derniers_suivis([client.pk], champs=("annee",)).get(client.pk)
        annee = dernier.annee if dernier else timezone.localdate().year
        reponse = enregistrer(
            request=request,
            donnees=donnees,
            description=description,
            modele=SuiviComptable,
            cles={"client": client, "annee": annee},
            client=client,
            verrou=Client.objects.filter(pk=client.pk),
            libelle=f"Suivi comptable {annee}, {libelle_colonne}",
        )
        reponse["indicateurs"] = indicateurs_de_la_page()
    except CelluleRefusee as erreur:
        return reponse_refus(erreur)
    return JsonResponse(reponse)
