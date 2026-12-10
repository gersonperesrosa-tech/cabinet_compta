"""URSSAF mensuelle et trimestrielle au nouveau thème (phase 4.3a).

Pages de gestion construites comme la TVA (dossiers/gestion_periodes.py,
gabarits gestion/_*.html), saisie dans le tableau par le point d'entrée commun
de la fiscalité fiscal_cellule, anciennes adresses redirigées (301).
"""

import json
import re
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client as Navigateur
from django.test import TestCase
from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.models import (
    AnneeFiscale,
    AuditLog,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    SuiviComptable,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
)
from dossiers.test_tva_ca3m import figer_la_date, sans_indicateurs
from dossiers.views.fiscal_gestion import CELLULES_FISCAL, GESTIONS_FISCALES

AUJOURDHUI = date(2026, 12, 7)


class BaseURSSAF(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.annee_prec = AnneeFiscale.objects.create(annee=2025)
        cls.mensuel = ModuleFiscal.objects.create(nom="URSSAF Mensuel")
        cls.trimestriel = ModuleFiscal.objects.create(nom="URSSAF Trimestriel")
        cls.tvs_module = ModuleFiscal.objects.create(nom="Autre")  # module non déclaré

        def inscrire(nom, module, numero=None, archive=False, annee=None):
            client = Client.objects.create(nom=nom, forme_juridique="SARL", numero=numero,
                                           archive=archive)
            return ClientModuleFiscal.objects.create(
                client=client, module=module, annee=annee or cls.annee)

        cls.m_gamma = inscrire("Gamma M", cls.mensuel, numero=103)
        cls.m_alpha = inscrire("Alpha M", cls.mensuel, numero=101)
        cls.m_beta = inscrire("beta M", cls.mensuel, numero=102)
        cls.m_delta = inscrire("Delta M", cls.mensuel, numero=104, archive=True)
        cls.m_eta = inscrire("Éta M", cls.mensuel, numero=105)
        cls.t_alpha = inscrire("Alpha T", cls.trimestriel, numero=201)
        cls.t_beta = inscrire("beta T", cls.trimestriel, numero=202)
        cls.t_delta = inscrire("Delta T", cls.trimestriel, numero=204, archive=True)
        cls.tvs_alpha = ClientModuleFiscal.objects.create(
            client=cls.m_alpha.client, module=cls.tvs_module, annee=cls.annee)

    def setUp(self):
        figer_la_date(self, AUJOURDHUI)
        self.client.force_login(self.staff)

    def ouvrir(self, nom, params=None):
        """Ouvre la page et vérifie qu'elle n'écrit rien (journal d'audit excepté)."""
        avant = photo_de_la_base()
        reponse = self.client.get(reverse(nom), params or {})
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(apres, avant)
        return reponse

    def html(self, nom, params=None):
        return self.ouvrir(nom, params).content.decode()

    def lignes(self, html, tableau=1):
        """Lignes du tableau principal (1) ou des clients archivés (2, 4.5b)."""
        parties = html.split("</thead>")
        if len(parties) <= tableau:
            return []
        return [re.sub(r"\s+", " ", li)
                for li in re.findall(r"<tr.*?</tr>", parties[tableau].split("</tbody>")[0], re.S)]

    def ligne(self, html, nom):
        """Ligne d'un client, dans le tableau principal ou celui des archivés."""
        (ligne,) = [li for li in self.lignes(html) + self.lignes(html, 2) if f'data-recherche="{nom} ' in li]
        return ligne

    def entetes(self, html):
        thead = re.search(r"<thead>.*?</thead>", html, re.S).group()
        return [re.sub(r"<.*?>", "", th).strip() for th in re.findall(r"<th.*?</th>", thead, re.S)]

    def kpis(self, html):
        return [re.sub(r"\s+", " ", re.sub(r"<.*?>", " ", k)).strip()
                for k in re.findall(r'<div class="kpi">.*?</div>', html, re.S)]

    def poster(self, cm, colonne, champ, valeur, avant=""):
        return self.client.post(reverse("fiscal_cellule"), json.dumps(
            {"ligne": cm.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant}),
            content_type="application/json")

    def assert_refus(self, reponse, code, message):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        self.assertIn(message, reponse.json()["erreur"])

    def derniere_action(self):
        return AuditLog.objects.filter(app="dossiers").latest("pk").action


# ----------------------------------------------------
#   PAGES
# ----------------------------------------------------

class PageMensuelleTests(BaseURSSAF):
    def test_page(self):
        reponse = self.ouvrir("urssaf_mensuel_gestion")
        self.assertTemplateUsed(reponse, "layout/app.html")
        html = reponse.content.decode()
        self.assertIn("URSSAF mensuelle", html)
        self.assertIn("Fiscal · URSSAF · 2026", html)
        self.assertEqual(self.entetes(html)[1:], [
            "N°", "Client", "Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.",
            "Août", "Sept.", "Oct.", "Nov.", "Déc."])
        # Pas de responsable, d'échéance, d'initiales ni de bouton de validation
        for absent in ("Resp.", "Échéance", "cell-ini", "Valider les télétransmissions"):
            self.assertNotIn(absent, html)
        self.assertIn(f'data-url="{reverse("fiscal_cellule")}"', html)
        self.assertIn('data-palette="palette-statuts"', html)
        self.assertIn('id="palette-statuts"', html)

    def test_tri_alphabetique_archives_compris(self):
        html = self.html("urssaf_mensuel_gestion")
        noms = [re.search(r'data-recherche="(.*?) \d', li).group(1) for li in self.lignes(html)]
        # Accents ignorés : « Éta » avant Gamma, pas après Z. Delta M (archivé) :
        # tableau des archivés (4.5b).
        self.assertEqual(noms, ["Alpha M", "beta M", "Éta M", "Gamma M"])
        self.assertEqual([re.search(r'data-recherche="(.*?) \d', li).group(1) for li in self.lignes(html, 2)],
                         ["Delta M"])

    def test_mois_en_cours_mis_en_avant(self):
        html = self.html("urssaf_mensuel_gestion")
        self.assertRegex(html, r'<th class="num is-current" title="Décembre"[^>]*><button type="button" class="th-tri">Déc\.<')
        self.assertEqual(self.ligne(html, "Alpha M").count("is-current"), 1)
        # Année passée : rien n'est mis en avant
        html = self.html("urssaf_mensuel_gestion", {"annee": self.annee_prec.pk})
        self.assertNotIn("is-current", html)

    def test_pastilles_sept_statuts_et_legende(self):
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, urssaf_mars=Decimal("1240"),
                                       statut_urssaf_mars="ROUGE", statut_urssaf_avril="NA")
        html = self.html("urssaf_mensuel_gestion")
        ligne = self.ligne(html, "Alpha M")
        self.assertIn("1 240", ligne)
        self.assertIn('data-valeur="ROUGE" data-classe="rejete"', ligne)
        self.assertIn('title="Rejeté"', ligne)
        self.assertIn('title="Non concerné"', ligne)
        self.assertEqual(ligne.count('title="À faire"'), 10)  # BLANC = « À faire »
        for libelle in ("À faire", "À envoyer client", "Envoyé client", "Télétransmis",
                        "Accepté", "Rejeté", "Non concerné"):
            self.assertIn(f'<span class="legend-item"><span class="dot', html)
            self.assertIn(libelle, html.split('class="legend"')[1])
        self.assertNotIn("Blanc", html)

    def test_nom_vers_la_fiche_client(self):
        html = self.html("urssaf_mensuel_gestion")
        self.assertIn(f'<a href="{reverse("fiche_client", args=[self.m_alpha.client.pk])}">Alpha M</a>',
                      self.ligne(html, "Alpha M"))

    def test_client_archive_non_cliquable_et_en_lecture_seule(self):
        URSSAFMensuelle.objects.create(client_module=self.m_delta, urssaf_janvier=5)
        ligne = self.ligne(self.html("urssaf_mensuel_gestion"), "Delta M")
        self.assertIn('class="is-archived"', ligne)
        self.assertNotIn("Archivé</span>", ligne)   # le titre du tableau le dit (4.5b)
        self.assertNotIn("<a ", ligne)
        for attribut in ("data-cell ", "tabindex", "<button"):
            self.assertNotIn(attribut, ligne)
        self.assertIn(">5<", ligne)

    def test_filtre_par_nom_archives_compris(self):
        html = self.html("urssaf_mensuel_gestion")
        self.assertIn('data-filtre-lignes="tableau-fiscal tableau-fiscal-archives"', html)
        self.assertIn('data-filtre-vide="tableau-fiscal"', html)
        self.assertEqual(len(re.findall(r'<tr data-recherche="', html)), 5)
        self.assertIn('<tr data-recherche="Delta M 104" class="is-archived">', html)

    def test_statut_du_suivi_comptable_en_premiere_colonne(self):
        SuiviComptable.objects.create(client=self.m_alpha.client, annee=2026,
                                      statut="termine", statut_mois=date(2026, 12, 1))
        Client.objects.filter(pk=self.m_alpha.client.pk).update(module_saisie=True)
        ligne = self.ligne(self.html("urssaf_mensuel_gestion"), "Alpha M")
        premiere = re.findall(r"<td.*?</td>", ligne)[0]
        self.assertIn("is-done", premiere)

    def test_aucune_ligne_creee_a_l_ouverture(self):
        self.ouvrir("urssaf_mensuel_gestion")
        self.ouvrir("urssaf_trimestriel_gestion")
        self.assertFalse(URSSAFMensuelle.objects.exists())
        self.assertFalse(URSSAFTrimestrielle.objects.exists())


