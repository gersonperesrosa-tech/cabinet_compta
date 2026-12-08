"""Tests du thème unique (docs/theme.md, dossiers/static/css/theme.css)."""

import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse

from cabinet_compta import acces, menu
from cabinet_compta.tests import toutes_les_urls
from cloture.models import ClotureAnnee
from dossiers.cellule import format_montant
from dossiers.models import AnneeFiscale, Client, Todo
from dossiers.templatetags.theme import ICONES


THEME_CSS = Path(settings.BASE_DIR) / "dossiers" / "static" / "css" / "theme.css"

# Une couleur écrite en dur : #abc, #aabbcc, #aabbccdd, rgb(), rgba(), hsl().
COULEUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(")


def sans_commentaires(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


class ThemeCssTests(SimpleTestCase):
    def setUp(self):
        self.css = sans_commentaires(THEME_CSS.read_text(encoding="utf-8"))

    def test_couleurs_uniquement_dans_les_variables(self):
        blocs_root = re.findall(r":root\s*\{.*?\}", self.css, flags=re.S)
        self.assertEqual(len(blocs_root), 1, "un seul bloc :root attendu")
        hors_variables = self.css.replace(blocs_root[0], "")
        self.assertEqual(COULEUR.findall(hors_variables), [])

    def test_rouge_du_logo_absent(self):
        self.assertNotIn("e4003a", self.css.lower())

    def test_aucune_police_externe(self):
        self.assertNotIn("googleapis", self.css)
        self.assertNotIn("@import", self.css)
        self.assertIn("font-display: swap", self.css)

    def test_largeur_maximale_pour_les_formulaires_seulement(self):
        blocs = dict(re.findall(r"(?m)^(\.content(?:\.is-form)?)\s*\{(.*?)\}", self.css, flags=re.S))
        self.assertNotIn("max-width", blocs[".content"])
        self.assertIn("max-width: var(--content-max-form)", blocs[".content.is-form"])

    def test_texte_des_tableaux_par_les_variables(self):
        for variable, valeur in (("--table-font-size", "12.5px"), ("--table-weight", "500"),
                                 ("--table-name-weight", "600"), ("--table-ini-size", "11px")):
            self.assertIn(f"{variable}: {valeur};", self.css)
        self.assertRegex(self.css, r"\.table \.strong \{\s*font-weight: var\(--table-name-weight\)")
        self.assertRegex(self.css, r"\.cell-ini \{[^}]*font-style: italic")
        self.assertIn("--table-row-h: 34px;", self.css)
        self.assertRegex(self.css, r"\.table td \{\s*height: var\(--table-row-h\)")

    def test_aucun_mode_sombre(self):
        self.assertNotIn("prefers-color-scheme", self.css)


# ----------------------------------------------------
#   DÉFINITION DU MENU (cabinet_compta/menu.py)
# ----------------------------------------------------

def tous_les_liens():
    for nom_role, sections in menu.MENUS.items():
        for lien in menu.tous_les_liens(sections):
            yield nom_role, lien


def groupes(sections):
    return [e for s in sections for e in s.elements if isinstance(e, menu.Groupe)]


class DefinitionMenuTests(SimpleTestCase):
    def test_noms_d_url_existants(self):
        noms = {nom for _, nom, _ in toutes_les_urls()}
        for nom_role, lien in tous_les_liens():
            with self.subTest(role=nom_role, lien=lien.libelle):
                self.assertEqual(set(lien.noms_actifs) - noms, set())

    def test_icones(self):
        # Un lien hors groupe et chaque groupe ont une icône existante ;
        # les liens d'un groupe n'en ont pas.
        for nom_role, sections in menu.MENUS.items():
            for section in sections:
                for element in section.elements:
                    with self.subTest(role=nom_role, element=element.libelle):
                        self.assertIn(element.icone, ICONES)
                        if isinstance(element, menu.Groupe):
                            self.assertEqual({l.icone for l in element.liens}, {""})

    def test_chaque_groupe_a_sa_propre_icone(self):
        icones = [g.icone for g in groupes(menu.MENU_CABINET)]
        self.assertEqual(len(icones), len(set(icones)))

    def test_dossier_permanent_dans_la_section_clients(self):
        # 4.3d : le Dossier permanent n'est pas un module fiscal.
        clients = [s for s in menu.MENU_CABINET if s.titre == "Clients"][0]
        libelles = [e.libelle for e in clients.elements]
        self.assertEqual(libelles, ["Clients", "Archives", "Dossier permanent"])
        dp = clients.elements[2]
        self.assertEqual((dp.url, dp.actif_aussi, dp.icone), ("dp_gestion", ("dp_saisie",), "dossier"))

    def test_groupes_du_menu_cabinet(self):
        attendu = {
            "Déclarations TVA": ["CA3 mensuelle", "CA3 trimestrielle", "CA12",
                                 "Franchise et exonérés"],
            "Fiscalité": ["IS", "CFE", "CVAE", "TVS", "DES/DEB", "Dividendes"],
            "URSSAF": ["Mensuel", "Trimestriel"],
            "Paie": ["Clients paie", "Gestion de la paie"],
            "Facturation": ["Gestion", "Saisie", "Configurations"],
            "Gestion annuelle": ["Modules TVA", "Modules fiscaux", "Inscriptions clôture"],
        }
        self.assertEqual(
            {g.libelle: [l.libelle for l in g.liens] for g in groupes(menu.MENU_CABINET)},
            attendu,
        )

    def test_menus_client_et_partenaire_dans_leurs_listes_d_acces(self):
        listes = {"client": acces.URLS_CLIENT, "partenaire": acces.URLS_PARTENAIRE}
        for nom_role, lien in tous_les_liens():
            if nom_role in listes:
                with self.subTest(role=nom_role, lien=lien.libelle):
                    self.assertIn(lien.url, listes[nom_role])

    def test_un_nom_d_url_n_active_qu_un_seul_lien_par_menu(self):
        for nom_role, sections in menu.MENUS.items():
            vus = [nom for lien in menu.tous_les_liens(sections) for nom in lien.noms_actifs]
            self.assertEqual(len(vus), len(set(vus)), nom_role)

    def test_sections_du_menu_cabinet(self):
        titres = [s.titre for s in menu.MENU_CABINET if s.titre]
        self.assertEqual(
            titres, ["Comptabilité", "Clients", "Fiscal", "Social", "Clôture", "Gestion"],
        )


# ----------------------------------------------------
#   LAYOUT POUR CHAQUE RÔLE (templates/layout/app.html)
# ----------------------------------------------------

class LayoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groupe_client = Group.objects.create(name="Client")
        groupe_partenaire = Group.objects.create(name="Partenaire")
        cls.staff = User.objects.create_user(
            "staff", password="x", is_staff=True, first_name="Marie", last_name="Durand",
        )
        cls.superuser = User.objects.create_user("super", password="x", is_superuser=True)
        cls.client_user = User.objects.create_user("alpha", password="x")
        cls.client_user.groups.add(groupe_client)
        cls.fiche = Client.objects.create(
            nom="Alpha", forme_juridique="SARL", user=cls.client_user, module_paie=True,
        )
        cls.partenaire = User.objects.create_user("partenaire", password="x")
        cls.partenaire.groups.add(groupe_partenaire)

    def rendre(self, user, chemin):
        request = RequestFactory().get(chemin)
        request.user = user
        request.resolver_match = resolve(chemin)
        return render_to_string("layout/app.html", request=request)

    def liens_actifs(self, html):
        return re.findall(r'class="nav-link[^"]*\bis-active"[^>]*data-label="([^"]+)"', html)

    def groupes_ouverts(self, html):
        return re.findall(
            r'<details class="nav-group[^"]*" open>\s*<summary class="nav-link" data-label="([^"]+)"',
            html,
        )

    def assert_actif(self, user, chemin, libelle):
        html = self.rendre(user, chemin)
        self.assertEqual(self.liens_actifs(html), [libelle], chemin)
        self.assertEqual(html.count('aria-current="page"'), 1)
        return html

    def test_cabinet(self):
        html = self.assert_actif(self.staff, reverse("liste_suivi_comptable"), "Suivi comptable")
        for texte in ("Rechercher un client", "Notes", "Tâches", "Marie Durand", ">MD<", "Cabinet", "Réduire le menu"):
            self.assertIn(texte, html)
        self.assertIn(f'action="{reverse("client_search")}"', html)
        self.assertNotIn("Administration", html)
        self.assertNotIn("bootstrap", html.lower())

    def test_element_actif_sur_une_page_fille(self):
        self.assert_actif(
            self.staff, reverse("suivi_comptable", args=[self.fiche.pk, 2026]), "Suivi comptable",
        )
        self.assert_actif(self.staff, reverse("fiche_client", args=[self.fiche.pk]), "Clients")
        html = self.assert_actif(
            self.staff, reverse("facturation_sociale:prestations_par_client"), "Saisie",
        )
        self.assertEqual(self.groupes_ouverts(html), ["Facturation"])

    def test_page_hors_menu_sans_element_actif(self):
        html = self.rendre(self.staff, reverse("mon_profil"))
        self.assertEqual(self.liens_actifs(html), [])
        self.assertEqual(self.groupes_ouverts(html), [])

    def test_groupe_de_la_page_active_ouvert(self):
        html = self.assert_actif(self.staff, reverse("tva_gestion_ca3t"), "CA3 trimestrielle")
        self.assertEqual(self.groupes_ouverts(html), ["Déclarations TVA"])
        self.assertIn('<details class="nav-group has-active" open>', html)
        # Dossier permanent : section Clients, hors groupe (4.3d).
        html = self.assert_actif(self.staff, reverse("dp_gestion"), "Dossier permanent")
        self.assertEqual(self.groupes_ouverts(html), [])
        # Lien hors groupe actif : tous les groupes restent fermés.
        html = self.assert_actif(self.staff, reverse("liste_clients"), "Clients")
        self.assertEqual(self.groupes_ouverts(html), [])
        self.assertIn('data-label="Déclarations TVA"', html)

    def test_administration_reservee_au_superutilisateur(self):
        html = self.assert_actif(self.superuser, reverse("admin_dashboard"), "Administration")
        self.assertIn("Administrateur", html)

    def test_client(self):
        html = self.assert_actif(self.client_user, reverse("paie:client_salaries"), "Salariés")
        self.assert_actif(self.client_user, reverse("paie:paie_client_dashboard"), "Accueil")
        self.assertIn("Mois de paie", html)
        self.assertIn(">Client<", html)
        for absent in ("Rechercher un client", "Tâches", reverse("user_notes"),
                       reverse("liste_clients"), reverse("paie:partenaire_dashboard")):
            self.assertNotIn(absent, html)

    def test_partenaire(self):
        html = self.assert_actif(
            self.partenaire, reverse("paie:partenaire_mois_client", args=[self.fiche.pk]), "Clients",
        )
        self.assertIn(">Partenaire<", html)
        for absent in ("Rechercher un client", "Tâches", reverse("liste_clients"),
                       reverse("paie:client_salaries")):
            self.assertNotIn(absent, html)

    def test_liens_respectent_acces(self):
        for user in (self.client_user, self.partenaire, self.staff):
            request = RequestFactory().get("/")
            request.user = user
            request.resolver_match = None
            for section in menu.construire_menu(request)["sections"]:
                liens = []
                for element in section["elements"]:
                    liens += element["liens"] if element["groupe"] else [element]
                for lien in liens:
                    with self.subTest(user=user.username, lien=lien["libelle"]):
                        nom = resolve(lien["href"].split("?")[0]).view_name
                        self.assertTrue(acces.peut_ouvrir(user, nom))

    def test_liens_fiscaux_selon_l_annee(self):
        # Aucun lien fiscal n'a besoin de l'année (la page la choisit, comme la
        # TVA ; TVS, DES/DEB, Dividendes depuis la 4.3c) : tous restent affichés.
        html = self.rendre(self.staff, reverse("liste_clients"))
        self.assertIn('data-label="URSSAF"', html)
        self.assertIn('data-label="IS"', html)
        for nom in ("tvs_gestion", "desdeb_gestion", "dividendes_gestion"):
            self.assertIn(f'href="{reverse(nom)}"', html)
        self.assertIn('data-label="Dossier permanent"', html)
        AnneeFiscale.objects.create(annee=date.today().year)
        html = self.rendre(self.staff, reverse("is_gestion"))
        self.assertIn(f'href="{reverse("is_gestion")}"', html)
        self.assertIn('data-label="TVS"', html)
        self.assertIn(f'href="{reverse("urssaf_mensuel_gestion")}"', html)
        self.assertEqual(self.liens_actifs(html), ["IS"])
        self.assertEqual(self.groupes_ouverts(html), ["Fiscalité"])

    def test_liens_cloture_avec_la_derniere_annee(self):
        ClotureAnnee.objects.create(annee=2025)
        html = self.rendre(self.staff, reverse("liste_clients"))
        self.assertIn(f'href="{reverse("suivi_juridique")}?annee=2025"', html)

    def test_compteur_de_taches(self):
        Todo.objects.create(user=self.staff, title="A")
        Todo.objects.create(user=self.staff, title="B")
        Todo.objects.create(user=self.staff, title="C", done=True)
        html = self.rendre(self.staff, reverse("liste_clients"))
        self.assertRegex(html, r'class="topbar-count"[^>]*>2<')

    def test_deconnexion_en_post(self):
        html = self.rendre(self.client_user, reverse("paie:client_salaries"))
        self.assertRegex(
            html, rf'<form method="post" action="{reverse("logout")}">\s*'
                  r'<input type="hidden" name="csrfmiddlewaretoken"',
        )
        self.assertNotIn(f'href="{reverse("logout")}"', html)

    def test_logos_et_menu_retractable(self):
        html = self.rendre(self.staff, reverse("liste_clients"))
        self.assertIn("img/logo_gestion.png", html)
        self.assertIn("img/logo.png", html)
        self.assertIn("js/theme-menu.js", html)
        js = (Path(settings.BASE_DIR) / "dossiers" / "static" / "js" / "theme-menu.js").read_text(
            encoding="utf-8")
        # Replié : un clic sur un groupe déplie le menu et ouvre le groupe.
        self.assertIn('".sidebar .nav-group > summary"', js)
        self.assertIn("entete.parentElement.open = true", js)
        self.assertIn('localStorage.getItem("menu-replie")', html)
        self.assertIn("fonts/manrope-latin.woff2", html)


# ----------------------------------------------------
#   PAGE « THÈME » (/admin-panel/theme/)
# ----------------------------------------------------

class PageThemeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_user("super", password="x", is_superuser=True)
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.client_user = User.objects.create_user("alpha", password="x")
        cls.client_user.groups.add(Group.objects.create(name="Client"))
        cls.partenaire = User.objects.create_user("partenaire", password="x")
        cls.partenaire.groups.add(Group.objects.create(name="Partenaire"))

    def test_superutilisateur(self):
        self.client.force_login(self.superuser)
        reponse = self.client.get(reverse("admin_theme"))
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "layout/app.html")
        self.assertTemplateNotUsed(reponse, "base.html")
        html = reponse.content.decode()
        self.assertEqual(
            re.findall(r'class="nav-link is-active"[^>]*data-label="([^"]+)"', html),
            ["Administration"],
        )
        self.assertIn(f'href="{reverse("admin_dashboard")}"', html)
        self.assertRegex(html, r"</svg>Retour à l(&#x27;|')administration</a>")
        for classe in ("btn btn-primary", "kpi kpi-main", "kpi kpi-filter", "status is-doing",
                       "badge neutral", "dot accepte", "tag-paie dsn", "cell-color vert-fonce",
                       "palette-swatch", "col-fixe col-fixe-fin", "is-current", "is-archived",
                       "field-amount", "seg", "notice ok", "cell-edit is-error",
                       "cell-palette-choix", "cell-input", "select-inline", "field-filtre"):
            self.assertIn(classe, html)

    def test_montants_de_demonstration_en_euros_entiers(self):
        self.client.force_login(self.superuser)
        html = self.client.get(reverse("admin_theme")).content.decode()
        tableaux = "".join(re.findall(r"<table.*?</table>", html, flags=re.S))
        self.assertNotRegex(tableaux, r"\d,\d{2}")
        # Même espace des milliers que les vraies pages.
        self.assertIn(format_montant(1000), tableaux)

    def test_refusee_au_personnel_du_cabinet(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("admin_theme")).status_code, 403)

    def test_refusee_aux_clients_et_partenaires(self):
        for user, accueil in ((self.client_user, "paie:paie_client_dashboard"),
                              (self.partenaire, "paie:partenaire_dashboard")):
            self.client.force_login(user)
            reponse = self.client.get(reverse("admin_theme"))
            self.assertRedirects(reponse, reverse(accueil), fetch_redirect_response=False)

    def test_anonyme_renvoye_a_la_connexion(self):
        reponse = self.client.get(reverse("admin_theme"))
        self.assertTrue(reponse.url.startswith("/login/?next="))

    def test_lien_dans_le_tableau_de_bord_d_administration(self):
        self.client.force_login(self.superuser)
        reponse = self.client.get(reverse("admin_dashboard"))
        self.assertContains(reponse, f'href="{reverse("admin_theme")}"')


