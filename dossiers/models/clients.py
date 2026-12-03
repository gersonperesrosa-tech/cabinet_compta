"""Fiche client."""

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Client(models.Model):

    # --- Choices ---
    REGIME_IMPOSITION_CHOICES = [
        ("IS_RS", "IS – Régime simplifié"),
        ("IS_RN", "IS – Régime normal"),
        ("IR", "IR"),
        ("MICRO", "Micro"),
        ("IR_CRL", "IR (CRL)"),
    ]

    REGIME_TVA_CHOICES = [
        ('CA3M', 'CA3 mensuelle'),
        ('CA3T', 'CA3 trimestrielle'),
        ('CA12', 'CA12'),
        ('FRANCHISE', 'Franchise'),
        ('EXO', 'Exonéré'),
    ]

    PERIODICITE_CHOICES = [
        ('MENSUEL', 'Mensuel'),
        ('TRIMESTRIEL', 'Trimestriel'),
        ('ANNUEL', 'Annuel'),
        ('REGULIER', 'Régulier'),
    ]

    # --- Liaison User <-> Client ---
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="Utilisateur associé à ce client"
    )

    # --- Informations générales ---
    numero = models.IntegerField(null=True, blank=True)
    nom = models.CharField(max_length=255)
    forme_juridique = models.CharField(max_length=50)

    regime_imposition = models.CharField(
        max_length=20,
        choices=REGIME_IMPOSITION_CHOICES,
        null=True,
        blank=True
    )

    date_cloture = models.CharField(max_length=10, blank=True, null=True)

    regime_tva = models.CharField(
        max_length=20,
        choices=REGIME_TVA_CHOICES,
        blank=True,
        null=True
    )

    periodicite = models.CharField(
        max_length=20,
        choices=PERIODICITE_CHOICES,
        null=True,
        blank=True,
        verbose_name="Périodicité de la saisie",
    )

    jour_echeance_tva = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Jour du mois pour l'échéance TVA (1 à 31)"
    )

    commentaires = models.TextField(blank=True)
    archive = models.BooleanField(default=False)
    # Rempli par save() : date du jour à l'archivage, vidé à la restauration.
    # Jamais saisi (editable=False) ; affiché sur la fiche d'un client archivé.
    date_archivage = models.DateField(null=True, blank=True, editable=False)

    # --- Modules activés ---
    module_saisie = models.BooleanField(default=False, verbose_name="Saisie comptable")
    module_tva = models.BooleanField(default=False)
    module_cfe = models.BooleanField(default=False, verbose_name="CFE")
    module_cvae = models.BooleanField(default=False, verbose_name="CVAE")
    module_tvs = models.BooleanField(default=False, verbose_name="TVS")
    module_cloture = models.BooleanField(default=False, verbose_name="Clôture")
    module_dividendes = models.BooleanField(default=False, verbose_name="Dividendes")
    module_social = models.BooleanField(default=False, verbose_name="Social")
    module_ir = models.BooleanField(default=False, verbose_name="IR personnel")
    module_suivi_mission = models.BooleanField(default=False, verbose_name="Suivi mission et LAB")

    # --- Nouveau module Paie ---
    module_paie = models.BooleanField(default=False, verbose_name="Module Paie")

    def __str__(self):
        return f"{self.numero} - {self.nom}"

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        # Un enregistrement partiel qui ne touche pas « archive » (ex. le
        # middleware qui coupe module_paie) ne change pas la date.
        if update_fields is None or "archive" in update_fields:
            if not self.archive:
                self.date_archivage = None
            else:
                deja_archive = (
                    self.pk is not None
                    and Client.objects.filter(pk=self.pk, archive=True).exists()
                )
                if not deja_archive:
                    self.date_archivage = timezone.localdate()
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "date_archivage"}
        super().save(*args, **kwargs)

    def visible_en_cloture(self, annee):
        """Règle du cabinet : un client archivé reste visible dans les tableaux
        de clôture jusqu'à l'année de son archivage incluse."""
        if not self.archive or self.date_archivage is None:
            return True
        return self.date_archivage.year >= int(annee)
