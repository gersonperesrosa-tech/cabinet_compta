"""Modules fiscaux : URSSAF, IS, CFE, CVAE, TVS, DES/DEB, dividendes, DP."""

from django.db import models

from .clients import Client


# -------------------------------------------------------
# MODULE FICAL
# -------------------------------------------------------


class ModuleFiscal(models.Model):
    nom = models.CharField(max_length=50, unique=True)  # IS, CFE, CVAE, TVS, DESDEB, Dividendes

    def __str__(self):
        return self.nom

class AnneeFiscale(models.Model):
    annee = models.IntegerField(unique=True)

    def __str__(self):
        return str(self.annee)

class ClientModuleFiscal(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    module = models.ForeignKey(ModuleFiscal, on_delete=models.CASCADE)
    annee = models.ForeignKey(AnneeFiscale, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("client", "module", "annee")

    def __str__(self):
        return f"{self.client.nom} – {self.module.nom} – {self.annee.annee}"

# -------------------------------------------------------
# MODULE URSSAF MENSUELLE
# -------------------------------------------------------

class URSSAFMensuelle(models.Model):

    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="urssaf_mensuelle"
    )

    URSSAF_STATUTS = [
        ("BLANC", "Blanc"),
        ("ORANGE", "A envoyer client"),
        ("JAUNE", "Envoyé client"),
        ("VERT_CLAIR", "Télétransmis"),
        ("VERT_FONCE", "Accepté"),
        ("ROUGE", "Rejeté"),
        ("NA", "N/A"),
    ]

    urssaf_janvier = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_janvier = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_fevrier = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_fevrier = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_mars = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_mars = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_avril = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_avril = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_mai = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_mai = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_juin = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_juin = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_juillet = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_juillet = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_aout = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_aout = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_septembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_septembre = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_octobre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_octobre = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_novembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_novembre = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_decembre = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_decembre = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    def get_mensuels(self):
        champs = [
            ("urssaf_janvier", "statut_urssaf_janvier"),
            ("urssaf_fevrier", "statut_urssaf_fevrier"),
            ("urssaf_mars", "statut_urssaf_mars"),
            ("urssaf_avril", "statut_urssaf_avril"),
            ("urssaf_mai", "statut_urssaf_mai"),
            ("urssaf_juin", "statut_urssaf_juin"),
            ("urssaf_juillet", "statut_urssaf_juillet"),
            ("urssaf_aout", "statut_urssaf_aout"),
            ("urssaf_septembre", "statut_urssaf_septembre"),
            ("urssaf_octobre", "statut_urssaf_octobre"),
            ("urssaf_novembre", "statut_urssaf_novembre"),
            ("urssaf_decembre", "statut_urssaf_decembre"),
        ]
        return [(getattr(self, m), getattr(self, s)) for m, s in champs]

# -------------------------------------------------------
# MODULE URSSAF TRIMESTRIELLE
# -------------------------------------------------------

class URSSAFTrimestrielle(models.Model):

    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="urssaf_trimestrielle"
    )

    URSSAF_STATUTS = [
        ("BLANC", "Blanc"),
        ("ORANGE", "A envoyer client"),
        ("JAUNE", "Envoyé client"),
        ("VERT_CLAIR", "Télétransmis"),
        ("VERT_FONCE", "Accepté"),
        ("ROUGE", "Rejeté"),
        ("NA", "N/A"),
    ]

    urssaf_1tri = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_1tri = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_2tri = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_2tri = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_3tri = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_3tri = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    urssaf_4tri = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut_urssaf_4tri = models.CharField(max_length=20, choices=URSSAF_STATUTS, default="BLANC")

    def get_trimestres(self):
        return [
            (self.urssaf_1tri, self.statut_urssaf_1tri),
            (self.urssaf_2tri, self.statut_urssaf_2tri),
            (self.urssaf_3tri, self.statut_urssaf_3tri),
            (self.urssaf_4tri, self.statut_urssaf_4tri),
        ]


# -------------------------------------------------------
# NOUVEAU MODULE IS
# -------------------------------------------------------

