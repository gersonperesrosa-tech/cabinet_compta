"""Finitions de la phase 4.3 (4.3d) : tri des colonnes, bouton « Masquer les
déclarations traitées », défilement vers la période en cours de traitement.

Composants communs : dossiers/gestion_periodes.py (valeur_tri, ajouter_tri,
bouton_masquer_traitees), gabarits gestion/_tri.html et gestion/_masquer.html,
static/js/tri.js et filtres.js (docs/theme.md § 5).
"""

import re
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from dossiers.gestion_periodes import (
    TRI_DATE,
    TRI_NOMBRE,
    TRI_TEXTE,
    ajouter_tri,
    bouton_masquer_traitees,
    valeur_tri,
)
from dossiers.models import (
    AnneeFiscale,
    CFEDeclaration,
    Client,
    ClientModuleFiscal,
    DividendesDeclaration,
    ISDeclaration,
    ModuleFiscal,
    SuiviComptable,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
)
from dossiers.test_tva_ca3m import figer_la_date
from dossiers.views.fiscal_gestion import GESTIONS_FISCALES
from dossiers.views.tva_gestion import REGIMES_TVA

BOUTON_TRI = '<button type="button" class="th-tri">'


# ----------------------------------------------------
#   RÈGLE DE TRI (même règle que static/js/tri.js)
# ----------------------------------------------------

class ValeurTriTests(SimpleTestCase):
    def test_nombres(self):
        self.assertEqual(valeur_tri("1 240", TRI_NOMBRE), "1240")
        self.assertEqual(valeur_tri("1 240,50", TRI_NOMBRE), "1240.50")
        self.assertEqual(valeur_tri("1 240 €", TRI_NOMBRE), "1240")
        self.assertEqual(valeur_tri("-350", TRI_NOMBRE), "-350")
        self.assertEqual(valeur_tri(12, TRI_NOMBRE), "12")
        # Texte libre : gardé tel quel (trié après les nombres par tri.js)
        self.assertEqual(valeur_tri("N/A", TRI_NOMBRE), "N/A")
        self.assertEqual(valeur_tri("ROLE SUPP EN 2027", TRI_NOMBRE), "ROLE SUPP EN 2027")

    def test_dates(self):
        self.assertEqual(valeur_tri("15/03/2026", TRI_DATE), "2026-03-15")
        self.assertEqual(valeur_tri("5/3/2026", TRI_DATE), "2026-03-05")
        self.assertEqual(valeur_tri("31/12", TRI_DATE), "12-31")  # date de clôture
        self.assertEqual(valeur_tri("fin d'année", TRI_DATE), "fin d'année")

    def test_textes_et_vides(self):
        self.assertEqual(valeur_tri("  Éric ", TRI_TEXTE), "Éric")
        for sorte in (TRI_NOMBRE, TRI_DATE, TRI_TEXTE):
            self.assertEqual(valeur_tri("", sorte), "")
            self.assertEqual(valeur_tri(None, sorte), "")
            self.assertEqual(valeur_tri("   ", sorte), "")

    def test_ajouter_tri_par_type_de_cellule(self):
        cellules = ajouter_tri([
            {"type": "periode", "montant": "1 240"},
            {"type": "montant_texte", "montant": "N/A"},
            {"type": "total", "affichage": "2 038"},
            {"type": "texte", "valeur": "JB"},
            {"type": "texte_statut", "valeur": "REF-1"},
            {"type": "date", "affichage": "15/03/2026", "valeur": "2026-03-15"},
            {"type": "info", "valeur": "31/12"},
            {"type": "vehicules", "valeur": "2"},
        ])
        self.assertEqual([c["tri"] for c in cellules],
                         ["1240", "N/A", "2038", "JB", "REF-1", "2026-03-15", "12-31", "2"])

    def test_meme_regle_dans_tri_js(self):
        # tri.js recalcule la valeur après un enregistrement : mêmes expressions.
        with open("dossiers/static/js/tri.js", encoding="utf-8") as f:
            js = f.read()
        self.assertIn(r"/[\s  €]/g", js)
        self.assertIn(r"/^-?\d+(\.\d+)?$/", js)
        self.assertIn(r"/^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/", js)
        self.assertIn("cellule:enregistree", js)
        with open("dossiers/static/js/cellule.js", encoding="utf-8") as f:
            self.assertIn('new CustomEvent("cellule:enregistree"', f.read())


