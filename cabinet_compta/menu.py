"""Menu latéral du nouveau thème : UNE définition pour les trois rôles.

Une section (titre en majuscules) contient des liens et des groupes. Un groupe
est un sous-menu dépliable : son libellé, son icône, puis ses liens (affichés
sans icône). Chaque lien donne son libellé, son nom d'URL et, s'il y a lieu,
les autres pages où il apparaît actif.

Les droits viennent de cabinet_compta/acces.py : un lien que l'utilisateur ne
peut pas ouvrir n'est pas affiché, ni un groupe vide. L'élément actif est
choisi ici, côté serveur ; le groupe qui le contient est ouvert.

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
    url: str
    actif_aussi: tuple = ()        # autres noms d'URL où ce lien est actif
    icone: str = ""                # obligatoire hors d'un groupe
    parametre: str | None = None   # ANNEE_FISCALE ou ANNEE_CLOTURE
    superuser: bool = False        # réservé au superutilisateur

    @property
    def noms_actifs(self):
        return (self.url, *self.actif_aussi)


@dataclass(frozen=True)
class Groupe:
    libelle: str
    icone: str
    liens: tuple


@dataclass(frozen=True)
class Section:
    titre: str | None
    elements: tuple                # des Lien et des Groupe


MENU_CABINET = (
    Section(None, (
        Lien("Tableau de bord", "user_space", ("dashboard",), icone="accueil"),
    )),
    Section("Comptabilité", (
        Lien("Suivi comptable", "liste_suivi_comptable",
             ("suivi_comptable", "reset_suivi_comptable"), icone="livre"),
    )),
    Section("Clients", (
        Lien("Clients", "liste_clients",
             ("fiche_client", "client_hub", "client_search", "ajouter_client",
              "client_notes", "view_note", "edit_note"), icone="utilisateurs"),
        Lien("Archives", "archives_clients", icone="archive"),
    )),
    Section("Fiscal", (
        Groupe("Déclarations TVA", "recu", (
            Lien("CA3 mensuelle", "tva_gestion_ca3m", ("tva_saisie_ca3m",)),
            Lien("CA3 trimestrielle", "tva_gestion_ca3t", ("tva_saisie_ca3t",)),
            Lien("CA12", "tva_gestion_ca12", ("tva_saisie_ca12",)),
            Lien("Franchise", "tva_gestion_fr", ("tva_franchise",)),
            Lien("Exonérés", "tva_gestion_exo", ("tva_exoneres",)),
        )),
        Groupe("Fiscalité", "banque", (
            Lien("IS", "is_gestion", ("is_saisie",), parametre=ANNEE_FISCALE),
            Lien("CFE", "cfe_gestion", ("cfe_saisie",), parametre=ANNEE_FISCALE),
            Lien("CVAE", "cvae_gestion", ("cvae_saisie",), parametre=ANNEE_FISCALE),
            Lien("TVS", "tvs_gestion", ("tvs_saisie",), parametre=ANNEE_FISCALE),
            Lien("DES/DEB", "desdeb_gestion", ("desdeb_saisie",), parametre=ANNEE_FISCALE),
            Lien("Dividendes", "dividendes_gestion", ("dividendes_saisie",),
                 parametre=ANNEE_FISCALE),
            Lien("Dossier permanent", "dp_gestion", ("dp_saisie",)),
        )),
        Groupe("URSSAF", "bouclier", (
            Lien("Mensuel", "urssaf_mensuel_gestion", ("urssaf_mensuel_saisie",),
                 parametre=ANNEE_FISCALE),
            Lien("Trimestriel", "urssaf_trimestriel_gestion", ("urssaf_trimestriel_saisie",),
                 parametre=ANNEE_FISCALE),
        )),
    )),
    Section("Social", (
        Groupe("Paie", "utilisateurs", (
            Lien("Clients paie", "paie:cabinet_clients_paie",
                 ("paie:cabinet_dashboard", "paie:cabinet_liste_salaries_client",
                  "paie:cabinet_creer_salarie", "paie:cabinet_modifier_salarie",
                  "paie:cabinet_fiche_salarie", "paie:cabinet_salarie_remunerations",
                  "paie:liste_mois_client", "paie:variables_paie_salaries",
                  "paie:cabinet_saisie_variables_salarie")),
            Lien("Gestion de la paie", "paie:cabinet_suivi_annuel"),
        )),
        Groupe("Facturation", "euro", (
            Lien("Gestion", "facturation_sociale:gestion"),
            Lien("Saisie", "facturation_sociale:saisie",
                 ("facturation_sociale:prestations_par_client",)),
            Lien("Configurations", "facturation_sociale:configurations",
                 ("facturation_sociale:prestataires", "facturation_sociale:modifier_prestataire",
                  "facturation_sociale:tarifs_prestataires",
                  "facturation_sociale:modifier_tarif_prestataire")),
        )),
    )),
    # Deux pages seulement : la section suffit, pas de groupe.
    Section("Clôture", (
        Lien("Suivi Clôture", "tableau_experimental_cloture", icone="grille",
             parametre=ANNEE_CLOTURE),
        Lien("Juridique", "suivi_juridique", icone="balance", parametre=ANNEE_CLOTURE),
    )),
    Section("Gestion", (
        Groupe("Gestion annuelle", "calques", (
            Lien("Modules TVA", "tva_annees",
                 ("tva_modules_annee", "tva_clients_module", "tva_historique_client")),
            Lien("Modules fiscaux", "fiscal_annees", ("fiscal_modules", "fiscal_clients_module")),
            Lien("Inscriptions clôture", "cloture_create",
                 ("cloture_home", "cloture_detail", "cloture_add_clients")),
        )),
        Lien("Administration", "admin_dashboard",
             ("admin_users_list", "admin_user_add", "admin_user_edit",
              "admin_groups_list", "admin_group_edit", "email_logs_list",
              "etat_donnees", "admin_theme", "seuils_list", "seuils_add",
              "seuils_edit", "notification_email_settings"),
             icone="engrenage", superuser=True),
    )),
)

MENU_CLIENT = (
    Section(None, (
        Lien("Accueil", "paie:paie_client_dashboard", icone="accueil"),
    )),
    Section("Paie", (
        Lien("Salariés", "paie:client_salaries",
             ("paie:client_fiche_salarie", "paie:client_salarie_remunerations"),
             icone="utilisateurs"),
        Lien("Mois de paie", "paie:client_liste_mois",
             ("paie:client_mois_detail", "paie:client_variables_salarie"),
             icone="calendrier"),
    )),
)

MENU_PARTENAIRE = (
    Section(None, (
        Lien("Accueil", "paie:partenaire_dashboard", icone="accueil"),
    )),
    Section("Paie", (
        Lien("Clients", "paie:partenaire_liste_clients",
             ("paie:partenaire_mois_client", "paie:partenaire_variables_mois",
              "paie:partenaire_detail_salarie_mois"),
             icone="utilisateurs"),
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


def tous_les_liens(sections):
    """Tous les Lien d'un menu, groupes compris, dans l'ordre."""
    for section in sections:
        for element in section.elements:
            if isinstance(element, Groupe):
                yield from element.liens
            else:
                yield element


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
    """Le menu prêt à afficher :

    {"role", "accueil", "sections": [{"titre", "elements": [...]}]}
    Un élément est un lien {"groupe": False, libelle, icone, href, actif}
    ou un groupe {"groupe": True, libelle, icone, ouvert, liens: [liens]}.
    """
    user = request.user
    r = role(user)
    if r is None:
        return {"role": None, "accueil": reverse("login"), "sections": []}

    match = getattr(request, "resolver_match", None)
    vue = match.view_name if match else None
    annees = _Annees(request)
    etat = {"actif_trouve": False}

    def preparer(lien):
        if not autorise(lien, user):
            return None
        href = adresse(lien, annees)
        if href is None:
            return None
        actif = not etat["actif_trouve"] and vue in lien.noms_actifs
        etat["actif_trouve"] = etat["actif_trouve"] or actif
        return {"groupe": False, "libelle": lien.libelle, "icone": lien.icone,
                "href": href, "actif": actif}

    sections = []
    for section in MENUS[r]:
        elements = []
        for element in section.elements:
            if isinstance(element, Groupe):
                liens = [l for l in map(preparer, element.liens) if l]
                if liens:
                    elements.append({
                        "groupe": True, "libelle": element.libelle, "icone": element.icone,
                        "ouvert": any(l["actif"] for l in liens), "liens": liens,
                    })
            else:
                lien = preparer(element)
                if lien:
                    elements.append(lien)
        if elements:
            sections.append({"titre": section.titre, "elements": elements})
    return {"role": r, "accueil": reverse(acces.accueil(user)), "sections": sections}
