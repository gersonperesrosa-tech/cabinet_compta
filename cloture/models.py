from django.db import models
from dossiers.models import Client


class ClotureAnnee(models.Model):
    annee = models.PositiveIntegerField()
    date_creation = models.DateTimeField(auto_now_add=True)
    clients = models.ManyToManyField(Client, related_name="clotures")

    def __str__(self):
        return str(self.annee)


# Stockage des tableaux « Suivi Clôture », « Juridique » et « ECF » (anciennement
# « tableau expérimental » : les noms de modèles et de tables sont gardés).
class ClotureExperimentaleLigne(models.Model):
    STATUT_NON_COMMENCE = "non_commence"
    STATUT_EN_COURS = "en_cours"
    STATUT_TERMINE = "termine"
    STATUT_CHOICES = (
        # Code en base inchangé ; affiché « À faire » (vocabulaire du thème).
        (STATUT_NON_COMMENCE, "À faire"),
        (STATUT_EN_COURS, "En cours"),
        (STATUT_TERMINE, "Terminé"),
    )

    # Un même moteur sert à trois tableaux : Suivi Clôture, Juridique et ECF.
    TABLEAU_CLOTURE = "cloture"
    TABLEAU_JURIDIQUE = "juridique"
    TABLEAU_ECF = "ecf"
    TABLEAU_CHOICES = (
        (TABLEAU_CLOTURE, "Suivi Clôture"),
        (TABLEAU_JURIDIQUE, "Juridique"),
        (TABLEAU_ECF, "ECF"),
    )

    tableau = models.CharField(
        max_length=20,
        choices=TABLEAU_CHOICES,
        default=TABLEAU_CLOTURE,
        # Aussi en base : l'ancien code encore en mémoire juste après le
        # migrate crée des lignes sans ce champ.
        db_default=TABLEAU_CLOTURE,
    )
    cloture = models.ForeignKey(
        ClotureAnnee,
        on_delete=models.CASCADE,
        related_name="lignes_experimentales",
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="lignes_cloture_experimentales",
    )
    statut_general = models.CharField(
        max_length=20,
        choices=STATUT_CHOICES,
        default=STATUT_NON_COMMENCE,
    )
    # Version optimiste : une sauvegarde d'un onglet ancien ne peut pas écraser
    # silencieusement une modification plus récente.
    version = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("cloture", "client", "tableau"),
                name="cloture_experimentale_ligne_unique_tableau",
            )
        ]
        ordering = ("client__nom",)

    def __str__(self):
        return f"{self.get_tableau_display()} — {self.client} ({self.cloture.annee})"


class ClotureExperimentaleCellule(models.Model):
    COULEUR_NONE = "none"
    COULEUR_GRAY = "gray"
    COULEUR_YELLOW = "yellow"
    COULEUR_ORANGE = "orange"
    COULEUR_LIGHT_GREEN = "light_green"
    COULEUR_DARK_GREEN = "dark_green"
    COULEUR_RED = "red"
    COULEUR_CHOICES = (
        (COULEUR_NONE, "Sans couleur / blanc"),
        (COULEUR_GRAY, "Gris"),
        (COULEUR_YELLOW, "Jaune"),
        (COULEUR_ORANGE, "Orange"),
        (COULEUR_LIGHT_GREEN, "Vert clair"),
        (COULEUR_DARK_GREEN, "Vert foncé"),
        (COULEUR_RED, "Rouge"),
    )

    ligne = models.ForeignKey(
        ClotureExperimentaleLigne,
        on_delete=models.CASCADE,
        related_name="cellules",
    )
    colonne = models.CharField(max_length=40)
    texte = models.TextField(blank=True, default="")
    couleur = models.CharField(max_length=20, choices=COULEUR_CHOICES, default=COULEUR_NONE)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("ligne", "colonne"),
                name="cloture_experimentale_cellule_unique",
            )
        ]

    def __str__(self):
        return f"{self.ligne} — {self.colonne}"
