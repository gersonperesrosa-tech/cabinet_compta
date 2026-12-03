"""Tests du thème unique (docs/theme.md, dossiers/static/css/theme.css)."""

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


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

    def test_aucun_mode_sombre(self):
        self.assertNotIn("prefers-color-scheme", self.css)
