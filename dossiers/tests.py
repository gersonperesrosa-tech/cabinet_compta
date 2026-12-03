import re

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from dossiers.models import (
    AnneeFiscale, AuditLog, CFEDeclaration, Client, ClientModuleFiscal, CVAEDeclaration,
    ISDeclaration, ModuleFiscal, SuiviComptable, TVAAnnee, TVAClientAnnee, TVAModule,
)

AVANT = ("dossiers", "0026_tvadeclaration_responsable_declaration")
APRES = ("dossiers", "0027_masquer_mots_de_passe_audit")


def migrer(cible):
    MigrationExecutor(connection).migrate([cible])


def revenir_a_la_derniere():
    executeur = MigrationExecutor(connection)
    executeur.migrate(executeur.loader.graph.leaf_nodes())


def creer_ligne(metadata):
    return AuditLog.objects.create(app="x", action="POST sur login", metadata=metadata)


def lire(ligne):
    """Toutes les colonnes de la ligne."""
    return AuditLog.objects.filter(pk=ligne.pk).values().get()


class MasquageAncienJournalTests(TransactionTestCase):
    def setUp(self):
        migrer(AVANT)
        self.addCleanup(revenir_a_la_derniere)

    def test_mot_de_passe_en_clair_masque(self):
        ligne = creer_ligne({
            "path": "/login/",
            "method": "POST",
            "POST": {
                "username": ["quelquun"],
                "password": ["Secret-1"],
                "new_password1": ["Secret-2"],
                "Mot_De_Passe": ["Secret-3"],
                "csrfmiddlewaretoken": ["Jeton"],
            },
        })
        avant = lire(ligne)

        migrer(APRES)

        apres = lire(ligne)
        self.assertEqual(apres["metadata"], {
            "path": "/login/",
            "method": "POST",
            "POST": {
                "username": ["quelquun"],
                "password": ["***"],
                "new_password1": ["***"],
                "Mot_De_Passe": ["***"],
                "csrfmiddlewaretoken": ["***"],
            },
        })
        # Les autres colonnes (dont la date) ne bougent pas
        del avant["metadata"], apres["metadata"]
        self.assertEqual(apres, avant)

    def test_les_autres_lignes_sont_identiques(self):
        lignes = [
            creer_ligne({"path": "/x/", "method": "POST", "POST": {"nom": ["Alpha", "Beta"]}}),
            creer_ligne({"salarie": 3, "password": "hors du POST"}),
            creer_ligne({"POST": "pas un dictionnaire"}),
            creer_ligne(["une", "liste"]),
            creer_ligne({}),
            creer_ligne(None),
        ]
        avant = [lire(ligne) for ligne in lignes]

        migrer(APRES)

        self.assertEqual([lire(ligne) for ligne in lignes], avant)

    def test_retour_arriere_sans_effet(self):
        ligne = creer_ligne({"POST": {"password": ["Secret-1"]}})
        migrer(APRES)
        migrer(AVANT)
        self.assertEqual(lire(ligne)["metadata"], {"POST": {"password": ["***"]}})


class FicheClientTests(TestCase):
    """La fiche client, la liste et le hub après le retrait des anciens modules."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.fiche = Client.objects.create(nom="Alpha", forme_juridique="SARL")
        cls.annee = TVAAnnee.objects.create(annee=2026)
        module = TVAModule.objects.create(annee=cls.annee, type="CA3T")
        TVAClientAnnee.objects.create(client=cls.fiche, annee=cls.annee, module=module)

    def setUp(self):
        self.client.force_login(self.staff)

    def test_fiche_client(self):
        reponse = self.client.get(reverse("fiche_client", args=[self.fiche.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alpha")
        historique = reverse("tva_historique_client", args=[self.fiche.pk, self.annee.pk])
        self.assertContains(reponse, historique)
        self.assertEqual(self.client.get(historique).status_code, 200)

    def test_lien_vers_la_fiche_depuis_la_liste(self):
        self.assertContains(
            self.client.get(reverse("liste_clients")),
            f'href="{reverse("fiche_client", args=[self.fiche.pk])}"')

    def test_hub_et_recherche(self):
        self.assertEqual(
            self.client.get(reverse("client_hub", args=[self.fiche.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("client_search"), {"q": "Alpha"}, follow=True).status_code, 200)

    def test_anciennes_pages_supprimees(self):
        for chemin in (
            f"/dossiers/client/{self.fiche.pk}/tva/2026/",
            f"/dossiers/client/{self.fiche.pk}/is/2026/",
            f"/dossiers/tva/historique/{self.fiche.pk}/",
            f"/dossiers/tva/ca3t/save/{self.fiche.pk}/{self.annee.pk}/",
            "/dossiers/tva/set-statut/",
            "/dossiers/cloture/",
        ):
            with self.subTest(chemin=chemin):
                self.assertEqual(self.client.get(chemin).status_code, 404)
        # La clôture actuelle n'est pas touchée
        self.assertEqual(reverse("cloture_home"), "/cloture/")


class AffichageSansNoneTests(TestCase):
    """Une valeur jamais renseignée s'affiche vide, jamais « None »."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.fiche = Client.objects.create(nom="Alpha", forme_juridique="SARL", numero=101)

    def setUp(self):
        self.client.force_login(self.staff)

    def test_commentaire_d_un_nouveau_suivi_comptable(self):
        url = reverse("suivi_comptable", args=[self.fiche.pk, 2026])
        page = self.client.get(url).content.decode()
        saisi = re.search(r'<textarea name="commentaire"[^>]*>(.*?)</textarea>', page, re.S).group(1)
        self.assertEqual(saisi, "")
        # Enregistrement du formulaire tel qu'il est affiché
        self.client.post(url, {"annee": "2026", "commentaire": saisi})
        suivi = SuiviComptable.objects.get()
        self.assertIn(suivi.commentaire, ("", None))
        self.assertNotContains(self.client.get(url), ">None</textarea>")

    def test_n_1_dans_les_pages_de_gestion(self):
        annee = AnneeFiscale.objects.create(annee=2026)
        for nom, modele, page in (
            ("IS", ISDeclaration, "is_gestion"),
            ("CFE", CFEDeclaration, "cfe_gestion"),
            ("CVAE", CVAEDeclaration, "cvae_gestion"),
        ):
            with self.subTest(module=nom):
                cm = ClientModuleFiscal.objects.create(
                    client=self.fiche, annee=annee,
                    module=ModuleFiscal.objects.create(nom=nom))
                modele.objects.create(client_module=cm)
                reponse = self.client.get(reverse(page, args=[annee.pk]))
                self.assertContains(reponse, "Alpha")
                self.assertNotRegex(reponse.content.decode(), r">\s*None\s*<|\n\s*None\s*\n")
