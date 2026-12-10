"""Phase 4.5a : onglet ECF, inscriptions communes Juridique / ECF, pages des
années au nouveau thème, page commune des trois tableaux (docs/theme.md § 7)."""

import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from cabinet_compta import menu
from dossiers.models import Client, TVAAnnee, TVAClientAnnee, TVAModule

from .models import ClotureAnnee, ClotureExperimentaleCellule, ClotureExperimentaleLigne as Ligne
from .views import COLONNES_ECF, TABLEAUX

STATIC = Path(settings.BASE_DIR) / "dossiers" / "static"


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("cabinet", password="x", is_staff=True)
        cls.cloture = ClotureAnnee.objects.create(annee=2026)
        cls.alpha = Client.objects.create(numero=10, nom="Alpha", forme_juridique="SARL", date_cloture="31/12")
        cls.beta = Client.objects.create(numero=20, nom="Beta", forme_juridique="SAS", date_cloture="30/06")
        cls.cloture.clients.add(cls.alpha, cls.beta)

    def setUp(self):
        self.client.force_login(self.user)

    def url(self, nom, client=None):
        return reverse(nom, args=[self.cloture.pk, (client or self.alpha).pk])

    def inscrire(self, tableau, client=None):
        return Ligne.objects.create(cloture=self.cloture, client=client or self.alpha, tableau=tableau)

    def sauver(self, **valeurs):
        donnees = {"tableau": "ecf", "cloture_id": self.cloture.pk, "client_id": self.alpha.pk,
                   "column": "fec_format", "text": "OK", "color": "gray", "version": 0}
        donnees.update(valeurs)
        return self.client.post(reverse("sauvegarder_cellule_experimentale"),
                                data=json.dumps(donnees), content_type="application/json")

    def lignes(self, nom, annee=2026, cle="lignes"):
        """Lignes du tableau principal (« lignes ») ou des archivés (« archives », 4.5b)."""
        return self.client.get(reverse(nom), {"annee": annee}).context["donnees"][cle]


class EcfTests(Base):
    def test_colonnes_dans_l_ordre_avec_texte_au_survol(self):
        self.assertEqual([c.cle for c in COLONNES_ECF], [
            "fec_format", "fec_qualite", "caisse", "conservation", "regime_resultats",
            "regime_tva_ecf", "amortissements", "provisions", "charges_a_payer", "except_tva",
            "compte_rendu"])
        self.assertEqual(COLONNES_ECF[0].libelle, "1 Format FEC")
        self.assertEqual(COLONNES_ECF[9].libelle, "10 Except. / TVA")
        self.assertEqual(COLONNES_ECF[-1].as_json()["survol"], "Compte rendu de mission")
        # Suivi Clôture et Juridique : même libellé au survol
        self.assertEqual(TABLEAUX["cloture"]["colonnes"][0].as_json()["survol"], "Pré-révision")

    def test_colonnes_d_identite(self):
        commune = ("statut", "numero", "client", "forme", "cloture")
        self.assertEqual(TABLEAUX["cloture"]["identite"], commune)
        self.assertEqual(TABLEAUX["juridique"]["identite"], commune)
        self.assertEqual(TABLEAUX["ecf"]["identite"], commune + ("regime",))
        donnees = self.client.get(reverse("suivi_ecf")).context["donnees"]
        self.assertEqual([c["cle"] for c in donnees["identite"]], list(commune) + ["regime"])
        self.assertEqual([c["largeur"] for c in donnees["identite"][:3]], [44, 64, 260])
        self.assertEqual(donnees["identite"][0]["tri"], "")  # statut non triable

    def test_regime_tva_lu_comme_au_suivi_comptable(self):
        self.inscrire("ecf")
        self.inscrire("ecf", self.beta)
        for annee, code in ((2025, "CA3M"), (2026, "CA12")):
            tva = TVAAnnee.objects.create(annee=annee)
            TVAClientAnnee.objects.create(client=self.alpha, annee=tva,
                                          module=TVAModule.objects.create(annee=tva, type=code))
        regimes = {l["client"]: l["regime"] for l in self.lignes("suivi_ecf")}
        self.assertEqual(regimes, {"Alpha": "Annuel", "Beta": "—"})

    def test_seuls_les_inscrits_et_rien_n_est_cree(self):
        self.inscrire("ecf")
        nombre = Ligne.objects.count()
        self.assertEqual([l["client"] for l in self.lignes("suivi_ecf")], ["Alpha"])
        self.assertEqual(Ligne.objects.count(), nombre)

    def test_saisie_refusee_sans_inscription(self):
        reponse = self.sauver()
        self.assertEqual(reponse.status_code, 404)
        self.assertIn("pas inscrit à l'ECF", reponse.json()["error"])
        self.assertFalse(Ligne.objects.exists())

    def test_saisie_et_statut(self):
        ligne = self.inscrire("ecf")
        reponse = self.sauver()
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "En cours")
        self.assertEqual(ClotureExperimentaleCellule.objects.get().ligne, ligne)
        # Colonne d'un autre tableau refusée
        self.assertEqual(self.sauver(column="pre_revision", version=1).status_code, 400)

    def test_statut_termine_sur_les_colonnes_de_l_ecf(self):
        self.inscrire("ecf")
        version = 0
        for colonne in COLONNES_ECF:
            reponse = self.sauver(column=colonne.cle, color="dark_green", version=version)
            version = reponse.json()["version"]
        self.assertEqual(reponse.json()["statut_code"], "termine")
        self.assertEqual(reponse.json()["statut"], "Terminé")


