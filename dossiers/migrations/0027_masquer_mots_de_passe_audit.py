"""Masque les mots de passe (et jetons CSRF) des anciennes lignes du journal d'audit.

Avant l'ajout du masquage dans AuditMiddleware, les saisies étaient
enregistrées en clair dans `metadata["POST"]`.

IRRÉVERSIBLE : les valeurs remplacées sont perdues. Le sens inverse ne fait rien.

Aucune ligne n'est supprimée ni ajoutée. Seule la colonne `metadata` des lignes
contenant un champ sensible est réécrite.
"""

from django.db import migrations

TAILLE_LOT = 500

# Version FIGÉE de `dossiers/audit_masquage.py`, copiée exprès : une migration ne
# doit pas dépendre de code applicatif qui pourra être déplacé ou modifié.
# Ne pas la remplacer par un import, ni la mettre à jour si l'application évolue.
CHAMPS_MASQUES = ("password", "mot_de_passe", "csrfmiddlewaretoken")


def masquer_champs(champs):
    """Copie de {nom du champ: valeurs}, champs sensibles remplacés par ["***"]."""
    return {
        champ: ["***"] if any(mot in champ.lower() for mot in CHAMPS_MASQUES) else valeurs
        for champ, valeurs in champs.items()
    }


def masquer_anciennes_lignes(apps, schema_editor):
    AuditLog = apps.get_model("dossiers", "AuditLog")
    journal = AuditLog.objects.using(schema_editor.connection.alias)

    a_enregistrer = []
    lignes = journal.only("id", "metadata").order_by("pk")

    for ligne in lignes.iterator(chunk_size=TAILLE_LOT):
        metadata = ligne.metadata
        if not isinstance(metadata, dict) or not isinstance(metadata.get("POST"), dict):
            continue

        post = masquer_champs(metadata["POST"])
        if post == metadata["POST"]:
            continue  # rien à masquer : la ligne n'est pas réécrite

        ligne.metadata = {**metadata, "POST": post}
        a_enregistrer.append(ligne)

        if len(a_enregistrer) >= TAILLE_LOT:
            journal.bulk_update(a_enregistrer, ["metadata"])
            a_enregistrer = []

    if a_enregistrer:
        journal.bulk_update(a_enregistrer, ["metadata"])


class Migration(migrations.Migration):

    dependencies = [("dossiers", "0026_tvadeclaration_responsable_declaration")]

    operations = [
        migrations.RunPython(masquer_anciennes_lignes, migrations.RunPython.noop),
    ]
