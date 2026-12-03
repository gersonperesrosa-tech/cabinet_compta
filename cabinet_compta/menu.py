"""Menu latéral du nouveau thème : UNE définition pour les trois rôles.

Chaque lien donne son libellé, son icône (nom de dossiers/templatetags/theme.py),
son nom d'URL et, s'il y a lieu, les autres pages où il apparaît actif. Les
droits viennent de cabinet_compta/acces.py : un lien que l'utilisateur ne peut
pas ouvrir n'est pas affiché. L'élément actif est choisi ici, côté serveur.

Utilisé par templates/layout/app.html (templatetag {% menu_lateral %}).
"""

from dataclasses import dataclass

from django.urls import reverse

from cabinet_compta import acces


# Paramètre d'adresse ajouté au lien
ANNEE_FISCALE = "annee_fiscale"   # argument : id de l'année fiscale en cours
ANNEE_CLOTURE = "annee_cloture"   # ?annee= : dernière année de clôture


@dataclass(frozen=True)
class Lien:
    libelle: str
    icone: str
    url: str
    actif_aussi: tuple = ()        # autres noms d'URL où ce lien est actif
    parametre: str | None = None   # ANNEE_FISCALE ou ANNEE_CLOTURE
    superuser: bool = False        # réservé au superutilisateur

    @property
    def noms_actifs(self):
        return (self.url, *self.actif_aussi)


@dataclass(frozen=True)
class Section:
    titre: str | None
    liens: tuple


MENU_CABINET = (
    Section(None, (
        Lien("Tableau de bord", "accueil", "user_space", ("dashboard",)),
    )),
    Section("Comptabilité", (
        Lien("Suivi comptable", "livre", "liste_suivi_comptable",
             ("suivi_comptable", "reset_suivi_comptable")),
    )),
    Section("Clients", (
        Lien("Clients", "utilisateurs", "liste_clients",
             ("fiche_client", "client_hub", "client_search", "ajouter_client",
              "client_notes", "view_note", "edit_note")),
        Lien("Dossier permanent", "dossier", "dp_gestion", ("dp_saisie",)),
        Lien("Archives", "archive", "archives_clients"),
    )),
    Section("Fiscal", (
        Lien("TVA mensuelle (CA3M)", "recu", "tva_gestion_ca3m", ("tva_saisie_ca3m",)),
        Lien("TVA trimestrielle (CA3T)", "recu", "tva_gestion_ca3t", ("tva_saisie_ca3t",)),
        Lien("TVA annuelle (CA12)", "recu", "tva_gestion_ca12", ("tva_saisie_ca12",)),
        Lien("TVA franchise", "recu", "tva_gestion_fr", ("tva_franchise",)),
        Lien("TVA exonérés", "recu", "tva_gestion_exo", ("tva_exoneres",)),
        Lien("IS", "banque", "is_gestion", ("is_saisie",), ANNEE_FISCALE),
        Lien("CFE", "batiment", "cfe_gestion", ("cfe_saisie",), ANNEE_FISCALE),
        Lien("CVAE", "graphique", "cvae_gestion", ("cvae_saisie",), ANNEE_FISCALE),
        Lien("TVS", "voiture", "tvs_gestion", ("tvs_saisie",), ANNEE_FISCALE),
        Lien("DES/DEB", "globe", "desdeb_gestion", ("desdeb_saisie",), ANNEE_FISCALE),
        Lien("Dividendes", "pieces", "dividendes_gestion", ("dividendes_saisie",), ANNEE_FISCALE),
        Lien("URSSAF mensuel", "bouclier", "urssaf_mensuel_gestion",
             ("urssaf_mensuel_saisie",), ANNEE_FISCALE),
        Lien("URSSAF trimestriel", "bouclier", "urssaf_trimestriel_gestion",
             ("urssaf_trimestriel_saisie",), ANNEE_FISCALE),
    )),
    Section("Social", (
        Lien("Clients paie", "utilisateurs", "paie:cabinet_clients_paie",
             ("paie:cabinet_dashboard", "paie:cabinet_liste_salaries_client",
              "paie:cabinet_creer_salarie", "paie:cabinet_modifier_salarie",
              "paie:cabinet_fiche_salarie", "paie:cabinet_salarie_remunerations",
              "paie:liste_mois_client", "paie:variables_paie_salaries",
              "paie:cabinet_saisie_variables_salarie")),
        Lien("Gestion de la paie", "liste", "paie:cabinet_suivi_annuel"),
        Lien("Facturation sociale", "euro", "facturation_sociale:gestion"),
        Lien("Saisie des prestations", "plus", "facturation_sociale:saisie",
             ("facturation_sociale:prestations_par_client",)),
        Lien("Configurations", "reglages", "facturation_sociale:configurations",
             ("facturation_sociale:prestataires", "facturation_sociale:modifier_prestataire",
              "facturation_sociale:tarifs_prestataires",
              "facturation_sociale:modifier_tarif_prestataire")),
    )),
    Section("Clôture", (
        Lien("Suivi Clôture", "grille", "tableau_experimental_cloture", (), ANNEE_CLOTURE),
        Lien("Juridique", "balance", "suivi_juridique", (), ANNEE_CLOTURE),
    )),
    Section("Gestion", (
        Lien("Modules TVA", "calques", "tva_annees",
             ("tva_modules_annee", "tva_clients_module", "tva_historique_client")),
        Lien("Modules fiscaux", "calques", "fiscal_annees",
             ("fiscal_modules", "fiscal_clients_module")),
        Lien("Inscriptions clôture", "coches", "cloture_create",
             ("cloture_home", "cloture_detail", "cloture_add_clients")),
        Lien("Administration", "engrenage", "admin_dashboard",
             ("admin_users_list", "admin_user_add", "admin_user_edit",
              "admin_groups_list", "admin_group_edit", "email_logs_list",
              "etat_donnees", "admin_theme", "seuils_list", "seuils_add",
              "seuils_edit", "notification_email_settings"),
             superuser=True),
    )),
)