class ISDeclaration(models.Model):

    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="is_declaration"
    )

    # Pré-remplis automatiquement (texte)
    is_n_2 = models.CharField(max_length=255, null=True, blank=True)
    is_n_1 = models.CharField(max_length=255, null=True, blank=True)

    # Acomptes (texte)
    acompte_1 = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte_1 = models.CharField(max_length=20, null=True, blank=True)

    acompte_2 = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte_2 = models.CharField(max_length=20, null=True, blank=True)

    acompte_3 = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte_3 = models.CharField(max_length=20, null=True, blank=True)

    acompte_4 = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte_4 = models.CharField(max_length=20, null=True, blank=True)

    # Solde (texte)
    solde = models.CharField(max_length=255, null=True, blank=True)
    statut_solde = models.CharField(max_length=20, null=True, blank=True)

    # Nouveau champ : Total IS (texte)
    total_is = models.CharField(max_length=255, null=True, blank=True)

    # Commentaire
    commentaire_plus_3000 = models.TextField(null=True, blank=True)

# -------------------------------------------------------
# MODULE CFE
# -------------------------------------------------------


class CFEDeclaration(models.Model):
    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="cfe_declaration"
    )

    # Montants (texte)
    cfe_n_1 = models.CharField(max_length=255, null=True, blank=True)
    acompte_cfe = models.CharField(max_length=255, null=True, blank=True)
    solde_cfe = models.CharField(max_length=255, null=True, blank=True)

    # Nouveau champ : Total CFE (texte)
    total_cfe = models.CharField(max_length=255, null=True, blank=True)

    # Statuts (mêmes que IS → pas de choices ici)
    statut_acompte = models.CharField(max_length=20, null=True, blank=True)
    statut_solde = models.CharField(max_length=20, null=True, blank=True)
    statut_1447c = models.CharField(max_length=20, null=True, blank=True)

    # Informations complémentaires
    mode_paiement = models.CharField(max_length=100, blank=True)
    degrevement = models.CharField(max_length=255, blank=True)
    formulaire_1447c = models.CharField(max_length=255, blank=True)
    commentaire_plus_3000 = models.TextField(blank=True)

    def __str__(self):
        return f"CFE {self.client_module.client.nom} – {self.client_module.annee.annee}"

# -------------------------------------------------------
# MODULE CVAE
# -------------------------------------------------------

class CVAEDeclaration(models.Model):
    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="cvae_declaration"
    )

    # Pré-remplissage automatique (texte)
    cvae_n_1 = models.CharField(max_length=255, null=True, blank=True)

    # Acompte 1 CVAE (texte)
    acompte_cvae = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte_cvae = models.CharField(max_length=20, null=True, blank=True)

    # Acompte 2 CVAE (texte)
    acompte2_cvae = models.CharField(max_length=255, null=True, blank=True)
    statut_acompte2_cvae = models.CharField(max_length=20, null=True, blank=True)

    # Solde CVAE (texte)
    solde_cvae = models.CharField(max_length=255, null=True, blank=True)
    statut_solde_cvae = models.CharField(max_length=20, null=True, blank=True)

    # Total CVAE (texte)
    total_cvae = models.CharField(max_length=255, null=True, blank=True)

    # Commentaire
    commentaire_plus_1500 = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"CVAE {self.client_module.client.nom} – {self.client_module.annee.annee}"


# -------------------------------------------------------
# MODULE TVS
# -------------------------------------------------------

class TVSDeclaration(models.Model):
    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="tvs_declaration"
    )

    # Pré-remplissage automatique (texte)
    tvs_n_1 = models.CharField(max_length=255, null=True, blank=True)

    # Indicateurs globaux
    soumis_tvs_n = models.BooleanField(default=False)
    formulaire = models.CharField(max_length=255, null=True, blank=True)

    # Total TVS (texte)
    total_tvs = models.CharField(max_length=255, null=True, blank=True)

    # Statut global (optionnel)
    statut_tvs = models.CharField(max_length=20, null=True, blank=True)

    # Commentaire global
    commentaire_global = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"TVS {self.client_module.client.nom} – {self.client_module.annee.annee}"

class TVSVehicule(models.Model):
    declaration = models.ForeignKey(
        TVSDeclaration,
        on_delete=models.CASCADE,
        related_name="vehicules"
    )

    # Informations véhicule
    marque = models.CharField(max_length=255, blank=True)
    modele = models.CharField(max_length=255, blank=True)
    immatriculation = models.CharField(max_length=50, blank=True)

    date_achat = models.DateField(null=True, blank=True)
    date_cession = models.DateField(null=True, blank=True)

    puissance_fiscale = models.CharField(max_length=50, blank=True)

    # Montant TVS (texte)
    montant_tvs = models.CharField(max_length=255, null=True, blank=True)

    # Statut (mêmes que IS)
    statut_tvs = models.CharField(max_length=20, null=True, blank=True)

    commentaire = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.immatriculation or 'Véhicule'} – TVS"


# -------------------------------------------------------
# MODULE DESDEB
# -------------------------------------------------------

