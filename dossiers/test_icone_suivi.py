"""Phase 4.5c : icône « document » du statut du SUIVI COMPTABLE (.suivi-doc).

Le rond .status reste celui du statut de la clôture (Suivi Clôture, Juridique,
ECF) ; le dessin du document n'est défini qu'une fois ({% icone_suivi %},
dossiers/templatetags/theme.py) ; le SVG est caché aux lecteurs d'écran, le
nom accessible reste sur l'élément parent.
"""

import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from cloture.models import ClotureAnnee
from dossiers.templatetags.theme import DOCUMENT_SUIVI

RACINE = Path(settings.BASE_DIR)
# Morceau du dessin (écrit en deux parties : ce fichier ne doit pas compter
# comme une seconde définition).
TRACE = 'class="doc-' + 'feuille"'


class IconeSuiviTests(TestCase):
    def test_svg_cache_nom_sur_le_parent(self):
        self.assertIn('aria-hidden="true"', DOCUMENT_SUIVI)
        self.assertIn('focusable="false"', DOCUMENT_SUIVI)
        self.assertNotIn("aria-label", DOCUMENT_SUIVI)
        self.assertNotIn("title", DOCUMENT_SUIVI)
        self.assertNotIn("#", DOCUMENT_SUIVI)          # couleurs : theme.css seulement
        self.assertNotIn("fill=", DOCUMENT_SUIVI)
        self.assertNotIn(" stroke=", DOCUMENT_SUIVI)
        for statut, classe, libelle in (("a_faire", "is-todo", "À faire"),
                                        ("en_cours", "is-doing", "En cours"),
                                        ("termine", "is-done", "Terminé")):
            with self.subTest(statut=statut):
                html = render_to_string("composants/statut_suivi.html", {"statut": statut})
                self.assertEqual(
                    html.strip(),
                    f'<span class="suivi-doc {classe}" role="img" '
                    f'aria-label="Suivi comptable : {libelle}" '
                    f'title="Suivi comptable : {libelle}">{DOCUMENT_SUIVI}</span>')

    def test_pas_de_coche_ni_de_rond(self):
        html = render_to_string("composants/statut_suivi.html", {"statut": "termine"})
        self.assertNotIn('class="status ', html)
        self.assertNotIn("<circle", html)

    def test_pas_de_suivi_comptable_inchange(self):
        html = render_to_string("composants/statut_suivi.html", {"statut": None})
        self.assertIn('class="status-absent"', html)
        self.assertNotIn("suivi-doc", html)
        self.assertNotIn("<svg", html)

    def test_dessin_defini_une_seule_fois(self):
        trouves = []
        for chemin in RACINE.rglob("*"):
            if chemin.suffix not in (".py", ".html", ".js", ".css"):
                continue
            parties = chemin.relative_to(RACINE).parts
            if parties[0] in ("venv", ".venv", "static", "staticfiles", "node_modules", ".git"):
                continue
            if TRACE in chemin.read_text(encoding="utf-8", errors="ignore"):
                trouves.append("/".join(parties))
        self.assertEqual(trouves, ["dossiers/templatetags/theme.py"])

    def test_couleurs_par_variables_du_theme(self):
        css = (RACINE / "dossiers/static/css/theme.css").read_text(encoding="utf-8")
        racine = css.index(":root")
        fin_racine = css.index("}", racine)
        bloc = "\n".join(re.findall(r"\.suivi-doc[^{]*\{[^}]*\}", css[fin_racine:]))
        self.assertIn("var(--wait-strong)", bloc)
        self.assertIn("var(--wait-text)", bloc)
        self.assertIn("var(--ok-strong)", bloc)
        self.assertIn("var(--empty-line)", bloc)
        self.assertNotRegex(bloc, r"#[0-9A-Fa-f]{3,6}\b")


class PagesTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("staff", password="x", is_staff=True)
        self.client.force_login(self.staff)

    def test_suivi_comptable_colonne_palette_cartes(self):
        html = self.client.get(reverse("liste_suivi_comptable")).content.decode()
        palette = html.split('id="palette-suivi"')[1].split("</div>")[0]
        for classe in ("is-todo", "is-doing", "is-done"):
            self.assertIn(f'<span class="suivi-doc {classe}">{DOCUMENT_SUIVI}</span>', palette)
        cartes = html.split('class="grid-4"')[1].split("</div>")[0]
        self.assertEqual(cartes.count('class="suivi-doc '), 3)
        self.assertNotIn('class="status ', cartes)
        self.assertNotIn('class="status ', html)

    def test_cloture_garde_les_ronds(self):
        ClotureAnnee.objects.create(annee=2026)
        for nom in ("tableau_experimental_cloture", "suivi_juridique", "suivi_ecf"):
            with self.subTest(page=nom):
                html = self.client.get(reverse(nom), {"annee": 2026}).content.decode()
                self.assertEqual(html.count('<span class="status is-'), 3)   # cartes-filtres
                self.assertNotIn("suivi-doc", html)
        js = (RACINE / "dossiers/static/js/suivi_cloture.js").read_text(encoding="utf-8")
        self.assertIn('"status "', js)
        self.assertNotIn("suivi-doc", js)
