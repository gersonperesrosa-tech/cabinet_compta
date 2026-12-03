"""Journal d'audit."""

from django.contrib.auth.models import User
from django.db import models

from .clients import Client


# -------------------------------
#   MODULE D'AUDIT SUR ADMIN DJANGO
# -------------------------------


class AuditLog(models.Model):
    """
    Journal des actions effectuées dans le SaaS.
    Compatible avec tous les utilisateurs : cabinet, client, partenaire.
    """

    client = models.ForeignKey(
        Client,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs"
    )

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs"
    )

    app = models.CharField(
        max_length=50,
        help_text="Nom de l'application concernée (ex: paie, compta, facturation)"
    )

    action = models.CharField(
        max_length=255,
        help_text="Description courte de l'action"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    metadata = models.JSONField(
        null=True,
        blank=True,
        help_text="Données supplémentaires (ID salarié, mois, etc.)"
    )

    def __str__(self):
        return f"{self.created_at} - {self.client} - {self.action}"