# ----------------------------------------------------
#   GARDE DU THÈME : pages migrées (layout/app.html)
# ----------------------------------------------------

from django.apps import apps  # noqa: E402
from django.template.loader import get_template  # noqa: E402

EXTENDS_LAYOUT = re.compile(r"""\{%\s*extends\s+["']layout/app\.html["']\s*%\}""")
INCLUDE = re.compile(r"""\{%\s*include\s+["']([^"']+)["']""")
STYLE_ATTR = re.compile(r"""\sstyle\s*=\s*(["'])(.*?)\1""", re.S)
BALISE_STYLE = re.compile(r"<style[\s>]", re.I)
HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?(?:[0-9a-fA-F]{2})?\b")
ANCRE = re.compile(r"""href\s*=\s*["']#[^"']*["']""")
CLASS_ATTR = re.compile(r"""\sclass\s*=\s*(["'])(.*?)\1""", re.S)
BALISE_DJANGO = re.compile(r"\{%.*?%\}|\{\{.*?\}\}", re.S)
COMMENTAIRES = re.compile(r"\{#.*?#\}|\{%\s*comment\s*%\}.*?\{%\s*endcomment\s*%\}|<!--.*?-->", re.S)

# Classes Bootstrap courantes (préfixe ou nom exact). Celles que theme.css
# redéfinit exprès (.btn-primary, .badge, .card, .table…) restent permises.
BOOTSTRAP = re.compile(
    r"^(col(-\w+)*|row-cols-.*|container(-\w+)?|d-.*|flex-.*|justify-content-.*|"
    r"align-(items|self|content)-.*|g[xy]?-\d|gap-\d|[mp][tbsexy]?-(\d|auto)|w-\d+|h-\d+|"
    r"text-.*|bg-.*|fw-.*|fs-\d|border(-.*)?|rounded(-.*)?|shadow(-.*)?|"
    r"form-(control|select|check|label|floating|text|group).*|input-group.*|"
    r"btn-outline-.*|btn-(success|warning|info|light|dark|link|lg)|"
    r"table-(striped|hover|bordered|sm|light|dark|responsive)|"
    r"alert(-.*)?|modal(-.*)?|dropdown(-.*)?|navbar(-.*)?|nav-(tabs|pills)|"
    r"collapse|show|fade|visually-hidden|list-group.*|bi|bi-.*)$"
)


