"""Statut du suivi comptable d'un client : une seule règle pour tout le logiciel.

Le statut (À faire / En cours / Terminé) est choisi dans la fiche du suivi
comptable. Il est MENSUEL : il ne vaut que pour le mois où il a été posé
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

# Classe de l'icône .status du thème (docs/theme.md § 5)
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


def statut_suivi_comptable(client, annee, aujourd_hui=None):
    """« a_faire », « en_cours » ou « termine » pour un client et une année."""
    suivi = SuiviComptable.objects.filter(client=client, annee=annee).first()
    return statut_affiche(suivi, aujourd_hui)


def statuts_suivi_comptable(clients, annee, aujourd_hui=None):
    """Version groupée, en une requête : {id du client: statut}.

    `clients` : des Client, des identifiants, ou un QuerySet de l'un ou l'autre.
    Un client sans suivi pour l'année est « a_faire ».
    """
    ids = [getattr(c, "pk", c) for c in clients]
    suivis = SuiviComptable.objects.filter(client_id__in=ids, annee=annee).only(
        "client_id", "statut", "statut_mois",
    )
    par_client = {s.client_id: s for s in suivis}
    return {i: statut_affiche(par_client.get(i), aujourd_hui) for i in ids}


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
