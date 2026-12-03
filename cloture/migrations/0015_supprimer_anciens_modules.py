from django.db import migrations


class Migration(migrations.Migration):
    """Phase 2c, push 3 : supprime les 7 anciens modules de clôture, avec leurs
    données (décision du cabinet ; accord de Gerson requis). Irréversible pour
    les données.

    Aucun autre modèle ne pointe vers eux : supprimer chaque table retire aussi
    ses liens vers Client et ClotureAnnee, sans modifier ces tables. Aucun
    RemoveField n'est nécessaire. ClotureModuleBase est abstrait (pas de table).

    Conservés : ClotureAnnee, ClotureExperimentaleLigne (Suivi Clôture et
    Juridique) et ClotureExperimentaleCellule.
    """

    dependencies = [
        ('cloture', '0014_ligne_tableau'),
    ]

    operations = [
        migrations.DeleteModel(name='ModuleRevision'),
        migrations.DeleteModel(name='ModulePlaquettesLiasse'),
        migrations.DeleteModel(name='ModuleCA12'),
        migrations.DeleteModel(name='ModuleISCI'),
        migrations.DeleteModel(name='ModuleDeclarations'),
        migrations.DeleteModel(name='ModuleMission'),
        migrations.DeleteModel(name='ModuleJuridique'),
    ]
