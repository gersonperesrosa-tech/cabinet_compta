# Phase 2c : date d'archivage des clients (validée par Gerson le 03/12/2026).

from datetime import date

from django.db import migrations, models


def dater_les_clients_deja_archives(apps, schema_editor):
    """Copie figée : date les clients déjà archivés.

    Le 03/12/2026 est une date conventionnelle pour les clients archivés
    avant l'existence du champ : ils l'ont tous été en 2026 (logiciel en
    production depuis avril 2026). Fixe, pour ne pas dépendre du jour du push.

    Ne touche que le nouveau champ date_archivage, et seulement pour
    archive=True.
    """
    Client = apps.get_model("dossiers", "Client")
    Client.objects.filter(archive=True, date_archivage__isnull=True).update(
        date_archivage=date(2026, 12, 3)
    )


class Migration(migrations.Migration):

    dependencies = [
        ('dossiers', '0028_supprimer_modeles_vides'),
    ]

    operations = [
        migrations.AddField(
            model_name='client',
            name='date_archivage',
            field=models.DateField(blank=True, editable=False, null=True),
        ),
        # Retour arrière : rien à faire, le RemoveField de l'AddField suffit.
        migrations.RunPython(dater_les_clients_deja_archives, migrations.RunPython.noop),
    ]