def classes_du_theme():
    css = sans_commentaires(THEME_CSS.read_text(encoding="utf-8"))
    return set(re.findall(r"\.(-?[_a-zA-Z][\w-]*)", css))


def dossiers_de_templates():
    dossiers = [Path(d) for config in settings.TEMPLATES for d in config.get("DIRS", [])]
    dossiers += [Path(app.path) / "templates" for app in apps.get_app_configs()]
    return [d for d in dossiers if d.is_dir()]


def templates_migres():
    """{nom: chemin} des templates qui étendent layout/app.html, de leurs
    includes (récursivement) et des fichiers du layout lui-même."""
    trouves = {}
    for dossier in dossiers_de_templates():
        for chemin in dossier.rglob("*.html"):
            nom = chemin.relative_to(dossier).as_posix()
            if nom.startswith("layout/") or EXTENDS_LAYOUT.search(
                    chemin.read_text(encoding="utf-8")):
                trouves.setdefault(nom, chemin)
    a_lire = list(trouves.values())
    while a_lire:
        texte = a_lire.pop().read_text(encoding="utf-8")
        for nom in INCLUDE.findall(texte):
            if nom not in trouves:
                trouves[nom] = Path(get_template(nom).origin.name)
                a_lire.append(trouves[nom])
    return trouves


