from django.db import migrations


class Migration(migrations.Migration):
    """Supprime 10 modèles vides (phase 2a). Irréversible pour les données.

    Les modèles liés à un autre de la liste sont supprimés avant lui : aucun
    RemoveField n'est nécessaire et aucune autre table n'est modifiée.
    """

    dependencies = [
        ('dossiers', '0027_masquer_mots_de_passe_audit'),
    ]

    operations = [
        # Ancienne TVA et ancien IS
        migrations.DeleteModel(name='TVA'),
        migrations.DeleteModel(name='TVA_CA12'),
        migrations.DeleteModel(name='HistoriqueTVA'),
        migrations.DeleteModel(name='IS'),
        # Ancienne clôture (dossiers, pas l'app cloture)
        migrations.DeleteModel(name='ClotureClient'),
        migrations.DeleteModel(name='ClotureAnnee'),
        # Kanban
        migrations.DeleteModel(name='KanbanCardTag'),
        migrations.DeleteModel(name='KanbanCard'),
        migrations.DeleteModel(name='KanbanTag'),
        migrations.DeleteModel(name='KanbanColumn'),
    ]
