"""Suivi comptable."""

from django.db import models

from .clients import Client


class SuiviComptable(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    annee = models.IntegerField()

    date_maj_compta = models.DateField(null=True, blank=True)
    dernier_mois_traite = models.CharField(max_length=20, null=True, blank=True)
    periode_traitement = models.CharField(max_length=50, null=True, blank=True)
    verifie = models.BooleanField(default=False)
    saisi_par = models.CharField(max_length=100, null=True, blank=True)

    commentaire = models.TextField(null=True, blank=True)

    # 🔥 NOUVEAUX CHAMPS
    ca_actuel = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    saisie_en_cours = models.BooleanField(default=False)
    saisie_terminee = models.BooleanField(default=False)

    class Meta:
        unique_together = ('client', 'annee')
        verbose_name = "Suivi comptable"
        verbose_name_plural = "Suivis comptables"

    def __str__(self):
        return f"{self.client.nom} – {self.annee}"