class PageTrimestrielleTests(BaseURSSAF):
    def test_page(self):
        html = self.html("urssaf_trimestriel_gestion")
        self.assertIn("URSSAF trimestrielle", html)
        self.assertEqual(self.entetes(html)[1:], ["N°", "Client", "T1", "T2", "T3", "T4"])
        self.assertRegex(html, r'<th class="num is-current" title="4e trimestre[^"]*"[^>]*><button type="button" class="th-tri">T4<')
        self.assertNotIn("cell-ini", html)
        self.assertNotIn("Gamma M", html)  # inscrit au mensuel seulement

    def test_montant_et_pastille_affiches(self):
        URSSAFTrimestrielle.objects.create(client_module=self.t_alpha, urssaf_2tri=Decimal("980"),
                                           statut_urssaf_2tri="VERT_FONCE")
        ligne = self.ligne(self.html("urssaf_trimestriel_gestion"), "Alpha T")
        self.assertIn('data-valeur="980"', ligne)
        self.assertIn('title="Accepté"', ligne)


class AnneeTests(BaseURSSAF):
    def test_sans_parametre_annee_en_cours(self):
        reponse = self.ouvrir("urssaf_mensuel_gestion")
        self.assertEqual(reponse.context["annee"], self.annee)
        self.assertContains(reponse, f'<option value="{self.annee.pk}" selected>2026</option>')

    def test_sans_annee_en_cours_la_derniere(self):
        figer_la_date(self, date(2030, 3, 1))
        self.assertEqual(self.ouvrir("urssaf_mensuel_gestion").context["annee"], self.annee)

    def test_annee_choisie_par_son_id(self):
        reponse = self.ouvrir("urssaf_mensuel_gestion", {"annee": self.annee_prec.pk})
        self.assertEqual(reponse.context["annee"], self.annee_prec)
        self.assertContains(reponse, "Aucun client inscrit à l&#x27;URSSAF mensuelle pour 2025.")

    def test_annee_inconnue(self):
        self.assertEqual(self.client.get(reverse("urssaf_mensuel_gestion"), {"annee": 999}).status_code, 404)

    def test_aucune_annee_fiscale(self):
        AnneeFiscale.objects.all().delete()
        for nom in ("urssaf_mensuel_gestion", "urssaf_trimestriel_gestion"):
            with self.subTest(page=nom):
                self.assertContains(self.ouvrir(nom), "Aucune année fiscale n'est créée")


