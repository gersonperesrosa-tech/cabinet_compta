"""Un utilisateur lié à des données ne peut pas être supprimé.

Supprimer un compte efface en cascade la fiche client et tout son dossier, les
notes, le kanban, la todo... On demande donc de le désactiver à la place.

Les liens sont lus dans les modèles : un nouveau champ pointant vers User est
pris en compte automatiquement.
"""

from django.contrib.auth.models import User


# Liens sans valeur : ils disparaissent avec le compte, sans rien perdre.
LIENS_TECHNIQUES = (User.groups.through, User.user_permissions.through)

LIBELLES = {
    "dossiers.ClientNote": "note(s) client",
    "dossiers.UserNote": "note(s) personnelle(s)",
    "dossiers.UserNoteCategorie": "catégorie(s) de notes",
    "dossiers.KanbanColumn": "colonne(s) kanban",
    "dossiers.KanbanCard": "carte(s) kanban",
    "dossiers.KanbanTag": "étiquette(s) kanban",
    "dossiers.Todo": "tâche(s) todo",
    "dossiers.NotificationPaieLu": "notification(s) de paie lue(s)",
    "dossiers.AuditLog": "ligne(s) du journal d'audit",
    "dossiers.ClotureClient": "ancienne(s) fiche(s) de clôture",
    "admin.LogEntry": "action(s) dans l'historique de /admin/",
}


def donnees_liees(user):
    """Liste de textes décrivant les données liées à `user`, vide s'il n'y en a pas.

    Les liens effacés en cascade comptent, mais aussi ceux qui seraient vidés
    (journal d'audit : on ne saurait plus qui a fait l'action).
    """
    textes = []
    for lien in User._meta.get_fields(include_hidden=True):
        if not lien.auto_created or lien.concrete or not (lien.one_to_one or lien.one_to_many):
            continue
        modele = lien.related_model
        if modele in LIENS_TECHNIQUES:
            continue
        objets = modele._base_manager.filter(**{lien.field.name: user})
        if modele._meta.label == "dossiers.Client":
            textes += [f"la fiche client « {client.nom} » et tout son dossier" for client in objets]
        elif nombre := objets.count():
            libelle = LIBELLES.get(modele._meta.label, modele._meta.verbose_name_plural)
            textes.append(f"{nombre} {libelle}")
    return textes


def motif_refus(user):
    """Message expliquant pourquoi `user` ne peut pas être supprimé, None s'il peut l'être."""
    textes = donnees_liees(user)
    if not textes:
        return None
    return (
        f"Suppression refusée : le compte « {user.username} » est lié à des données "
        f"({', '.join(textes)}). Rien n'a été supprimé. Désactivez ce compte à la place : "
        "administration, page Utilisateurs, bouton « Activer/Désactiver »."
    )