class InscriptionsTests(Base):
    def test_ajout_de_clients_avec_ecf(self):
        nouveau = Client.objects.create(numero=30, nom="Gamma", forme_juridique="SARL")
        sans_cloture = Client.objects.create(numero=40, nom="Delta", forme_juridique="SARL")
        self.client.post(reverse("cloture_add_clients", args=[self.cloture.pk]), {
            "cloture": [nouveau.pk], "ecf": [nouveau.pk, sans_cloture.pk], "juridique": [sans_cloture.pk]})
        self.assertIn(nouveau, self.cloture.clients.all())
        self.assertNotIn(sans_cloture, self.cloture.clients.all())
        self.assertEqual(list(Ligne.objects.values_list("client__nom", "tableau")), [("Gamma", "ecf")])

    def test_page_d_ajout_cases_dependantes(self):
        Client.objects.create(numero=30, nom="Gamma", forme_juridique="SARL")
        page = self.client.get(reverse("cloture_add_clients", args=[self.cloture.pk]))
        html = page.content.decode()
        gamma = Client.objects.get(nom="Gamma").pk
        self.assertIn(f'id="cloture-{gamma}"', html)
        self.assertEqual(html.count(f'data-coche-si="cloture-{gamma}"'), 2)  # Juridique et ECF
        self.assertIn('data-filtre-lignes="tableau-ajout"', html)

    def test_ajouter_et_retirer_l_ecf(self):
        self.assertRedirects(self.client.post(self.url("cloture_add_ecf")),
                             reverse("cloture_detail", args=[self.cloture.pk]))
        self.client.post(self.url("cloture_add_ecf"))
        self.assertEqual(Ligne.objects.filter(tableau="ecf").count(), 1)
        self.client.post(self.url("cloture_remove_ecf"))
        self.assertFalse(Ligne.objects.exists())

    def test_jamais_d_ecf_sans_cloture(self):
        gamma = Client.objects.create(numero=30, nom="Gamma", forme_juridique="SARL")
        self.assertEqual(self.client.post(self.url("cloture_add_ecf", gamma)).status_code, 404)
        self.assertFalse(Ligne.objects.exists())

    def test_retirer_ecf_garde_le_juridique(self):
        self.inscrire("juridique")
        self.inscrire("ecf")
        self.client.post(self.url("cloture_remove_ecf"))
        self.assertEqual(list(Ligne.objects.values_list("tableau", flat=True)), ["juridique"])

    def test_retirer_le_client_supprime_juridique_et_ecf(self):
        ecf = self.inscrire("ecf")
        ClotureExperimentaleCellule.objects.create(ligne=ecf, colonne="caisse", texte="Attestation")
        self.inscrire("juridique")
        suivi = self.inscrire("cloture")
        autre = self.inscrire("ecf", self.beta)
        self.client.post(self.url("cloture_remove_client"))
        self.assertEqual(set(Ligne.objects.values_list("pk", flat=True)), {suivi.pk, autre.pk})
        for nom in ("tableau_experimental_cloture", "suivi_juridique", "suivi_ecf"):
            self.assertNotIn("Alpha", [l["client"] for l in self.lignes(nom)], nom)

    def test_confirmation_du_retrait_previent_des_donnees(self):
        detail = reverse("cloture_detail", args=[self.cloture.pk])
        self.inscrire("juridique")
        ecf = self.inscrire("ecf")
        html = self.client.get(detail).content.decode()
        self.assertIn("Ses lignes Juridique et ECF (vides) seront supprimées.", html)
        self.assertNotIn("anciennes fiches", html)
        ClotureExperimentaleCellule.objects.create(ligne=ecf, colonne="caisse", couleur="yellow")
        html = self.client.get(detail).content.decode()
        self.assertIn("Attention : ses lignes ECF contiennent des données, elles seront supprimées.", html)
        self.assertIn("Retirer Alpha de l&#x27;ECF ? Attention : sa ligne contient des données", html)
        self.assertIn("Retirer Alpha du Juridique ?", html)

    def test_page_de_l_annee(self):
        self.inscrire("ecf")
        page = self.client.get(reverse("cloture_detail", args=[self.cloture.pk]))
        self.assertContains(page, "Retour aux années de clôture")
        self.assertContains(page, f'href="{reverse("cloture_home")}"')
        for nom in ("tableau_experimental_cloture", "suivi_juridique", "suivi_ecf"):
            self.assertContains(page, f'href="{reverse(nom)}?annee=2026"')
        self.assertContains(page, f'action="{self.url("cloture_remove_ecf")}"')
        self.assertContains(page, f'action="{self.url("cloture_add_juridique")}"')
        self.assertContains(page, 'data-filtre-lignes="tableau-annee"')