# ----------------------------------------------------
#   BOUTON « MASQUER LES DÉCLARATIONS TRAITÉES » : RÈGLE
# ----------------------------------------------------

class BoutonMasquerTests(SimpleTestCase):
    def test_libelles_de_periode(self):
        cas = [
            (REGIMES_TVA["CA3M"].periodes, 10, "novembre", "novembre"),
            (REGIMES_TVA["CA3M"].periodes, 11, "decembre", "décembre"),
            (REGIMES_TVA["CA3T"].periodes, 3, "t4", "T4"),
            (REGIMES_TVA["CA12"].periodes, 0, "acompte_1", "Acompte 1"),
            (REGIMES_TVA["CA12"].periodes, 2, "solde", "Solde"),
            (GESTIONS_FISCALES["IS"].periodes, 3, "acompte_4", "Acompte 4"),
            (GESTIONS_FISCALES["CVAE"].periodes, 1, "acompte_2", "Acompte 2"),
        ]
        for periodes, index, colonne, nom in cas:
            with self.subTest(nom):
                bouton = bouton_masquer_traitees(periodes, index)
                self.assertEqual(bouton["colonne"], colonne)
                self.assertEqual(bouton["libelle"], f"Masquer les déclarations traitées ({nom})")
                self.assertEqual(bouton["libelle_actif"], "Afficher toutes les déclarations")
                self.assertEqual(bouton["valeurs"], "VERT_CLAIR VERT_FONCE NA")

    def test_sans_periode_pas_de_bouton(self):
        self.assertIsNone(bouton_masquer_traitees(REGIMES_TVA["CA3M"].periodes, None))

    def test_pages_concernees(self):
        self.assertEqual({c for c, r in REGIMES_TVA.items() if r.masquer_traitees}, {"CA3M", "CA3T", "CA12"})
        self.assertEqual({m for m, g in GESTIONS_FISCALES.items() if g.masquer_traitees},
                         {"URSSAF Mensuel", "URSSAF Trimestriel", "IS", "CVAE"})
        # La CFE garde son propre bouton.
        self.assertEqual(GESTIONS_FISCALES["CFE"].masquer["libelle"], "Masquer les CFE acceptées")


# ----------------------------------------------------
#   PAGES
# ----------------------------------------------------

