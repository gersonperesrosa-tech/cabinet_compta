"""Liste de tâches."""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db import models


# -------------------------------------------------------
# MODULE TODO LIST
# -------------------------------------------------------


class Todo(models.Model):

    PRIORITY_CHOICES = [
        ("low", "Faible"),
        ("normal", "Normale"),
        ("high", "Haute"),
    ]

    RECURRENCE_CHOICES = [
        ("none", "Aucune"),
        ("monthly_first", "Tous les 1er du mois"),
        ("monthly_day", "Tous les mois le jour choisi"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default="normal"
    )

    due_date = models.DateField(null=True, blank=True)

    # Pour les rappels internes
    reminder_date = models.DateTimeField(null=True, blank=True)

    # Récurrence
    recurrence_type = models.CharField(
        max_length=20,
        choices=RECURRENCE_CHOICES,
        default="none"
    )

    # Utilisé uniquement si recurrence_type = "monthly_day"
    recurrence_day = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Jour du mois pour la récurrence"
    )

    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # -------------------------------
    #   MÉTHODES UTILES
    # -------------------------------

    def is_overdue(self):
        return self.due_date and not self.done and self.due_date < date.today()

    def is_today(self):
        return self.due_date == date.today()

    def is_tomorrow(self):
        return self.due_date == date.today() + timedelta(days=1)

    def __str__(self):
        return self.title


class SubTask(models.Model):
    todo = models.ForeignKey(Todo, on_delete=models.CASCADE, related_name="subtasks")
    title = models.CharField(max_length=255)
    done = models.BooleanField(default=False)

    def __str__(self):
        return self.title