def ecarts_au_theme(texte, classes_permises):
    """Liste des écarts au thème trouvés dans le texte d'un template."""
    texte = COMMENTAIRES.sub("", texte)
    ecarts = []
    for _, contenu in STYLE_ATTR.findall(texte):
        declarations = [d for d in contenu.split(";") if d.strip()]
        if not declarations or any(not d.strip().startswith("--") for d in declarations):
            ecarts.append(f'style="{contenu}"')
    if BALISE_STYLE.search(texte):
        ecarts.append("bloc <style>")
    ecarts += [f"couleur {c}" for c in HEX.findall(ANCRE.sub("", texte))]
    if "bootstrap" in texte.lower():
        ecarts.append("fichier Bootstrap")
    for _, valeur in CLASS_ATTR.findall(texte):
        for classe in BALISE_DJANGO.sub(" ", valeur).split():
            if BOOTSTRAP.match(classe) and classe not in classes_permises:
                ecarts.append(f"classe Bootstrap {classe}")
            elif classe not in classes_permises:
                ecarts.append(f"classe absente de theme.css : {classe}")
    return ecarts


class GardeDuThemeTests(SimpleTestCase):
    def test_pages_migrees_conformes(self):
        permises = classes_du_theme()
        for nom, chemin in sorted(templates_migres().items()):
            with self.subTest(template=nom):
                self.assertEqual(ecarts_au_theme(chemin.read_text(encoding="utf-8"), permises), [])

    def test_le_parcours_trouve_les_pages_migrees(self):
        noms = set(templates_migres())
        for attendu in ("layout/app.html", "layout/menu_lateral.html",
                        "layout/barre_du_haut.html", "layout/messages.html",
                        "layout/retour.html", "administration/theme.html",
                        "tva/gestion/gestion.html", "fiscal/gestion/periodes.html",
                        "gestion/_cellule.html", "gestion/_indicateurs.html",
                        "gestion/_legende.html", "gestion/_palette.html",
                        "composants/statut_suivi.html"):
            self.assertIn(attendu, noms)
        # Les anciennes pages ne sont pas concernées tant qu'elles ne sont pas migrées.
        self.assertNotIn("base.html", noms)

    def test_la_garde_detecte_les_ecarts(self):
        permises = classes_du_theme()
        mauvais = {
            '<p style="color: red">': 'style="color: red"',
            '<p style="--w: 10px; margin: 0">': 'style="--w: 10px; margin: 0"',
            "<style>p {}</style>": "bloc <style>",
            '<p title="#E4003A">': "couleur #E4003A",
            '<link href="/static/bootstrap.min.css">': "fichier Bootstrap",
            '<div class="d-flex">': "classe Bootstrap d-flex",
            '<input class="form-control">': "classe Bootstrap form-control",
            '<table class="table table-striped">': "classe Bootstrap table-striped",
            '<div class="col-md-6">': "classe Bootstrap col-md-6",
            '<i class="bi bi-house">': "classe Bootstrap bi",
            '<div class="fs-cadre">': "classe absente de theme.css : fs-cadre",
        }
        for texte, ecart in mauvais.items():
            with self.subTest(texte=texte):
                self.assertIn(ecart, ecarts_au_theme(texte, permises))

    def test_la_garde_accepte_le_theme(self):
        permises = classes_du_theme()
        bons = (
            '<td class="col-fixe" style="--w: 90px; --left: {{ gauche }}px">',
            '<a class="btn btn-primary" href="#contenu">',
            '<span class="dot {{ statut }}{% if x %} is-current{% endif %}">',
            "{# couleur #013363 citée dans un commentaire #}",
        )
        for texte in bons:
            with self.subTest(texte=texte):
                self.assertEqual(ecarts_au_theme(texte, permises), [])
