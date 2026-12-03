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

    ca_actuel = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    # Anciennes cases, remplacées par « statut » (phase 4.1a, migration 0030).
    # Plus lues ni écrites par le code ; supprimées plus tard, après vérification.
    saisie_en_cours = models.BooleanField(default=False)
    saisie_terminee = models.BooleanField(default=False)

    # Statut du suivi comptable, mensuel : il ne vaut que pour le mois où il a
    # été posé (statut_mois = 1er jour de ce mois). Lecture : toujours par
    # dossiers/statut_suivi.py, jamais directement.
    A_FAIRE = "a_faire"
    EN_COURS = "en_cours"
    TERMINE = "termine"
    STATUTS = [
        (A_FAIRE, "À faire"),
        (EN_COURS, "En cours"),
        (TERMINE, "Terminé"),
    ]
    statut = models.CharField(max_length=10, choices=STATUTS, default=A_FAIRE)
    statut_mois = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = ('client', 'annee')
        verbose_name = "Suivi comptable"
        verbose_name_plural = "Suivis comptables"

    def __str__(self):
        return f"{self.client.nom} – {self.annee}"
