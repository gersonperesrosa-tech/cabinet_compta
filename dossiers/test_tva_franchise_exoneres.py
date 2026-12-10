"""Page « Franchise et exonérés » (phase 4.2c) : une seule page pour les modules
FR et EXO, purement informative ; anciennes adresses redirigées."""

import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import NoReverseMatch, reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers import statut_suivi
from dossiers.models import Client, SuiviComptable, TVAAnnee, TVAClientAnnee, TVAModule


class FranchiseExoneresTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.annee = TVAAnnee.objects.create(annee=2026)
        cls.annee_prec = TVAAnnee.objects.create(annee=2025)
        cls.modules = {
            (a.annee, code): TVAModule.objects.create(annee=a, type=code)
            for a in (cls.annee, cls.annee_prec) for code in ("FR", "EXO")
        }
        cls.zoe = cls.inscrire("Zoé", "FR", numero=3)
        cls.alpha = cls.inscrire("alpha", "FR", numero=1)
        cls.beta = cls.inscrire("Beta", "FR", numero=2, archive=True)
        cls.exo = cls.inscrire("Omega", "EXO", numero=9)
        cls.ancien = cls.inscrire("Ancien", "FR", annee=2025)

    @classmethod
    def inscrire(cls, nom, code, annee=2026, **champs):
        client = Client.objects.create(nom=nom, forme_juridique="SARL", **champs)
        module = cls.modules[(annee, code)]
        TVAClientAnnee.objects.create(client=client, annee=module.annee, module=module)
        return client

    def setUp(self):
        self.client.force_login(self.staff)

    def ouvrir(self, parametres=""):
        reponse = self.client.get(reverse("tva_gestion_fr_exo") + parametres)
        self.assertEqual(reponse.status_code, 200)
        return reponse

    def liste(self, reponse, rang):
        return reponse.context["listes"][rang]

    def noms(self, reponse, rang, cle="lignes"):
        """Noms du tableau principal (« lignes ») ou des archivés (« archives », 4.5b)."""
        return [l["client"].nom for l in self.liste(reponse, rang)[cle]]

    def ligne(self, reponse, client):
        for ligne in re.findall(r"<tr data-recherche.*?</tr>", reponse.content.decode(), flags=re.S):
            if f'title="{client.nom}"' in ligne:
                return ligne
        self.fail(f"Ligne absente : {client.nom}")

    def test_annee_la_plus_recente_et_tri_alphabetique(self):
        reponse = self.ouvrir()
        self.assertEqual(reponse.context["annee"], self.annee)
        self.assertEqual(self.noms(reponse, 0), ["alpha", "Zoé"])
        self.assertEqual(self.noms(reponse, 0, "archives"), ["Beta"])
        self.assertEqual(self.noms(reponse, 1, "archives"), [])
        self.assertEqual(self.noms(reponse, 1), ["Omega"])
        self.assertContains(reponse, "Fiscal · Déclarations TVA · 2026")

    def test_annee_choisie_et_listes_vides(self):
        reponse = self.ouvrir(f"?annee={self.annee_prec.pk}")
        self.assertEqual(self.noms(reponse, 0), ["Ancien"])
        self.assertContains(reponse, "Aucun client exonéré pour 2025.")
        TVAClientAnnee.objects.filter(annee=self.annee).delete()
        self.assertContains(self.ouvrir(), "Aucun client en franchise pour 2026.")

    def test_nombre_de_clients_singulier_et_pluriel(self):
        reponse = self.ouvrir()
        # Le titre ne compte que les actifs (4.5b) : Beta, archivé, est à part.
        self.assertContains(reponse, "Franchise · 2 clients</h2>")
        self.assertContains(reponse, "Exonérés · 1 client</h2>")

    def test_filtre_commun_et_message_par_carte(self):
        html = self.ouvrir().content.decode()
        self.assertEqual(html.count("data-filtre-lignes="), 1)
        self.assertIn('data-filtre-lignes="tableau-fr tableau-fr-archives tableau-exo"', html)
        for tableau in ("tableau-fr", "tableau-exo"):
            self.assertIn(f'data-filtre-vide="{tableau}" hidden>Aucun client ne correspond au filtre.', html)
        # Archivés de chaque carte sous elle, repliés ; Exonérés n'en a pas.
        self.assertEqual(html.count('<details class="archives">'), 1)
        self.assertIn('data-archives-compte="tableau-fr-archives" data-total="1">1</span>', html)

    def test_ca_actuel_du_dernier_suivi_en_euros_entiers(self):
        # 4.4 : CA du dernier suivi du client, quelle que soit l'année affichée.
        SuiviComptable.objects.create(client=self.alpha, annee=2025, ca_actuel=Decimal("1"))
        SuiviComptable.objects.create(client=self.alpha, annee=2026, ca_actuel=Decimal("12345.00"))
        SuiviComptable.objects.create(client=self.zoe, annee=2025, ca_actuel=Decimal("999"))
        reponse = self.ouvrir()
        liste = self.liste(reponse, 0)
        cas = {l["client"].nom: l["ca"] for l in liste["lignes"] + liste["archives"]}
        self.assertEqual({nom: re.sub(r"\s", "", ca) for nom, ca in cas.items()},
                         {"alpha": "12345", "Beta": "", "Zoé": "999"})
        self.assertTrue(self.liste(reponse, 0)["avec_ca"])
        self.assertFalse(self.liste(reponse, 1)["avec_ca"])

    def test_ca_arrondi_un_demi_vers_le_haut_sans_toucher_la_base(self):
        suivi = SuiviComptable.objects.create(client=self.alpha, annee=2026)
        # 1240,50 : l'arrondi au pair de Python donnerait 1240.
        for enregistre, attendu in (("1240.50", "1241"), ("1241.50", "1242"),
                                    ("1240.49", "1240"), ("0.00", "0")):
            with self.subTest(enregistre=enregistre):
                SuiviComptable.objects.filter(pk=suivi.pk).update(ca_actuel=Decimal(enregistre))
                ca = self.liste(self.ouvrir(), 0)["lignes"][0]["ca"]
                self.assertEqual(re.sub(r"\s", "", ca), attendu)
                suivi.refresh_from_db()
                self.assertEqual(suivi.ca_actuel, Decimal(enregistre))

    def test_statut_du_suivi_en_premiere_colonne(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2026, statut="termine",
                                      statut_mois=statut_suivi.mois_courant())
        Client.objects.filter(pk__in=[self.alpha.pk, self.exo.pk]).update(module_saisie=True)
        reponse = self.ouvrir()
        premiere = self.ligne(reponse, self.alpha).split("</td>")[0]
        self.assertIn('class="suivi-doc is-done"', premiere)
        self.assertIn(f'href="{reverse("liste_suivi_comptable")}?client={self.alpha.pk}"', premiere)
        self.assertIn('class="suivi-doc is-todo"', self.ligne(reponse, self.exo))
        # Sans saisie comptable : cellule vide.
        self.assertIn('class="status-absent"', self.ligne(reponse, self.zoe).split("</td>")[0])

    def test_lien_fiche_client_et_client_archive(self):
        reponse = self.ouvrir()
        for client in (self.alpha, self.exo):
            self.assertIn(f'href="{reverse("fiche_client", args=[client.pk])}"',
                          self.ligne(reponse, client))
        ligne = self.ligne(reponse, self.beta)
        self.assertIn('class="is-archived"', ligne)
        self.assertNotIn("Archivé</span>", ligne)   # le titre du tableau le dit (4.5b)
        self.assertNotIn("<a ", ligne)

    def test_ouvrir_n_ecrit_rien(self):
        avant = photo_de_la_base()
        self.ouvrir()
        self.assertEqual(photo_de_la_base(), avant)

    def test_nombre_de_requetes_independant_du_nombre_de_clients(self):
        with CaptureQueriesContext(connection) as avant:
            self.ouvrir()
        for i in range(5):
            self.inscrire(f"Client {i}", "FR" if i % 2 else "EXO")
        with CaptureQueriesContext(connection) as apres:
            self.ouvrir()
        self.assertEqual(len(apres), len(avant))

    def test_sans_annee(self):
        TVAClientAnnee.objects.all().delete()
        TVAModule.objects.all().delete()
        TVAAnnee.objects.all().delete()
        self.assertContains(self.ouvrir(), "Aucune année de TVA")

    def test_anciennes_adresses_redirigees(self):
        cible = reverse("tva_gestion_fr_exo")
        for nom in ("tva_gestion_fr", "tva_gestion_exo"):
            for suite in ("", f"?annee={self.annee_prec.pk}"):
                with self.subTest(nom=nom, suite=suite):
                    reponse = self.client.get(reverse(nom) + suite)
                    self.assertRedirects(reponse, cible + suite, status_code=301)
        self.assertTrue(reverse("tva_gestion_fr").endswith("/tva/gestion/fr/"))
        self.assertTrue(reverse("tva_gestion_exo").endswith("/tva/gestion/exo/"))

    def test_pages_en_double_supprimees(self):
        for nom in ("tva_franchise", "tva_exoneres"):
            with self.assertRaises(NoReverseMatch):
                reverse(nom)

    def test_menu_un_seul_lien_actif(self):
        html = self.ouvrir().content.decode()
        actifs = re.findall(r'class="nav-link[^"]*\bis-active"[^>]*data-label="([^"]+)"', html)
        self.assertEqual(actifs, ["Franchise et exonérés"])
        self.assertEqual(html.count(f'href="{reverse("tva_gestion_fr_exo")}"'), 1)
        self.assertNotIn('data-label="Exonérés"', html)
