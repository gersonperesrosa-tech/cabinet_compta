"""État des données et export de sauvegarde. Tout est en lecture seule."""

import gzip
import json
from io import StringIO

from django.apps import apps
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db.models import DateTimeField, Max

from dossiers.audit_masquage import CHAMPS_MASQUES
from dossiers.models import AuditLog


APPS_DU_PROJET = ("dossiers", "paie", "cloture", "facturation_sociale", "cabinet_compta")

EXCLUSIONS_EXPORT = ("contenttypes", "auth.Permission", "sessions", "admin.LogEntry")

# Les mêmes champs que le journal d'audit, sans le jeton CSRF.
CHAMPS_MOT_DE_PASSE = tuple(c for c in CHAMPS_MASQUES if c != "csrfmiddlewaretoken")

MASQUE = "***"
VALEURS_SANS_SECRET = (None, "", [], [""], MASQUE, [MASQUE])


# ----------------------------------------------------
#   TABLEAU « ÉTAT DES DONNÉES »
# ----------------------------------------------------

def modeles_suivis():
    modeles = []
    for label in APPS_DU_PROJET:
        modeles += sorted(apps.get_app_config(label).get_models(), key=lambda m: m.__name__)
    return modeles + [User]


def derniere_date(modele):
    """Date la plus récente des champs remplis automatiquement, sinon None."""
    if modele is User:
        champs = ["date_joined"]
    else:
        champs = [
            f.name for f in modele._meta.concrete_fields
            if isinstance(f, DateTimeField) and (f.auto_now or f.auto_now_add)
        ]
    if not champs:
        return None
    maximums = modele._default_manager.aggregate(**{f"max_{c}": Max(c) for c in champs})
    return max((d for d in maximums.values() if d), default=None)


def etat_des_modeles():
    return [
        {
            "app": modele._meta.app_label,
            "modele": modele.__name__,
            "table": modele._meta.db_table,
            "nombre": modele._default_manager.count(),
            "derniere": derniere_date(modele),
        }
        for modele in modeles_suivis()
    ]


# ----------------------------------------------------
#   MOTS DE PASSE DANS LE JOURNAL D'AUDIT
# ----------------------------------------------------

def masquer_mots_de_passe(donnees):
    """Copie de `donnees` où les mots de passe sont masqués. L'original est intact."""
    if isinstance(donnees, dict):
        resultat = {}
        for cle, valeur in donnees.items():
            est_mot_de_passe = any(mot in str(cle).lower() for mot in CHAMPS_MOT_DE_PASSE)
            if est_mot_de_passe and valeur not in VALEURS_SANS_SECRET:
                resultat[cle] = [MASQUE]
            else:
                resultat[cle] = masquer_mots_de_passe(valeur)
        return resultat
    if isinstance(donnees, list):
        return [masquer_mots_de_passe(valeur) for valeur in donnees]
    return donnees


def bilan_mots_de_passe():
    """Deux nombres seulement : aucune valeur ni aucun nom ne sort d'ici."""
    lignes = 0
    utilisateurs = set()
    for user_id, metadata in AuditLog.objects.values_list("user_id", "metadata").iterator():
        if masquer_mots_de_passe(metadata) != metadata:
            lignes += 1
            if user_id is not None:
                utilisateurs.add(user_id)
    return {"lignes": lignes, "utilisateurs": len(utilisateurs)}


# ----------------------------------------------------
#   EXPORT DE SAUVEGARDE
# ----------------------------------------------------

def exporter_donnees():
    """Le contenu du fichier .json.gz, mots de passe du journal d'audit masqués."""
    sortie = StringIO()
    call_command(
        "dumpdata",
        *APPS_DU_PROJET,
        "auth.User",
        "auth.Group",
        natural_foreign=True,
        natural_primary=True,
        exclude=list(EXCLUSIONS_EXPORT),
        stdout=sortie,
    )
    objets = json.loads(sortie.getvalue())
    for objet in objets:
        if objet["model"] == "dossiers.auditlog":
            champs = objet["fields"]
            champs["metadata"] = masquer_mots_de_passe(champs["metadata"])
    return gzip.compress(json.dumps(objets).encode("utf-8"))