class AnneesTests(Base):
    def test_page_unique_liste_et_formulaire(self):
        page = self.client.get(reverse("cloture_home"))
        self.assertContains(page, f'action="{reverse("cloture_create")}"')
        self.assertContains(page, "Clôture 2026")

    def test_creation(self):
        reponse = self.client.post(reverse("cloture_create"), {"annee": "2027"})
        annee = ClotureAnnee.objects.get(annee=2027)
        self.assertRedirects(reponse, reverse("cloture_detail", args=[annee.pk]))

    def test_annee_en_double_refusee(self):
        reponse = self.client.post(reverse("cloture_create"), {"annee": "2026"}, follow=True)
        self.assertRedirects(reponse, reverse("cloture_home"))
        self.assertContains(reponse, "L&#x27;année 2026 existe déjà.")
        self.assertEqual(ClotureAnnee.objects.filter(annee=2026).count(), 1)

    def test_annee_invalide_refusee(self):
        for valeur in ("", "26", "20266", "abcd", "2026 "):
            with self.subTest(valeur=valeur):
                self.client.post(reverse("cloture_create"), {"annee": valeur})
        self.assertEqual(ClotureAnnee.objects.count(), 1)

    def test_ouvrir_la_creation_mene_aux_annees_sans_rien_ecrire(self):
        reponse = self.client.get(reverse("cloture_create"))
        self.assertRedirects(reponse, reverse("cloture_home"))
        self.assertEqual(ClotureAnnee.objects.count(), 1)


