"""Tests de la paie."""

from django.urls import reverse

from cabinet_compta.tests import BaseAcces
from paie.models import VariablePaie


class MoisVerrouilleTests(BaseAcces):
    """Saisie des variables d'un mois déjà validé."""

    def setUp(self):
        VariablePaie.objects.create(paie_mois=self.mois_a, salarie=self.salarie_a, primes="100")
        self.mois_a.client_valide = True
        self.mois_a.save()
        self.url = reverse(
            "paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_a.pk])

    def assert_rien_n_a_change(self):
        self.assertEqual(VariablePaie.objects.get().primes, "100")
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.client_valide)

    def test_consultation_client_et_cabinet(self):
        for user in (self.user_a, self.staff, self.superuser):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                reponse = self.client.get(self.url)
                self.assertEqual(reponse.status_code, 200)
                self.assertTemplateUsed(reponse, "paie/client/mois_verrouille.html")
                self.assertContains(reponse, "Ce mois est verrouillé")
                self.assertContains(
                    reponse, reverse("paie:client_mois_detail", args=[self.mois_a.pk]))
                self.assertNotContains(reponse, "pas été enregistrées")
                self.assert_rien_n_a_change()

    def test_envoi_depuis_un_onglet_reste_ouvert(self):
        for user in (self.user_a, self.staff):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                reponse = self.client.post(self.url, {"primes": "999"})
                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, "pas été enregistrées")
                self.assert_rien_n_a_change()

    def test_aucune_ligne_creee(self):
        VariablePaie.objects.all().delete()
        self.client.force_login(self.user_a)
        self.client.get(self.url)
        self.assertFalse(VariablePaie.objects.exists())

    def test_partenaire_et_autre_client_refuses(self):
        self.client.force_login(self.partenaire)
        self.assert_renvoye(self.client.get(self.url), "paie:partenaire_dashboard")
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(self.url).status_code, 404)
