from django import forms
from .models import Client, SuiviComptable, User


class ClientForm(forms.ModelForm):

    # Champ User ajouté explicitement pour contrôle total
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        label="Utilisateur associé",
        widget=forms.Select(attrs={"class": "form-select"})
    )

    class Meta:
        model = Client
        fields = "__all__"

        labels = {
            "numero": "Numéro interne",
            "nom": "Nom du client",
            "forme_juridique": "Forme juridique",
            "regime_imposition": "Régime d’imposition",
            "date_cloture": "Date de clôture",
            "regime_tva": "Régime TVA",
            "periodicite": "Périodicité",
            "jour_echeance_tva": "Jour échéance TVA",
            "commentaires": "Notes internes",
            "archive": "Archivé",

            # Modules
            "module_saisie": "Saisie comptable",
            "module_tva": "TVA",
            "module_cfe": "CFE",
            "module_cvae": "CVAE",
            "module_tvs": "TVS",
            "module_cloture": "Clôture",
            "module_dividendes": "Dividendes",
            "module_social": "Social",
            "module_ir": "IR personnel",
            "module_suivi_mission": "Suivi mission et LAB",
            "module_paie": "Module Paie",
        }

        widgets = {
            # Champs classiques
            "numero": forms.NumberInput(attrs={"class": "form-control"}),
            "nom": forms.TextInput(attrs={"class": "form-control"}),
            "forme_juridique": forms.TextInput(attrs={"class": "form-control"}),

            "regime_imposition": forms.Select(attrs={"class": "form-select"}),
            "date_cloture": forms.TextInput(attrs={"class": "form-control"}),

            "regime_tva": forms.Select(attrs={"class": "form-select"}),
            "periodicite": forms.Select(attrs={"class": "form-select"}),

            "jour_echeance_tva": forms.NumberInput(attrs={"class": "form-control"}),

            "commentaires": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "archive": forms.CheckboxInput(attrs={"class": "form-check-input"}),

            # Modules
            "module_saisie": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_tva": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_cfe": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_cvae": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_tvs": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_cloture": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_dividendes": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_social": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_ir": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_suivi_mission": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "module_paie": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

class SuiviComptableForm(forms.ModelForm):
    class Meta:
        model = SuiviComptable
        fields = [
            "date_maj_compta",
            "dernier_mois_traite",
            "saisi_par",
            "verifie",
	    "commentaire",
        ]

        widgets = {
            "date_maj_compta": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),
            "dernier_mois_traite": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Ex : Janvier 2025"
            }),
            "saisi_par": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nom de la personne"
            }),
            "verifie": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }





from django import forms
from django.contrib.auth.models import User

class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
        }


from django import forms
from .models import NotificationEmail

class NotificationEmailForm(forms.ModelForm):
    class Meta:
        model = NotificationEmail
        fields = ["event", "email"]

        widgets = {
            "event": forms.Select(attrs={"class": "form-select"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "exemple@cabinet.com"}),
        }


from django import forms
from .models import SeuilFiscal

class SeuilFiscalForm(forms.ModelForm):

    MODULE_CHOICES = [
        ("IS", "Impôt sur les sociétés (IS)"),
        ("CFE", "Cotisation Foncière des Entreprises (CFE)"),
        ("CVAE", "Cotisation sur la Valeur Ajoutée (CVAE)"),
        ("TVS", "Taxe sur les Véhicules de Société (TVS)"),
        ("DESDEB", "Déclarations DES/DEB"),
        ("DIVIDENDES", "Dividendes"),
    ]

    CODE_CHOICES = [
        ("N_1", "Montant N‑1"),
        ("ACOMPTE", "Acompte"),
        ("SOLDE", "Solde"),
        ("TOTAL", "Total"),
        ("MONTANT", "Montant"),
        ("SEUIL", "Seuil général"),
    ]

    module = forms.ChoiceField(
        choices=MODULE_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    code = forms.ChoiceField(
        choices=CODE_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    valeur = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "Ex : 3000"
        })
    )

    class Meta:
        model = SeuilFiscal
        fields = ["module", "code", "valeur"]