MENU_CLIENT = (
    Section(None, (
        Lien("Accueil", "accueil", "paie:paie_client_dashboard"),
    )),
    Section("Paie", (
        Lien("Salariés", "utilisateurs", "paie:client_salaries",
             ("paie:client_fiche_salarie", "paie:client_salarie_remunerations")),
        Lien("Mois de paie", "calendrier", "paie:client_liste_mois",
             ("paie:client_mois_detail", "paie:client_variables_salarie")),
    )),
)

MENU_PARTENAIRE = (
    Section(None, (
        Lien("Accueil", "accueil", "paie:partenaire_dashboard"),
    )),
    Section("Paie", (
        Lien("Clients", "utilisateurs", "paie:partenaire_liste_clients",
             ("paie:partenaire_mois_client", "paie:partenaire_variables_mois",
              "paie:partenaire_detail_salarie_mois")),
    )),
)

MENUS = {
    "cabinet": MENU_CABINET,
    "client": MENU_CLIENT,
    "partenaire": MENU_PARTENAIRE,
}

LIBELLES_ROLE = {
    "cabinet": "Cabinet",
    "client": "Client",
    "partenaire": "Partenaire",
}


def role(user):
    """« cabinet », « client », « partenaire » ou None, dans l'ordre d'acces.accueil."""
    if not user.is_authenticated:
        return None
    if acces.est_cabinet(user):
        return "cabinet"
    if acces.est_client(user):
        return "client"
    if acces.est_partenaire(user):
        return "partenaire"
    return None


def libelle_role(user):
    if user.is_superuser:
        return "Administrateur"
    return LIBELLES_ROLE.get(role(user), "")


def autorise(lien, user):
    if lien.superuser:
        return user.is_superuser
    return acces.peut_ouvrir(user, lien.url)


class _Annees:
    """Années utilisées dans les liens, lues en base une seule fois, au besoin."""

    def __init__(self, request):
        self.request = request
        self._valeurs = {}

    def __getitem__(self, parametre):
        if parametre not in self._valeurs:
            # Mêmes règles que les context processors de l'ancien menu.
            if parametre == ANNEE_FISCALE:
                from dossiers.context_processors import last_fiscal_year
                valeur = last_fiscal_year(self.request)["last_year"]
            else:
                from cabinet_compta.context_processors import latest_cloture_year
                valeur = latest_cloture_year(self.request)["latest_cloture_year"]
            self._valeurs[parametre] = valeur
        return self._valeurs[parametre]


def adresse(lien, annees):
    """L'adresse du lien, ou None si elle ne peut pas être construite."""
    if lien.parametre == ANNEE_FISCALE:
        annee = annees[ANNEE_FISCALE]
        if annee is None:
            return None  # aucune année fiscale créée : pas de page à ouvrir
        return reverse(lien.url, args=[annee])
    href = reverse(lien.url)
    if lien.parametre == ANNEE_CLOTURE and annees[ANNEE_CLOTURE]:
        href += f"?annee={annees[ANNEE_CLOTURE]}"
    return href


def construire_menu(request):
    """{"role", "accueil", "sections": [{"titre", "liens": [{libelle, icone, href, actif}]}]}"""
    user = request.user
    r = role(user)
    if r is None:
        return {"role": None, "accueil": reverse("login"), "sections": []}

    match = getattr(request, "resolver_match", None)
    vue = match.view_name if match else None
    annees = _Annees(request)
    actif_trouve = False
    sections = []
    for section in MENUS[r]:
        liens = []
        for lien in section.liens:
            if not autorise(lien, user):
                continue
            href = adresse(lien, annees)
            if href is None:
                continue
            actif = not actif_trouve and vue in lien.noms_actifs
            actif_trouve = actif_trouve or actif
            liens.append({
                "libelle": lien.libelle,
                "icone": lien.icone,
                "href": href,
                "actif": actif,
            })
        if liens:
            sections.append({"titre": section.titre, "liens": liens})
    return {"role": r, "accueil": reverse(acces.accueil(user)), "sections": sections}