class PageCommuneTests(Base):
    def test_trois_tableaux_meme_page(self):
        self.inscrire("juridique")
        self.inscrire("ecf")
        for nom, titre in (("tableau_experimental_cloture", "Suivi Clôture"),
                           ("suivi_juridique", "Juridique"), ("suivi_ecf", "ECF")):
            with self.subTest(page=nom):
                page = self.client.get(reverse(nom), {"annee": 2026})
                self.assertTemplateUsed(page, "cloture/suivi.html")
                self.assertContains(page, f'<h1 class="page-title">{titre}</h1>', html=False)
                self.assertContains(page, '<p class="page-eyebrow">Clôture · 2026</p>', html=False)
                self.assertContains(page, f'href="{reverse("cloture_add_clients", args=[self.cloture.pk])}"')
                self.assertContains(page, 'class="select-inline"')
                self.assertContains(page, "/static/vendor/tabulator/tabulator.min.js")
                self.assertNotContains(page, "unpkg")
                self.assertNotContains(page, "Statut général")
                self.assertNotContains(page, "Masquer les terminés")

    def test_sans_annee(self):
        ClotureAnnee.objects.all().delete()
        page = self.client.get(reverse("tableau_experimental_cloture"))
        self.assertContains(page, "Aucune année de clôture")
        self.assertNotContains(page, "Ajouter des clients")
        self.assertNotContains(page, "tabulator.min.js")

    def test_adresses(self):
        self.assertEqual(reverse("tableau_experimental_cloture"), "/cloture/suivi/")
        self.assertEqual(reverse("suivi_ecf"), "/cloture/suivi-ecf/")
        # L'adresse de sauvegarde ne change pas (un onglet ouvert continue)
        self.assertEqual(reverse("sauvegarder_cellule_experimentale"),
                         "/cloture/tableau-experimental/sauvegarder-cellule/")

    def test_ancienne_adresse_redirige_en_301_avec_l_annee(self):
        reponse = self.client.get("/cloture/tableau-experimental/", {"annee": 2026})
        self.assertEqual(reponse.status_code, 301)
        self.assertEqual(reponse["Location"], "/cloture/suivi/?annee=2026")

    def test_statut_a_faire(self):
        self.assertEqual(dict(Ligne.STATUT_CHOICES)["non_commence"], "À faire")
        page = self.client.get(reverse("tableau_experimental_cloture"))
        self.assertEqual(page.context["donnees"]["lignes"][0]["statut"], "À faire")
        self.assertContains(page, '<span class="kpi-label">À faire</span>', html=False)
        self.assertNotContains(page, "Non commencé")
        self.assertNotIn("Non commencé", (STATIC / "js" / "suivi_cloture.js").read_text(encoding="utf-8"))

    def test_indicateurs_sans_les_archives_et_apres_enregistrement(self):
        gamma = Client.objects.create(numero=30, nom="Gamma", forme_juridique="SARL")
        self.cloture.clients.add(gamma)
        gamma.archive = True
        gamma.save()
        Client.objects.filter(pk=gamma.pk).update(date_archivage=date(2026, 5, 1))
        page = self.client.get(reverse("tableau_experimental_cloture"))
        self.assertEqual(len(page.context["donnees"]["lignes"]), 2)
        self.assertEqual(len(page.context["donnees"]["archives"]), 1)  # archivé visible, à part (4.5b)
        nombres = {c["cle"]: c["nombre"] for c in page.context["cartes"]}
        self.assertEqual(nombres, {"tous": 2, "termine": 0, "en_cours": 0, "non_commence": 2})
        reponse = self.sauver(tableau="cloture", column="liasse", color="yellow")
        self.assertEqual(reponse.json()["indicateurs"],
                         {"tous": 2, "termine": 0, "en_cours": 1, "non_commence": 1})

    def test_archive_grise_non_cliquable_saisie_permise(self):
        Client.objects.filter(pk=self.alpha.pk).update(archive=True, date_archivage=date(2026, 3, 1))
        alpha = {l["client"]: l for l in self.lignes("tableau_experimental_cloture", cle="archives")}["Alpha"]
        self.assertTrue(alpha["archive"])
        self.assertEqual(alpha["url"], "")
        self.assertEqual(self.sauver(tableau="cloture", column="liasse").status_code, 200)

    def test_valeurs_de_tri(self):
        alpha = {l["client"]: l for l in self.lignes("tableau_experimental_cloture")}["Alpha"]
        self.assertEqual(alpha["tri"]["cloture"], "12-31")
        self.assertEqual(alpha["tri"]["numero"], "10")
        self.assertEqual(alpha["url"], reverse("fiche_client", args=[self.alpha.pk]))

    def test_ordre_par_defaut_sans_accents(self):
        for nom in ("Écho", "Zèbre", "delta"):
            self.cloture.clients.add(Client.objects.create(nom=nom, forme_juridique="SARL"))
        noms = [l["client"] for l in self.lignes("tableau_experimental_cloture")]
        self.assertEqual(noms, ["Alpha", "Beta", "delta", "Écho", "Zèbre"])


class MenuEtFichiersTests(TestCase):
    def test_menu_cloture(self):
        (section,) = [s for s in menu.MENU_CABINET if s.titre == "Clôture"]
        self.assertEqual([(l.libelle, l.url, l.icone) for l in section.elements], [
            ("Suivi Clôture", "tableau_experimental_cloture", "grille"),
            ("Juridique", "suivi_juridique", "balance"),
            ("ECF", "suivi_ecf", "bouclier"),
        ])
        inscriptions = [l for l in menu.tous_les_liens(menu.MENU_CABINET) if l.libelle == "Inscriptions clôture"]
        self.assertEqual(inscriptions[0].url, "cloture_home")

    def test_tabulator_heberge_avec_sa_licence(self):
        dossier = STATIC / "vendor" / "tabulator"
        self.assertIn("Tabulator v6.6.1", (dossier / "tabulator.min.js").read_text(encoding="utf-8")[:80])
        self.assertTrue((dossier / "tabulator.min.css").exists())
        self.assertIn("MIT", (dossier / "LICENSE").read_text(encoding="utf-8"))

    def test_filtres_js_ignore_un_tableau_qui_n_est_pas_un_table(self):
        script = (STATIC / "js" / "filtres.js").read_text(encoding="utf-8")
        self.assertIn('element.tagName !== "TABLE"', script)

    def test_collage_controle(self):
        """Ctrl+V : jamais dans les colonnes d'identité ; cases refusées signalées."""
        script = (STATIC / "js" / "suivi_cloture.js").read_text(encoding="utf-8")
        self.assertIn("clipboardPasteAction: collerPlage", script)
        self.assertIn("if (!row || !EST_SUIVI[champ]) {", script)
        self.assertIn("cases non collées", script)