class BasePages(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("marie", password="x", is_staff=True)
        cls.tva = TVAAnnee.objects.create(annee=2026)
        cls.tva_future = TVAAnnee.objects.create(annee=2027)
        cls.fisc = AnneeFiscale.objects.create(annee=2026)
        cls.fisc_future = AnneeFiscale.objects.create(annee=2027)
        cls.alpha = Client.objects.create(nom="Alpha", forme_juridique="SARL", numero=12,
                                          jour_echeance_tva=19, date_cloture="31/12")
        cls.eric = Client.objects.create(nom="Éric", forme_juridique="SARL", numero=3)
        cls.tca = {}
        for regime in ("CA3M", "CA3T", "CA12"):
            module = TVAModule.objects.create(annee=cls.tva, type=regime)
            TVAModule.objects.create(annee=cls.tva_future, type=regime)
            for client in (cls.alpha, cls.eric):
                cls.tca[regime, client.nom] = TVAClientAnnee.objects.create(
                    client=client, annee=cls.tva, module=module)
        cls.cm = {}
        for nom in GESTIONS_FISCALES:
            module = ModuleFiscal.objects.create(nom=nom)
            for client in (cls.alpha, cls.eric):
                cls.cm[nom, client.nom] = ClientModuleFiscal.objects.create(
                    client=client, module=module, annee=cls.fisc)

    def setUp(self):
        self.client.force_login(self.staff)

    def html(self, nom, annee=None, jour=date(2026, 12, 8)):
        figer_la_date(self, jour)
        if annee is None:  # sans paramètre, la TVA ouvrirait la dernière année (2027)
            annee = self.tva if nom.startswith("tva") else self.fisc
        reponse = self.client.get(reverse(nom), {"annee": annee.pk})
        self.assertEqual(reponse.status_code, 200)
        return reponse.content.decode()

    def entetes(self, html):
        thead = re.search(r"<thead>.*?</thead>", html, re.S).group()
        return re.findall(r"<th[^>]*>.*?</th>", thead, re.S)

    def ligne(self, html, nom):
        corps = html.split("</thead>")[1]
        (ligne,) = [li for li in re.findall(r"<tr.*?</tr>", corps, re.S) if f'data-recherche="{nom} ' in li]
        return ligne

    def bouton_masquer(self, html):
        return re.findall(r'<button[^>]*data-masquer-lignes="[^"]*"[^>]*>([^<]*)</button>', html)


class TriPagesTests(BasePages):
    PAGES = ["tva_gestion_ca3m", "tva_gestion_ca3t", "tva_gestion_ca12", "urssaf_mensuel_gestion",
             "urssaf_trimestriel_gestion", "is_gestion", "cfe_gestion", "cvae_gestion", "tvs_gestion",
             "desdeb_gestion", "dividendes_gestion"]

    def test_toutes_les_colonnes_triables_sauf_le_statut(self):
        for nom in self.PAGES:
            with self.subTest(nom):
                html = self.html(nom)
                entetes = self.entetes(html)
                # 1re colonne : statut du suivi comptable, jamais triable.
                self.assertNotIn("data-tri-type", entetes[0])
                self.assertNotIn(BOUTON_TRI, entetes[0])
                for th in entetes[1:]:
                    self.assertRegex(th, r'data-tri-type="(nombre|date|texte)"')
                    self.assertIn(BOUTON_TRI, th)
                    self.assertIn('<span class="tri-fleche" aria-hidden="true"></span></button>', th)
                self.assertIn("js/tri.js", html)
                # Chaque case triable porte sa valeur, le statut n'en a pas.
                ligne = self.ligne(html, "Alpha")
                cases = re.findall(r"<td[^>]*>", ligne)
                self.assertNotIn("data-tri", cases[0])
                self.assertEqual(sum("data-tri=" in c for c in cases), len(entetes) - 1)

    def test_sortes_de_tri(self):
        def sortes(html):
            return [(re.sub(r"<[^>]*>", "", th).strip(), (re.findall(r'data-tri-type="(\w+)"', th) or [None])[0])
                    for th in self.entetes(html)]
        self.assertEqual(sortes(self.html("tva_gestion_ca3m"))[:6], [
            ("Statut du suivi comptable", None), ("Resp.", "texte"), ("N°", "nombre"),
            ("Client", "texte"), ("Échéance", "nombre"), ("Janv.", "nombre")])
        ca12 = dict(sortes(self.html("tva_gestion_ca12")))
        self.assertEqual((ca12["TVA N‑1"], ca12["Total TVA année"], ca12["Commentaire"]),
                         ("nombre", "nombre", "texte"))
        is_ = dict(sortes(self.html("is_gestion")))
        self.assertEqual((is_["Clôture"], is_["IS N‑2"], is_["Acompte 1"], is_["Total"], is_["Commentaire"]),
                         ("date", "nombre", "nombre", "nombre", "texte"))
        tvs = dict(sortes(self.html("tvs_gestion")))
        self.assertEqual((tvs["Véhicules"], tvs["Formulaire"], tvs["Total TVS"]), ("nombre", "texte", "nombre"))
        desdeb = dict(sortes(self.html("desdeb_gestion")))
        self.assertEqual((desdeb["Responsable"], desdeb["Janv."]), ("texte", "texte"))
        div = dict(sortes(self.html("dividendes_gestion")))
        self.assertEqual((div["Montant"], div["Date de paiement"], div["2777D"], div["Année"]),
                         ("nombre", "date", "date", "texte"))

    def test_valeurs_de_tri(self):
        TVADeclaration.objects.create(tva_client_annee=self.tca["CA3M", "Alpha"], responsable_declaration="JB",
                                      tva_janvier=Decimal("1240"))
        ligne = self.ligne(self.html("tva_gestion_ca3m"), "Alpha")
        self.assertIn('data-tri="JB"', ligne)
        self.assertIn('data-tri="12"', ligne)            # N°
        self.assertIn('data-tri="Alpha"', ligne)         # Client
        self.assertIn('data-tri="19"', ligne)            # Échéance
        self.assertIn('<td data-tri="1240" class="cell-edit', ligne)
        ISDeclaration.objects.create(client_module=self.cm["IS", "Alpha"], acompte_1="N/A", solde="391+413")
        ligne = self.ligne(self.html("is_gestion"), "Alpha")
        self.assertIn('data-tri="12-31"', ligne)         # Clôture 31/12
        self.assertIn('data-tri="N/A"', ligne)           # texte libre
        self.assertIn('data-tri="804"', ligne)           # calcul 391+413 (solde et total)
        DividendesDeclaration.objects.create(client_module=self.cm["Dividendes", "Alpha"],
                                             montant=Decimal("5000"), date_paiement=date(2026, 7, 21))
        ligne = self.ligne(self.html("dividendes_gestion"), "Alpha")
        self.assertIn('data-tri="5000"', ligne)
        self.assertIn('data-tri="2026-07-21"', ligne)
        ligne = self.ligne(self.html("tvs_gestion"), "Alpha")
        self.assertIn('data-tri="0"', ligne)             # aucun véhicule

    def test_valeur_calculee_triee_sur_l_affichage(self):
        ancienne = AnneeFiscale.objects.create(annee=2025)
        module = self.cm["CFE", "Alpha"].module
        ancien = ClientModuleFiscal.objects.create(client=self.alpha, module=module, annee=ancienne)
        CFEDeclaration.objects.create(client_module=ancien, acompte_cfe="100", solde_cfe="250")
        ligne = self.ligne(self.html("cfe_gestion"), "Alpha")
        self.assertRegex(ligne, r'<td data-tri="350" class="cell-edit col-largeur"[^>]*data-colonne="n_1"')

    def test_franchise_et_exoneres(self):
        for regime in ("FR", "EXO"):
            module = TVAModule.objects.create(annee=self.tva, type=regime)
            TVAClientAnnee.objects.create(client=Client.objects.create(nom=f"Client {regime}", numero=7),
                                          annee=self.tva, module=module)
        SuiviComptable.objects.create(client=Client.objects.get(nom="Client FR"), annee=2026,
                                      ca_actuel=Decimal("12345.50"))
        html = self.html("tva_gestion_fr_exo")
        self.assertEqual(html.count('data-tri-type="nombre">' + BOUTON_TRI + "N°<"), 2)
        self.assertEqual(html.count('data-tri-type="texte">' + BOUTON_TRI + "Client<"), 2)
        self.assertEqual(html.count('data-tri-type="nombre">' + BOUTON_TRI + "CA actuel<"), 1)
        self.assertIn('<td class="num" data-tri="12346">12 346</td>', html)
        self.assertIn('data-tri="Client FR"', html)
        self.assertIn("js/tri.js", html)

    def test_detail_tvs_non_triable(self):
        html = self.html("tvs_gestion")
        self.assertNotIn("data-tri-type", html.split("</thead>")[1])


class MasquerPagesTests(BasePages):
    def test_libelle_selon_la_date(self):
        cas = [
            (date(2026, 12, 8), {"tva_gestion_ca3m": "novembre", "tva_gestion_ca3t": "T3",
                                 "tva_gestion_ca12": "Acompte 2", "urssaf_mensuel_gestion": "novembre",
                                 "urssaf_trimestriel_gestion": "T3", "is_gestion": "Acompte 4",
                                 "cvae_gestion": "Solde"}),
            (date(2026, 7, 15), {"tva_gestion_ca3m": "juin", "tva_gestion_ca3t": "T2",
                                 "tva_gestion_ca12": "Acompte 1", "urssaf_mensuel_gestion": "juin",
                                 "urssaf_trimestriel_gestion": "T2", "is_gestion": "Acompte 3",
                                 "cvae_gestion": "Acompte 2"}),
            # Janvier 2027 : l'année 2026 est passée → décembre, T4, Solde.
            (date(2027, 1, 15), {"tva_gestion_ca3m": "décembre", "tva_gestion_ca3t": "T4",
                                 "tva_gestion_ca12": "Solde", "urssaf_mensuel_gestion": "décembre",
                                 "urssaf_trimestriel_gestion": "T4", "is_gestion": "Solde",
                                 "cvae_gestion": "Solde"}),
        ]
        for jour, attendus in cas:
            for nom, periode in attendus.items():
                with self.subTest(jour=jour, page=nom):
                    annee = self.tva if nom.startswith("tva") else self.fisc
                    html = self.html(nom, annee, jour)
                    self.assertEqual(self.bouton_masquer(html),
                                     [f"Masquer les déclarations traitées ({periode})"])
                    self.assertIn('data-masquer-valeurs="VERT_CLAIR VERT_FONCE NA"', html)
                    self.assertIn('data-libelle-actif="Afficher toutes les déclarations"', html)

    def test_colonne_masquee_celle_des_indicateurs(self):
        html = self.html("tva_gestion_ca3m")
        self.assertIn('data-masquer-lignes="tableau-ca3m" data-masquer-colonne="novembre"', html)
        self.assertIn("Dernier mois échu", html)
        html = self.html("is_gestion")
        self.assertIn('data-masquer-lignes="tableau-fiscal" data-masquer-colonne="acompte_4"', html)

    def test_sans_periode_pas_de_bouton(self):
        # Année future : aucun mois ni trimestre échu.
        for nom in ("tva_gestion_ca3m", "tva_gestion_ca3t"):
            with self.subTest(nom):
                self.assertEqual(self.bouton_masquer(self.html(nom, self.tva_future)), [])
        for nom in ("urssaf_mensuel_gestion", "urssaf_trimestriel_gestion"):
            with self.subTest(nom):
                self.assertEqual(self.bouton_masquer(self.html(nom, self.fisc_future)), [])
        # Janvier : pas encore de mois échu pour la CA3M de l'année.
        self.assertEqual(self.bouton_masquer(self.html("tva_gestion_ca3m", self.tva, date(2026, 1, 15))), [])

    def test_autres_pages(self):
        self.assertEqual(self.bouton_masquer(self.html("cfe_gestion")), ["Masquer les CFE acceptées"])
        self.assertIn('data-masquer-colonne="solde" data-masquer-valeurs="VERT_FONCE NA"',
                      re.sub(r"\s+", " ", self.html("cfe_gestion")))
        for nom in ("tvs_gestion", "desdeb_gestion", "dividendes_gestion", "tva_gestion_fr_exo"):
            with self.subTest(nom):
                self.assertEqual(self.bouton_masquer(self.html(nom)), [])


class DefilementTests(BasePages):
    def colonne_visee(self, html):
        return [re.sub(r"<[^>]*>", "", th).strip() for th in self.entetes(html) if "data-defiler" in th]

    def test_periode_en_cours_de_traitement(self):
        cas = [
            (date(2026, 12, 8), {"tva_gestion_ca3m": "Nov.", "tva_gestion_ca3t": "T3",
                                 "urssaf_mensuel_gestion": "Nov.", "urssaf_trimestriel_gestion": "T3",
                                 "desdeb_gestion": "Nov."}),
            (date(2026, 7, 15), {"tva_gestion_ca3m": "Juin", "tva_gestion_ca3t": "T2",
                                 "urssaf_mensuel_gestion": "Juin", "urssaf_trimestriel_gestion": "T2",
                                 "desdeb_gestion": "Juin"}),
        ]
        for jour, attendus in cas:
            for nom, colonne in attendus.items():
                with self.subTest(jour=jour, page=nom):
                    annee = self.tva if nom.startswith("tva") else self.fisc
                    self.assertEqual(self.colonne_visee(self.html(nom, annee, jour)), [colonne])

    def test_pas_de_defilement(self):
        for nom in ("tva_gestion_ca12", "is_gestion", "cfe_gestion", "cvae_gestion", "tvs_gestion",
                    "dividendes_gestion"):
            with self.subTest(nom):
                self.assertEqual(self.colonne_visee(self.html(nom)), [])
        # Année future : aucune période échue.
        self.assertEqual(self.colonne_visee(self.html("tva_gestion_ca3m", self.tva_future)), [])
        self.assertEqual(self.colonne_visee(self.html("desdeb_gestion", self.fisc_future)), [])
