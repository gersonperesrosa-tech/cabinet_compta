"""Statut du suivi comptable d'un client : une seule règle pour tout le logiciel.

Le statut (À faire / En cours / Terminé) est choisi dans la fiche du suivi
comptable. Il se lit sur le DERNIER suivi du client (année la plus récente,
derniers_suivis), quelle que soit l'année affichée par la page (4.4). Il est MENSUEL : il ne vaut que pour le mois où il a été posé
(SuiviComptable.statut_mois). Dès le mois suivant, il s'affiche « À faire »,
quelle que soit l'année du suivi (décision du cabinet, 03/12/2026 : en janvier,
on continue parfois le suivi de l'année précédente). Aucune tâche programmée :
la règle est appliquée à la lecture.

Toute page qui affiche ce statut passe par ce module, jamais par les champs.
"""

from django.utils import timezone

from dossiers.models import SuiviComptable

A_FAIRE = SuiviComptable.A_FAIRE
EN_COURS = SuiviComptable.EN_COURS
TERMINE = SuiviComptable.TERMINE

LIBELLES = dict(SuiviComptable.STATUTS)

# Classe d'état de l'icône .suivi-doc du thème (docs/theme.md § 5, 4.5c)
CLASSES_ICONE = {A_FAIRE: "is-todo", EN_COURS: "is-doing", TERMINE: "is-done"}


def mois_courant(aujourd_hui=None):
    """Premier jour du mois en cours (fuseau Europe/Paris)."""
    jour = aujourd_hui or timezone.localdate()
    return jour.replace(day=1)


def statut_affiche(suivi, aujourd_hui=None):
    """Statut à afficher pour une ligne SuiviComptable (ou None : pas de suivi)."""
    if suivi is None or suivi.statut not in (EN_COURS, TERMINE):
        return A_FAIRE
    if suivi.statut_mois != mois_courant(aujourd_hui):
        return A_FAIRE
    return suivi.statut


def derniers_suivis(clients, champs=None):
    """Dernier suivi de chaque client (année la plus récente), en une requête :
    {id du client: SuiviComptable}. Un client sans suivi est absent du résultat.

    `clients` : des Client, des identifiants, ou un QuerySet de l'un ou l'autre.
    champs : liste de champs à charger (only), tous par défaut.
    Seule règle du logiciel pour « le dernier suivi » (statut, CA actuel, page
    du suivi comptable, hub client, tableau de bord).
    """
    ids = [getattr(c, "pk", c) for c in clients]
    suivis = SuiviComptable.objects.filter(client_id__in=ids).order_by("client_id", "-annee", "-pk")
    if champs:
        suivis = suivis.only("client_id", "annee", *champs)
    resultat = {}
    for suivi in suivis:
        resultat.setdefault(suivi.client_id, suivi)
    return resultat


def dernier_suivi(client):
    """Dernier suivi d'un client (année la plus récente), ou None."""
    return SuiviComptable.objects.filter(client=client).order_by("-annee", "-pk").first()


def statut_suivi_comptable(client, aujourd_hui=None):
    """« a_faire », « en_cours » ou « termine » pour un client (dernier suivi)."""
    return statut_affiche(dernier_suivi(client), aujourd_hui)


def statuts_suivi_comptable(clients, aujourd_hui=None):
    """Version groupée, en une requête : {id du client: statut}.

    `clients` : des Client, des identifiants, ou un QuerySet de l'un ou l'autre.
    Un client sans suivi est « a_faire ».
    """
    ids = [getattr(c, "pk", c) for c in clients]
    par_client = derniers_suivis(ids, champs=("statut", "statut_mois"))
    return {i: statut_affiche(par_client.get(i), aujourd_hui) for i in ids}


def statuts_colonne(clients, aujourd_hui=None):
    """Statut de la 1re colonne des pages de gestion (4.5b) : {id du client: statut ou None}.

    None = pas de suivi comptable : la case « Saisie comptable » (module_saisie)
    du client est décochée ; la cellule reste vide (composants/statut_suivi.html).
    Cette règle passe avant celle de l'archivage. Seule règle du logiciel pour
    « sans suivi comptable ».

    `clients` : des Client déjà chargés (module_saisie lu sur l'objet) : une
    seule requête pour tout le tableau, comme statuts_suivi_comptable.
    """
    clients = list(clients)
    statuts = statuts_suivi_comptable([c for c in clients if c.module_saisie], aujourd_hui)
    return {c.pk: statuts.get(c.pk) for c in clients}


def compter_statuts(suivis, aujourd_hui=None):
    """Nombre de suivis par statut affiché : {a_faire: n, en_cours: n, termine: n}."""
    compte = {A_FAIRE: 0, EN_COURS: 0, TERMINE: 0}
    for suivi in suivis:
        compte[statut_affiche(suivi, aujourd_hui)] += 1
    return compte


def nouveau_statut(suivi, statut_choisi, aujourd_hui=None):
    """Enregistre le statut choisi dans la fiche (sans sauvegarder la ligne).

    Rien ne change si le choix est celui déjà affiché. Sinon le statut est posé
    pour le mois en cours. Comparer au statut AFFICHÉ (et non enregistré) permet
    de reposer « Terminé » ce mois-ci sur un « Terminé » d'un mois précédent.
    Renvoie True si la ligne a changé.
    """
    if statut_choisi not in LIBELLES:
        return False
    if statut_choisi == statut_affiche(suivi, aujourd_hui):
        return False
    suivi.statut = statut_choisi
    suivi.statut_mois = mois_courant(aujourd_hui)
    return True