# ----------------------------------------------------
#   INDICATEURS : DERNIÈRE PÉRIODE ÉCHUE
# ----------------------------------------------------

class IndicateursTests(BaseURSSAF):
    def setUp(self):
        super().setUp()
        # Novembre (dernier mois échu le 07/12/2026) et T3 (dernier trimestre échu)
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, statut_urssaf_novembre="VERT_FONCE",
                                       statut_urssaf_decembre="VERT_FONCE")
        URSSAFMensuelle.objects.create(client_module=self.m_beta, statut_urssaf_novembre="ORANGE")
        URSSAFMensuelle.objects.create(client_module=self.m_delta, statut_urssaf_novembre="BLANC")
        URSSAFTrimestrielle.objects.create(client_module=self.t_alpha, statut_urssaf_3tri="JAUNE")
        URSSAFTrimestrielle.objects.create(client_module=self.t_beta, statut_urssaf_3tri="VERT_FONCE",
                                           statut_urssaf_4tri="ORANGE")

    def test_mensuel_dernier_mois_echu(self):
        # Archivé (Delta) exclu ; Gamma et Éta sans déclaration = à faire
        self.assertEqual(self.kpis(self.html("urssaf_mensuel_gestion")), [
            "Clients URSSAF 4 Hors clients archivés",
            "Acceptées · Novembre 1 Dernier mois échu",
            "En attente client · Novembre 1 À envoyer + envoyé client",
            "À faire · Novembre 2 Dernier mois échu",
        ])

    def test_trimestriel_dernier_trimestre_echu(self):
        self.assertEqual(self.kpis(self.html("urssaf_trimestriel_gestion")), [
            "Clients URSSAF 2 Hors clients archivés",
            "Acceptées · T3 1 Dernier trimestre échu",
            "En attente client · T3 1 À envoyer + envoyé client",
            "À faire · T3 0 Dernier trimestre échu",
        ])

    def test_annee_passee_decembre_et_t4(self):
        figer_la_date(self, date(2027, 2, 1))
        self.assertIn("Acceptées · Décembre 1 Dernier mois échu",
                      self.kpis(self.html("urssaf_mensuel_gestion", {"annee": self.annee.pk})))
        self.assertIn("En attente client · T4 1 À envoyer + envoyé client",
                      self.kpis(self.html("urssaf_trimestriel_gestion", {"annee": self.annee.pk})))

    def test_aucune_periode_echue(self):
        figer_la_date(self, date(2026, 1, 20))
        self.assertIn("Acceptées — Aucun mois échu", self.kpis(self.html("urssaf_mensuel_gestion")))
        figer_la_date(self, date(2026, 3, 31))
        self.assertIn("Acceptées — Aucun trimestre échu",
                      self.kpis(self.html("urssaf_trimestriel_gestion")))
        figer_la_date(self, date(2025, 6, 1))  # année affichée future
        self.assertIn("Acceptées — Aucun mois échu",
                      self.kpis(self.html("urssaf_mensuel_gestion", {"annee": self.annee.pk})))


