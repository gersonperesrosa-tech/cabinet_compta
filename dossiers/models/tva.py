"""Modules TVA."""

from django.db import models

from .clients import Client


# --------------------------------------------------------------------
# NOUVELLE STRUCTURE MODULES TVA
# --------------------------------------------------------------------

class TVAAnnee(models.Model):
    annee = models.IntegerField(unique=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.annee)

class TVAModule(models.Model):
    TVA_TYPES = [
        ("CA3M", "Mensuel"),
        ("CA3T", "Trimestriel"),
        ("CA12", "Annuel"),
        ("FR", "Franchise"),
        ("EXO", "Exonéré"),
    ]

    annee = models.ForeignKey(TVAAnnee, on_delete=models.CASCADE, related_name="modules")
    type = models.CharField(max_length=10, choices=TVA_TYPES)

    def __str__(self):
        return f"{self.annee.annee} – {self.get_type_display()}"


class TVAClientAnnee(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    annee = models.ForeignKey(TVAAnnee, on_delete=models.CASCADE)
    module = models.ForeignKey(TVAModule, on_delete=models.CASCADE, related_name="clients")

    class Meta:
        unique_together = ("client", "annee", "module")

    def __str__(self):
        return f"{self.client.nom} – {self.annee.annee} – {self.module}"

    @property
    def declaration(self):
        return self.declarations.first()

class TVADeclaration(models.Model):
    responsable_declaration = models.CharField(max_length=3, blank=True, default="")


    TVA_STATUTS = [
        ("BLANC", "Blanc"),
        ("ORANGE", "A envoyer client (orange)"),
        ("JAUNE", "Envoyé client (jaune)"),
        ("VERT_CLAIR", "Télétransmis (vert clair)"),
        ("VERT_FONCE", "Accepté (vert foncé)"),
        ("ROUGE", "Rejeté (rouge)"),   
        ("NA", "N/A (gris)"),
    ]

    tva_client_annee = models.ForeignKey(
        TVAClientAnnee,
        on_delete=models.CASCADE,
        related_name="declarations"
    )

    # -------------------------
    # CA3M (Mensuel)
    # -------------------------
    tva_janvier = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_janvier = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_janvier = models.CharField(max_length=3, null=True, blank=True)

    tva_fevrier = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_fevrier = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_fevrier = models.CharField(max_length=3, null=True, blank=True)

    tva_mars = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_mars = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_mars = models.CharField(max_length=3, null=True, blank=True)

    tva_avril = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_avril = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_avril = models.CharField(max_length=3, null=True, blank=True)

    tva_mai = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_mai = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_mai = models.CharField(max_length=3, null=True, blank=True)

    tva_juin = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_juin = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_juin = models.CharField(max_length=3, null=True, blank=True)

    tva_juillet = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_juillet = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_juillet = models.CharField(max_length=3, null=True, blank=True)

    tva_aout = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_aout = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_aout = models.CharField(max_length=3, null=True, blank=True)

    tva_septembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_septembre = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_septembre = models.CharField(max_length=3, null=True, blank=True)

    tva_octobre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_octobre = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_octobre = models.CharField(max_length=3, null=True, blank=True)

    tva_novembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_novembre = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_novembre = models.CharField(max_length=3, null=True, blank=True)

    tva_decembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_decembre = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_decembre = models.CharField(max_length=3, null=True, blank=True)

    # -------------------------
    # CA3T (Trimestriel)
    # -------------------------
    ca3t_t1 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_t1 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_t1 = models.CharField(max_length=3, null=True, blank=True)

    ca3t_t2 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_t2 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_t2 = models.CharField(max_length=3, null=True, blank=True)

    ca3t_t3 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_t3 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_t3 = models.CharField(max_length=3, null=True, blank=True)

    ca3t_t4 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_t4 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_t4 = models.CharField(max_length=3, null=True, blank=True)

    # -------------------------
    # CA12 (Annuel)
    # -------------------------
    tva_n_1 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    tva_acompte_1 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_acompte_1 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_acompte_1 = models.CharField(max_length=3, null=True, blank=True)

    tva_acompte_2 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_acompte_2 = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_acompte_2 = models.CharField(max_length=3, null=True, blank=True)

    tva_solde = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_solde = models.CharField(max_length=20, choices=TVA_STATUTS, default="NONE")
    user_solde = models.CharField(max_length=3, null=True, blank=True)

    commentaire_tva_plus_1000 = models.TextField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    # -------------------------------------------------------
    # MÉTHODES UTILITAIRES POUR LES TABLEAUX DE GESTION TVA
    # -------------------------------------------------------

    def get_mensuels(self):
        return [
            (self.tva_janvier, self.statut_janvier, self.user_janvier),
            (self.tva_fevrier, self.statut_fevrier, self.user_fevrier),
            (self.tva_mars, self.statut_mars, self.user_mars),
            (self.tva_avril, self.statut_avril, self.user_avril),
            (self.tva_mai, self.statut_mai, self.user_mai),
            (self.tva_juin, self.statut_juin, self.user_juin),
            (self.tva_juillet, self.statut_juillet, self.user_juillet),
            (self.tva_aout, self.statut_aout, self.user_aout),
            (self.tva_septembre, self.statut_septembre, self.user_septembre),
            (self.tva_octobre, self.statut_octobre, self.user_octobre),
            (self.tva_novembre, self.statut_novembre, self.user_novembre),
            (self.tva_decembre, self.statut_decembre, self.user_decembre),
        ]


    def get_trimestriels(self):
        return [
            (self.ca3t_t1, self.statut_t1),
            (self.ca3t_t2, self.statut_t2),
            (self.ca3t_t3, self.statut_t3),
            (self.ca3t_t4, self.statut_t4),
        ]

    def get_annuel(self):
        return {
            "n_1": self.tva_n_1,
            "acompte_1": (self.tva_acompte_1, self.statut_acompte_1),
            "acompte_2": (self.tva_acompte_2, self.statut_acompte_2),
            "solde": (self.tva_solde, self.statut_solde),
            "commentaire": self.commentaire_tva_plus_1000,
        }
