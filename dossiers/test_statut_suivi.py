"""Statut du suivi comptable (phase 4.1a) : migration 0030, règle mensuelle,
fiche, affichage, suppression de la remise à zéro."""

from datetime import date
from unittest import mock

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.template.loader import render_to_string
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import NoReverseMatch, reverse

from dossiers import statut_suivi as regle
from dossiers.models import Client, SuiviComptable, TVAAnnee, TVAClientAnnee, TVAModule

AUJOURDHUI = date(2026, 12, 15)
CE_MOIS = date(2026, 12, 1)
MOIS_DERNIER = date(2026, 11, 1)


def aujourd_hui(jour=AUJOURDHUI):
    """Fige la date du jour lue par dossiers/statut_suivi.py."""
    return mock.patch("dossiers.statut_suivi.timezone.localdate", return_value=jour)


def migrer(cible):
    MigrationExecutor(connection).migrate([cible])


def revenir_a_la_derniere():
    executeur = MigrationExecutor(connection)
    executeur.migrate(executeur.loader.graph.leaf_nodes())


# ----------------------------------------------------
#   MIGRATION 0030
# ----------------------------------------------------

class MigrationStatutTests(TransactionTestCase):
    AVANT = ("dossiers", "0029_client_date_archivage")
    APRES = ("dossiers", "0030_suivicomptable_statut")

    def setUp(self):
        migrer(self.AVANT)
        self.addCleanup(revenir_a_la_derniere)

    def test_les_quatre_combinaisons_des_cases(self):
        ancien = MigrationExecutor(connection).loader.project_state([self.AVANT]).apps
        AncienClient = ancien.get_model("dossiers", "Client")
        AncienSuivi = ancien.get_model("dossiers", "SuiviComptable")
        cas = {
            # (saisie_en_cours, saisie_terminee): (statut, statut_mois)
            (False, False): ("a_faire", None),
            (True, False): ("en_cours", CE_MOIS),
            (False, True): ("termine", CE_MOIS),
            (True, True): ("termine", CE_MOIS),
        }
        lignes = {}
        for i, cases in enumerate(cas):
            client = AncienClient.objects.create(nom=f"C{i}", forme_juridique="SARL")
            lignes[cases] = AncienSuivi.objects.create(
                client_id=client.pk, annee=2026, commentaire=f"note {i}",
                saisie_en_cours=cases[0], saisie_terminee=cases[1],
            ).pk

        migrer(self.APRES)

        for cases, attendu in cas.items():
            with self.subTest(cases=cases):
                ligne = SuiviComptable.objects.get(pk=lignes[cases])
                self.assertEqual((ligne.statut, ligne.statut_mois), attendu)
                # Les anciennes cases et le reste de la ligne ne bougent pas.
                self.assertEqual((ligne.saisie_en_cours, ligne.saisie_terminee), cases)
                self.assertTrue(ligne.commentaire.startswith("note "))


# ----------------------------------------------------
#   RÈGLE MENSUELLE (dossiers/statut_suivi.py)
# ----------------------------------------------------

class RegleMensuelleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alpha = Client.objects.create(nom="Alpha", forme_juridique="SARL")
        cls.beta = Client.objects.create(nom="Beta", forme_juridique="SAS")

    def suivi(self, statut, mois, annee=2026, client=None):
        return SuiviComptable.objects.create(
            client=client or self.alpha, annee=annee, statut=statut, statut_mois=mois)

    def test_pose_ce_mois_ci_conserve(self):
        for statut in ("en_cours", "termine"):
            with self.subTest(statut=statut):
                suivi = self.suivi(statut, CE_MOIS)
                self.assertEqual(regle.statut_affiche(suivi, AUJOURDHUI), statut)
                suivi.delete()

    def test_pose_le_mois_dernier_a_faire(self):
        suivi = self.suivi("termine", MOIS_DERNIER)
        self.assertEqual(regle.statut_affiche(suivi, AUJOURDHUI), "a_faire")
        # Le 1er du mois suivant suffit : pas de tâche programmée.
        suivi.statut_mois = CE_MOIS
        self.assertEqual(regle.statut_affiche(suivi, date(2027, 1, 1)), "a_faire")
        self.assertEqual(regle.statut_affiche(suivi, date(2026, 12, 31)), "termine")

    def test_annee_passee_meme_regle(self):
        # Suivi 2025 continué en décembre 2026 : posé ce mois-ci, il est conservé ;
        # posé un mois précédent, il s'affiche « À faire ».
        suivi = self.suivi("termine", CE_MOIS, annee=2025)
        self.assertEqual(regle.statut_suivi_comptable(self.alpha, 2025, AUJOURDHUI), "termine")
        suivi.statut_mois = MOIS_DERNIER
        suivi.save()
        self.assertEqual(regle.statut_suivi_comptable(self.alpha, 2025, AUJOURDHUI), "a_faire")

    def test_sans_suivi_ou_sans_mois(self):
        self.assertEqual(regle.statut_affiche(None, AUJOURDHUI), "a_faire")
        self.assertEqual(regle.statut_suivi_comptable(self.alpha, 2026, AUJOURDHUI), "a_faire")
        self.assertEqual(regle.statut_affiche(self.suivi("termine", None), AUJOURDHUI), "a_faire")

    def test_date_du_jour_par_defaut(self):
        suivi = self.suivi("en_cours", CE_MOIS)
        with aujourd_hui():
            self.assertEqual(regle.statut_affiche(suivi), "en_cours")
        with aujourd_hui(date(2027, 1, 3)):
            self.assertEqual(regle.statut_affiche(suivi), "a_faire")

    def test_version_groupee_en_une_requete(self):
        self.suivi("termine", CE_MOIS)
        self.suivi("en_cours", MOIS_DERNIER, client=self.beta)
        gamma = Client.objects.create(nom="Gamma", forme_juridique="SCI")
        with CaptureQueriesContext(connection) as requetes:
            statuts = regle.statuts_suivi_comptable(
                [self.alpha, self.beta.pk, gamma], 2026, AUJOURDHUI)
        self.assertEqual(len(requetes), 1)
        self.assertEqual(statuts, {self.alpha.pk: "termine", self.beta.pk: "a_faire",
                                   gamma.pk: "a_faire"})

    def test_compter(self):
        suivis = [self.suivi("termine", CE_MOIS),
                  self.suivi("en_cours", CE_MOIS, client=self.beta),
                  SuiviComptable(statut="termine", statut_mois=MOIS_DERNIER)]
        self.assertEqual(regle.compter_statuts(suivis, AUJOURDHUI),
                         {"a_faire": 1, "en_cours": 1, "termine": 1})

    def test_nouveau_statut(self):
        suivi = self.suivi("en_cours", CE_MOIS)
        # Même statut que celui affiché : rien ne change.
        self.assertFalse(regle.nouveau_statut(suivi, "en_cours", AUJOURDHUI))
        # Valeur inconnue : ignorée.
        self.assertFalse(regle.nouveau_statut(suivi, "fini", AUJOURDHUI))
        self.assertEqual((suivi.statut, suivi.statut_mois), ("en_cours", CE_MOIS))
        # Terminé le mois dernier, reposé ce mois-ci : le mois est mis à jour.
        suivi.statut, suivi.statut_mois = "termine", MOIS_DERNIER
        self.assertTrue(regle.nouveau_statut(suivi, "termine", AUJOURDHUI))
        self.assertEqual((suivi.statut, suivi.statut_mois), ("termine", CE_MOIS))
        # Pas de changement affiché (« À faire » le mois suivant) : rien n'est écrit.
        self.assertFalse(regle.nouveau_statut(suivi, "a_faire", date(2027, 1, 5)))
        self.assertEqual(suivi.statut_mois, CE_MOIS)


# ----------------------------------------------------
#   FICHE, LISTE, PASTILLES, TABLEAU DE BORD
# ----------------------------------------------------

class AffichageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.fiche = Client.objects.create(
            nom="Alpha", forme_juridique="SARL", module_saisie=True, periodicite="MENSUEL")

    def setUp(self):
        self.client.force_login(self.staff)
        patch = aujourd_hui()
        patch.start()
        self.addCleanup(patch.stop)
        self.url = reverse("suivi_comptable", args=[self.fiche.pk, 2026])

    def enregistrer(self, statut):
        donnees = {"annee": "2026"}
        if statut is not None:
            donnees["statut"] = statut
        self.assertEqual(self.client.post(self.url, donnees).status_code, 302)
        return SuiviComptable.objects.get(client=self.fiche, annee=2026)

    def test_fiche_trois_choix_a_la_place_des_cases(self):
        html = self.client.get(self.url).content.decode()
        for valeur, libelle in (("a_faire", "À faire"), ("en_cours", "En cours"),
                                ("termine", "Terminé")):
            self.assertRegex(html, rf'type="radio"[^>]*name="statut"\s+'
                                   rf'id="statut_{valeur}" value="{valeur}"')
            self.assertIn(f'>{libelle}</label>', html)
        self.assertRegex(html, r'value="a_faire" autocomplete="off"\s+checked')
        self.assertNotIn("saisie_en_cours", html)
        self.assertNotIn("saisie_terminee", html)

    def test_fiche_enregistre_statut_et_mois(self):
        suivi = self.enregistrer("en_cours")
        self.assertEqual((suivi.statut, suivi.statut_mois), ("en_cours", CE_MOIS))
        # Anciennes cases : plus écrites.
        self.assertEqual((suivi.saisie_en_cours, suivi.saisie_terminee), (False, False))
        html = self.client.get(self.url).content.decode()
        self.assertRegex(html, r'value="en_cours" autocomplete="off"\s+checked')

    def test_fiche_statut_inchange_ne_touche_pas_au_mois(self):
        SuiviComptable.objects.create(client=self.fiche, annee=2026, statut="termine",
                                      statut_mois=CE_MOIS)
        # Même statut, formulaire sans statut ou valeur inconnue : rien n'est
        # reposé (le détail est vérifié par RegleMensuelleTests.test_nouveau_statut).
        for statut in ("termine", None, "fini"):
            with self.subTest(statut=statut):
                suivi = self.enregistrer(statut)
                self.assertEqual((suivi.statut, suivi.statut_mois), ("termine", CE_MOIS))

    def test_fiche_repose_un_statut_du_mois_dernier(self):
        SuiviComptable.objects.create(client=self.fiche, annee=2026, statut="termine",
                                      statut_mois=MOIS_DERNIER)
        html = self.client.get(self.url).content.decode()
        self.assertRegex(html, r'value="a_faire" autocomplete="off"\s+checked')
        suivi = self.enregistrer("termine")
        self.assertEqual((suivi.statut, suivi.statut_mois), ("termine", CE_MOIS))

    def test_liste_du_suivi_comptable(self):
        suivi = SuiviComptable.objects.create(client=self.fiche, annee=2026, statut="termine",
                                              statut_mois=CE_MOIS)
        html = self.client.get(reverse("liste_suivi_comptable")).content.decode()
        self.assertIn('<td class="statut-saisie d-none">termine</td>', html)
        self.assertIn('<span class="badge bg-success">Terminé</span>', html)
        suivi.statut_mois = MOIS_DERNIER
        suivi.save()
        html = self.client.get(reverse("liste_suivi_comptable")).content.decode()
        self.assertIn('<td class="statut-saisie d-none">a_faire</td>', html)
        self.assertIn('<span class="badge bg-secondary">À faire</span>', html)
        self.assertIn('id="filterAFaire">À faire</button>', html)
        self.assertNotIn("Non commencé", html)

    def test_pastille_des_pages_tva(self):
        for statut, mois, attendu in (
                ("termine", CE_MOIS, "Terminé"), ("en_cours", CE_MOIS, "En cours"),
                ("termine", MOIS_DERNIER, "À faire")):
            with self.subTest(statut=statut, mois=mois):
                suivi = SuiviComptable(statut=statut, statut_mois=mois)
                html = render_to_string("tva/partials/pastille_suivi.html", {"suivi": suivi})
                self.assertIn(f">{attendu}</span>", html)
        html = render_to_string("tva/partials/pastille_suivi.html", {"suivi": None})
        self.assertIn(">À faire</span>", html)

    def test_composant_icone(self):
        for statut, classe, libelle in (("a_faire", "is-todo", "À faire"),
                                        ("en_cours", "is-doing", "En cours"),
                                        ("termine", "is-done", "Terminé")):
            with self.subTest(statut=statut):
                html = render_to_string("composants/statut_suivi.html", {"statut": statut})
                self.assertIn(f'class="status {classe}"', html)
                self.assertIn(f'aria-label="Suivi comptable : {libelle}"', html)
                self.assertIn(f'title="Suivi comptable : {libelle}"', html)

    def test_tableau_de_bord(self):
        beta = Client.objects.create(nom="Beta", forme_juridique="SAS", periodicite="MENSUEL")
        SuiviComptable.objects.create(client=self.fiche, annee=2026, statut="termine",
                                      statut_mois=CE_MOIS)
        SuiviComptable.objects.create(client=beta, annee=2026, statut="en_cours",
                                      statut_mois=MOIS_DERNIER)
        annee = TVAAnnee.objects.create(annee=2026)
        module = TVAModule.objects.create(annee=annee, type="CA3M")
        TVAClientAnnee.objects.create(client=self.fiche, annee=annee, module=module)
        with mock.patch("dossiers.views.tableau_de_bord.date") as faux_date:
            faux_date.today.return_value = AUJOURDHUI
            faux_date.side_effect = date
            contexte = self.client.get(reverse("user_space")).context
        self.assertEqual((contexte["kpi_terminees"], contexte["kpi_en_cours"],
                          contexte["kpi_non_commencees"]), (1, 0, 1))
        self.assertEqual((contexte["ca3m_terminees"], contexte["ca3m_en_cours"]), (1, 0))


class RemiseAZeroSupprimeeTests(TestCase):
    def test_route_disparue(self):
        with self.assertRaises(NoReverseMatch):
            reverse("reset_suivi_comptable", args=[2026])

    def test_ancienne_adresse_sans_effet(self):
        staff = User.objects.create_user("staff", password="x", is_staff=True)
        fiche = Client.objects.create(nom="Alpha", forme_juridique="SARL")
        SuiviComptable.objects.create(client=fiche, annee=2026, statut="termine",
                                      statut_mois=CE_MOIS)
        self.client.force_login(staff)
        self.assertEqual(self.client.post("/dossiers/suivi-comptable/reset/2026/").status_code, 404)
        self.assertEqual(SuiviComptable.objects.get().statut, "termine")

    def test_bouton_absent_des_pages_tva(self):
        staff = User.objects.create_user("staff", password="x", is_staff=True)
        TVAAnnee.objects.create(annee=2026)
        self.client.force_login(staff)
        for nom in ("tva_gestion_ca3m", "tva_gestion_ca3t", "tva_gestion_ca12"):
            with self.subTest(page=nom):
                html = self.client.get(reverse(nom)).content.decode()
                self.assertNotIn("Réinitialiser", html)
                self.assertNotIn("resetSuivi", html)