# ----------------------------------------------------
#   ANCIENNES ADRESSES
# ----------------------------------------------------

class RedirectionsTests(BaseURSSAF):
    def test_anciennes_pages_de_gestion(self):
        for ancienne, nouvelle in (("urssaf_mensuel_ancienne_adresse", "urssaf_mensuel_gestion"),
                                   ("urssaf_trimestriel_ancienne_adresse", "urssaf_trimestriel_gestion")):
            with self.subTest(page=ancienne):
                reponse = self.client.get(reverse(ancienne, args=[self.annee_prec.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"],
                                 f"{reverse(nouvelle)}?annee={self.annee_prec.pk}")
        self.assertEqual(reverse("urssaf_mensuel_ancienne_adresse", args=[3]), "/dossiers/urssaf/mensuel/3/")

    def test_anciennes_pages_de_saisie(self):
        cm = ClientModuleFiscal.objects.create(
            client=self.m_alpha.client, module=self.mensuel, annee=self.annee_prec)
        for saisie, inscription, nouvelle in (
            ("urssaf_mensuel_saisie", cm, "urssaf_mensuel_gestion"),
            ("urssaf_trimestriel_saisie", self.t_alpha, "urssaf_trimestriel_gestion"),
        ):
            with self.subTest(page=saisie):
                reponse = self.client.get(reverse(saisie, args=[inscription.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"],
                                 f"{reverse(nouvelle)}?annee={inscription.annee_id}")

    def test_saisie_inconnue_ou_d_un_autre_module(self):
        for saisie, cm_id in (("urssaf_mensuel_saisie", 99999),
                              ("urssaf_mensuel_saisie", self.t_alpha.pk),
                              ("urssaf_trimestriel_saisie", self.m_alpha.pk),
                              ("urssaf_trimestriel_saisie", self.tvs_alpha.pk)):
            with self.subTest(page=saisie, cm=cm_id):
                self.assertEqual(self.client.get(reverse(saisie, args=[cm_id])).status_code, 404)

    def test_un_post_sur_une_ancienne_saisie_n_ecrit_rien(self):
        avant = photo_de_la_base()
        reponse = self.client.post(reverse("urssaf_mensuel_saisie", args=[self.m_alpha.pk]),
                                   {"urssaf_mars": "4321"})
        self.assertEqual(reponse.status_code, 301)
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")  # le journal note toute requête POST
        self.assertEqual(apres, avant)


# ----------------------------------------------------
#   CELLULE MODIFIABLE (fiscal_cellule)
# ----------------------------------------------------

class CelluleTests(BaseURSSAF):
    def test_colonnes_declarees(self):
        self.assertEqual(set(CELLULES_FISCAL),
                         {"URSSAF Mensuel", "URSSAF Trimestriel", "IS", "CFE", "CVAE",
                          "TVS", "DESDEB", "Dividendes"})
        self.assertEqual(list(CELLULES_FISCAL["URSSAF Trimestriel"]), ["t1", "t2", "t3", "t4"])
        self.assertEqual(len(CELLULES_FISCAL["URSSAF Mensuel"]), 12)
        for gestion in GESTIONS_FISCALES.values():
            for periode in gestion.periodes:
                self.assertIsNone(periode.initiales)

    def test_montant_mensuel_cree_la_ligne(self):
        reponse = self.poster(self.m_alpha, "mars", "montant", "1 240 €")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "initiales": "", "valeur": "1240",
                                          "affichage": "1 240"})
        decl = URSSAFMensuelle.objects.get()
        self.assertEqual(decl.client_module, self.m_alpha)
        self.assertEqual(decl.urssaf_mars, Decimal("1240"))
        self.assertEqual(decl.statut_urssaf_mars, "BLANC")
        self.assertIsNone(decl.urssaf_avril)
        self.assertEqual(self.derniere_action(), "URSSAF Mensuel 2026, mars, montant : (vide) → 1 240")

    def test_pastille_trimestrielle(self):
        reponse = self.poster(self.t_alpha, "t2", "statut", "ROUGE", avant="BLANC")
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "initiales": "", "valeur": "ROUGE",
                                          "classe": "rejete", "libelle": "Rejeté"})
        self.assertEqual(URSSAFTrimestrielle.objects.get().statut_urssaf_2tri, "ROUGE")
        self.assertEqual(self.derniere_action(),
                         "URSSAF Trimestriel 2026, T2, statut : À faire → Rejeté")
        # Puis un montant sur la même ligne : une seule déclaration
        self.assertEqual(self.poster(self.t_alpha, "t2", "montant", "-350").status_code, 200)
        decl = URSSAFTrimestrielle.objects.get()
        self.assertEqual((decl.urssaf_2tri, decl.statut_urssaf_2tri), (Decimal("-350"), "ROUGE"))

    def test_seule_la_cellule_modifiee_est_ecrite(self):
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, urssaf_mars=10,
                                       statut_urssaf_avril="JAUNE")
        self.poster(self.m_alpha, "mars", "montant", "20", avant="10")
        decl = URSSAFMensuelle.objects.get()
        self.assertEqual((decl.urssaf_mars, decl.statut_urssaf_avril), (Decimal("20"), "JAUNE"))

    def test_euros_entiers(self):
        for saisie in ("1 240,50", "1240.5", "12,", "abc"):
            with self.subTest(saisie=saisie):
                self.assertEqual(self.poster(self.m_alpha, "mars", "montant", saisie).status_code, 400)
        self.assert_refus(self.poster(self.m_alpha, "mars", "montant", "1 240,50"), 400,
                          "euros entiers")
        self.assertFalse(URSSAFMensuelle.objects.exists())

    def test_effacer(self):
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, urssaf_mars=10)
        self.assertEqual(self.poster(self.m_alpha, "mars", "montant", "", avant="10").json()["valeur"], "")
        self.assertIsNone(URSSAFMensuelle.objects.get().urssaf_mars)

    def test_rien_ecrit_si_inchange(self):
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, urssaf_mars=10)
        self.assertEqual(self.poster(self.m_alpha, "mars", "montant", "10", avant="10").status_code, 200)
        self.assertFalse(AuditLog.objects.filter(action__startswith="URSSAF").exists())

    def test_conflit(self):
        URSSAFMensuelle.objects.create(client_module=self.m_alpha, urssaf_mars=10,
                                       statut_urssaf_mars="JAUNE")
        self.assert_refus(self.poster(self.m_alpha, "mars", "montant", "30", avant="20"), 409,
                          "modifiée par quelqu'un d'autre")
        self.assert_refus(self.poster(self.m_alpha, "mars", "statut", "VERT_FONCE", avant="BLANC"),
                          409, "modifiée par quelqu'un d'autre")
        decl = URSSAFMensuelle.objects.get()
        self.assertEqual((decl.urssaf_mars, decl.statut_urssaf_mars), (Decimal("10"), "JAUNE"))

    def test_conflit_sur_une_ligne_creee_entre_temps(self):
        URSSAFTrimestrielle.objects.create(client_module=self.t_alpha, urssaf_1tri=5)
        self.assert_refus(self.poster(self.t_alpha, "t1", "montant", "7", avant=""), 409,
                          "modifiée par quelqu'un d'autre")

    def test_client_archive_refuse(self):
        for cm, colonne in ((self.m_delta, "mars"), (self.t_delta, "t1")):
            with self.subTest(client=cm.client.nom):
                self.assert_refus(self.poster(cm, colonne, "montant", "5"), 403, "Client archivé")
        self.assertFalse(URSSAFMensuelle.objects.exists())
        self.assertFalse(URSSAFTrimestrielle.objects.exists())

    def test_refus_divers(self):
        self.assert_refus(self.poster(self.m_alpha, "t1", "montant", "5"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.t_alpha, "mars", "montant", "5"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.m_alpha, "mars", "texte", "5"), 400, "Requête illisible")
        self.assert_refus(self.poster(self.m_alpha, "mars", "statut", "VIOLET"), 400, "Statut inconnu")
        self.assert_refus(self.poster(self.tvs_alpha, "mars", "montant", "5"), 400,
                          "Saisie directe impossible pour ce module (Autre)")
        reponse = self.client.post(reverse("fiscal_cellule"), json.dumps(
            {"ligne": 99999, "colonne": "mars", "champ": "montant", "valeur": "5", "avant": ""}),
            content_type="application/json")
        self.assert_refus(reponse, 404, "Client introuvable")
        reponse = self.client.post(reverse("fiscal_cellule"), "pas du json",
                                   content_type="application/json")
        self.assert_refus(reponse, 400, "Requête illisible")
        self.assertFalse(URSSAFMensuelle.objects.exists())

    def test_reserve_au_cabinet(self):
        client_user = User.objects.create_user("alpha", password="x")
        client_user.groups.add(Group.objects.create(name="Client"))
        partenaire = User.objects.create_user("partenaire", password="x")
        partenaire.groups.add(Group.objects.create(name="Partenaire"))
        for user in (client_user, partenaire):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertNotEqual(self.poster(self.m_alpha, "mars", "montant", "5").status_code, 200)
        self.client.logout()
        self.assertEqual(self.poster(self.m_alpha, "mars", "montant", "5").status_code, 302)
        self.assertFalse(URSSAFMensuelle.objects.exists())

    def test_get_refuse(self):
        self.assertEqual(self.client.get(reverse("fiscal_cellule")).status_code, 405)

    def test_csrf_par_en_tete_comme_le_script(self):
        # La page n'a pas de formulaire à elle : le jeton vient du layout.
        navigateur = Navigateur(enforce_csrf_checks=True)
        navigateur.force_login(self.staff)
        donnees = json.dumps({"ligne": self.m_alpha.pk, "colonne": "mars", "champ": "montant",
                              "valeur": "5", "avant": ""})
        self.assertEqual(navigateur.post(reverse("fiscal_cellule"), donnees,
                                         content_type="application/json").status_code, 403)
        page = navigateur.get(reverse("urssaf_mensuel_gestion")).content.decode()
        jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
        reponse = navigateur.post(reverse("fiscal_cellule"), donnees,
                                  content_type="application/json", headers={"X-CSRFToken": jeton})
        self.assertEqual(reponse.status_code, 200)

    def test_valeur_affichee_apres_enregistrement(self):
        self.poster(self.m_alpha, "novembre", "montant", "4321")
        self.poster(self.m_alpha, "novembre", "statut", "VERT_FONCE", avant="BLANC")
        ligne = self.ligne(self.html("urssaf_mensuel_gestion"), "Alpha M")
        self.assertIn('data-valeur="4321"', ligne)
        self.assertIn(">4 321<", ligne)
        self.assertIn('data-valeur="VERT_FONCE"', ligne)
