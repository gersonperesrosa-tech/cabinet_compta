# Phase 4.1a : statut du suivi comptable à trois valeurs (décision du cabinet,
# 03/12/2026). Remplace les cases saisie_en_cours / saisie_terminee, qui sont
# CONSERVÉES (plus lues ni écrites par le code, suppression plus tard).

from datetime import date

from django.db import migrations, models


def reprendre_les_anciennes_cases(apps, schema_editor):
    """Copie figée : remplit le nouveau statut à partir des deux anciennes cases.

    - saisie_terminee coché                 → « termine »
    - sinon saisie_en_cours coché           → « en_cours »
    - sinon                                 → « a_faire » (valeur par défaut)

    statut_mois = 01/12/2026 (date fixe, pour ne pas dépendre du jour du push)
    pour toute ligne dont le statut n'est pas « a_faire ».

    N'écrit que les deux nouveaux champs ; les anciennes cases ne sont pas
    modifiées.
    """
    SuiviComptable = apps.get_model("dossiers", "SuiviComptable")
    mois = date(2026, 12, 1)
    SuiviComptable.objects.filter(saisie_terminee=True).update(
        statut="termine", statut_mois=mois,
    )
    SuiviComptable.objects.filter(saisie_terminee=False, saisie_en_cours=True).update(
        statut="en_cours", statut_mois=mois,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('dossiers', '0029_client_date_archivage'),
    ]

    operations = [
        migrations.AddField(
            model_name='suivicomptable',
            name='statut',
            field=models.CharField(
                choices=[('a_faire', 'À faire'), ('en_cours', 'En cours'), ('termine', 'Terminé')],
                default='a_faire', max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='suivicomptable',
            name='statut_mois',
            field=models.DateField(blank=True, null=True),
        ),
        # Retour arrière : rien à faire, les RemoveField des AddField suffisent.
        migrations.RunPython(reprendre_les_anciennes_cases, migrations.RunPython.noop),
    ]
