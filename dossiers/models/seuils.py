"""Seuils fiscaux."""

from django.db import models


# -------------------------------
#   CONFIGURATIONS DES SEUILS
# -------------------------------

class SeuilFiscal(models.Model):
    module = models.CharField(max_length=50)   # ex: "IS", "CFE", "CVAE"
    code = models.CharField(max_length=50)     # ex: "ACOMPTE", "SOLDE", "TOTAL"
    valeur = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        unique_together = ('module', 'code')
        verbose_name = "Seuil fiscal"
        verbose_name_plural = "Seuils fiscaux"

    def __str__(self):
        return f"{self.module} - {self.code} : {self.valeur}"