class DESDEBDeclaration(models.Model):
    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="desdeclaration"
    )

    responsable = models.CharField(max_length=255, blank=True, null=True)
    retour_client = models.CharField(max_length=255, blank=True, null=True)

    # 12 mois
    ref_janvier = models.CharField(max_length=255, blank=True, null=True)
    statut_janvier = models.CharField(max_length=20, blank=True, null=True)

    ref_fevrier = models.CharField(max_length=255, blank=True, null=True)
    statut_fevrier = models.CharField(max_length=20, blank=True, null=True)

    ref_mars = models.CharField(max_length=255, blank=True, null=True)
    statut_mars = models.CharField(max_length=20, blank=True, null=True)

    ref_avril = models.CharField(max_length=255, blank=True, null=True)
    statut_avril = models.CharField(max_length=20, blank=True, null=True)

    ref_mai = models.CharField(max_length=255, blank=True, null=True)
    statut_mai = models.CharField(max_length=20, blank=True, null=True)

    ref_juin = models.CharField(max_length=255, blank=True, null=True)
    statut_juin = models.CharField(max_length=20, blank=True, null=True)

    ref_juillet = models.CharField(max_length=255, blank=True, null=True)
    statut_juillet = models.CharField(max_length=20, blank=True, null=True)

    ref_aout = models.CharField(max_length=255, blank=True, null=True)
    statut_aout = models.CharField(max_length=20, blank=True, null=True)

    ref_septembre = models.CharField(max_length=255, blank=True, null=True)
    statut_septembre = models.CharField(max_length=20, blank=True, null=True)

    ref_octobre = models.CharField(max_length=255, blank=True, null=True)
    statut_octobre = models.CharField(max_length=20, blank=True, null=True)

    ref_novembre = models.CharField(max_length=255, blank=True, null=True)
    statut_novembre = models.CharField(max_length=20, blank=True, null=True)

    ref_decembre = models.CharField(max_length=255, blank=True, null=True)
    statut_decembre = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"DESDEB {self.client_module}"

# -------------------------------------------------------
# MODULE DIVIDENDES
# -------------------------------------------------------

class DividendesDeclaration(models.Model):

    DIVIDEND_STATUTS = [
        ("BLANC", "Blanc"),
        ("ORANGE", "A envoyer client (orange)"),
        ("JAUNE", "Envoyé client (jaune)"),
        ("VERT_CLAIR", "Télétransmis (vert clair)"),
        ("VERT_FONCE", "Accepté (vert foncé)"),
        ("ROUGE", "Rejeté (rouge)"),
        ("NA", "N/A (gris)"),
    ]

    client_module = models.OneToOneField(
        ClientModuleFiscal,
        on_delete=models.CASCADE,
        related_name="dividendes_declaration"
    )

    nom = models.CharField(max_length=255, blank=True, null=True)
    montant = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    date_paiement = models.DateField(blank=True, null=True)
    date_2777d = models.DateField(blank=True, null=True)
    date_2561 = models.DateField(blank=True, null=True)

    # Nouveaux statuts
    statut_2777d = models.CharField(max_length=20, choices=DIVIDEND_STATUTS, blank=True, null=True)
    statut_2561 = models.CharField(max_length=20, choices=DIVIDEND_STATUTS, blank=True, null=True)

    annee_versement = models.CharField(max_length=10, blank=True, null=True)
    commentaires = models.TextField(blank=True, null=True)

    statut_dividendes = models.CharField(max_length=20, choices=DIVIDEND_STATUTS, blank=True, null=True)

    def __str__(self):
        return f"Dividendes {self.client_module}"

# -------------------------------------------------------
# MODULE DP
# -------------------------------------------------------

class DPDeclaration(models.Model):
    STATUS_CHOICES = [
        ("blanc", "Blanc"),
        ("orange", "Orange"),
        ("vert", "Vert"),
    ]

    client = models.OneToOneField(
        Client,
        on_delete=models.CASCADE,
        related_name="dp"
    )

    # 🔥 Nouveaux champs
    etat = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="blanc",
        blank=True,
        null=True
    )

    # Champs existants
    dossier_deontologie = models.CharField(max_length=255, blank=True, null=True)
    acceptation_lab = models.CharField(max_length=255, blank=True, null=True)
    piece_identite = models.CharField(max_length=255, blank=True, null=True)
    statut = models.CharField(max_length=255, blank=True, null=True)
    bail = models.CharField(max_length=255, blank=True, null=True)
    lettre_mission = models.CharField(max_length=255, blank=True, null=True)
    avenant = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"DP {self.client.nom}"
