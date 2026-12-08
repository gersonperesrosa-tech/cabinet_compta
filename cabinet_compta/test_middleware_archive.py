"""ClientArchiveMiddleware ne déduit le client que de paramètres sans ambiguïté."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import URLResolver, get_resolver, reverse

from dossiers.middleware import CLIENT_PAR_PARAMETRE
from dossiers.models import (
    AnneeFiscale, Client, ClientModuleFiscal, ModuleFiscal, TVAAnnee, TVAClientAnnee, TVAModule,
)


def routes(patterns=None, prefixe=""):
    for motif in get_resolver().url_patterns if patterns is None else patterns:
        if isinstance(motif, URLResolver):
            yield from routes(motif.url_patterns, prefixe + str(motif.pattern))
        else:
            yield prefixe + str(motif.pattern), motif.name


class BugTVSTests(TestCase):
    """Bug signalé le 03/12/2026 : impossible d'ajouter un client au module
    TVS, « client archivé » alors qu'il ne l'est pas. Le module_id de
    l'adresse (un module fiscal) était pris pour l'id d'une fiche Révision
    de clôture, dont le client était archivé.

    Les fiches Révision n'existent plus (cloture/0015) : le test garde le même
    piège avec ce qui existe encore. Un client, une inscription fiscale et une
    inscription TVA archivés portent le même numéro que le module ; aucun ne
    doit être pris pour le client de la page."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", is_staff=True)
        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.tvs = ModuleFiscal.objects.create(nom="TVS")
        cls.tva = TVAModule.objects.create(annee=TVAAnnee.objects.create(annee=2026), type="CA3M")
        numeros = {cls.tvs.pk, cls.tva.pk}
        for numero in numeros:
            archive = Client.objects.create(
                pk=numero, nom=f"Archivé {numero}", forme_juridique="SARL",
                archive=True, module_paie=True)
            ClientModuleFiscal.objects.create(
                pk=numero, client=archive, module=ModuleFiscal.objects.create(nom=f"Autre {numero}"),
                annee=cls.annee)
            TVAClientAnnee.objects.create(
                pk=numero, client=archive, annee=cls.tva.annee,
                module=TVAModule.objects.create(annee=cls.tva.annee, type="CA3T"))
        cls.archive = Client.objects.get(pk=cls.tvs.pk)
        cls.actif = Client.objects.create(pk=max(numeros) + 100, nom="Actif", forme_juridique="SARL")

    def setUp(self):
        self.client.force_login(self.staff)

    def test_ajout_d_un_client_au_module_tvs(self):
        url = reverse("fiscal_clients_module", args=[self.annee.pk, self.tvs.pk])
        reponse = self.client.post(url, {"clients": [self.actif.pk]})
        self.assertNotEqual(reponse.get("Location"), reverse("client_archive_interdit"))
        self.assertTrue(ClientModuleFiscal.objects.filter(client=self.actif, module=self.tvs).exists())

    def test_ajout_d_un_client_au_module_tva(self):
        url = reverse("tva_clients_module_ajouter", args=[self.tva.pk])
        reponse = self.client.post(url, {"clients": [self.actif.pk]})
        self.assertRedirects(reponse, reverse("tva_clients_module", args=[self.tva.pk]))
        self.assertTrue(TVAClientAnnee.objects.filter(client=self.actif, module=self.tva).exists())

    def test_ouvrir_la_page_ne_touche_pas_un_autre_client(self):
        self.client.get(reverse("fiscal_clients_module", args=[self.annee.pk, self.tvs.pk]))
        self.archive.refresh_from_db()
        self.assertTrue(self.archive.module_paie)


class ParametresLusParLeMiddlewareTests(TestCase):
    """Toutes les routes concernées, figées : une nouvelle route avec l'un de
    ces paramètres doit être vérifiée (le paramètre désigne-t-il bien le
    modèle attendu ?) puis ajoutée ici."""

    ROUTES = {
        "client_id": {
            "client_notes", "add_tag", "add_categorie", "restaurer_client", "fiche_client",
            "suivi_comptable", "tva_historique_client", "dp_saisie", "client_hub",
            "partenaire_mois_client", "cabinet_liste_salaries_client", "cabinet_creer_salarie",
            "cabinet_creer_mois_paie", "liste_mois_client", "cabinet_creer_mois_suivant",
            "cloture_remove_client", "cloture_add_juridique", "cloture_remove_juridique",
            "cloture_add_ecf", "cloture_remove_ecf",
        },
        # Plus aucune route depuis la 4.2b (pages de détail CA3T et CA12
        # supprimées) ; le middleware reconnaît toujours ce paramètre.
        "tva_client_annee_id": set(),
        # Plus aucune route depuis la 4.3c (pages de saisie TVS, DES/DEB,
        # Dividendes supprimées, anciennes adresses en cm_id comme l'IS) ; le
        # middleware reconnaît toujours ce paramètre. La saisie (fiscal_cellule)
        # et les véhicules de la TVS font leur propre vérification :
        # dossiers/test_tvs_desdeb_dividendes.py.
        "client_module_id": set(),
    }

    def test_parametres_lus(self):
        self.assertEqual(
            {parametre: modele.__name__ for parametre, modele in CLIENT_PAR_PARAMETRE.items()},
            {"client_id": "Client", "tva_client_annee_id": "TVAClientAnnee",
             "client_module_id": "ClientModuleFiscal"},
        )

    def test_routes_concernees(self):
        trouvees = {parametre: set() for parametre in CLIENT_PAR_PARAMETRE}
        for chemin, nom in routes():
            for parametre in CLIENT_PAR_PARAMETRE:
                if f":{parametre}>" in chemin:
                    trouvees[parametre].add(nom)
        self.assertEqual(trouvees, self.ROUTES)

    def test_client_archive_toujours_bloque(self):
        self.client.force_login(User.objects.create_user("staff", is_staff=True))
        archive = Client.objects.create(nom="Archivé", forme_juridique="SARL", archive=True)
        # TVA : depuis la 4.2b, plus aucune route ne porte tva_client_annee_id.
        # Reste la seule page TVA attachée à un client, l'historique (client_id).
        # La saisie dans les tableaux (tva_cellule, JSON) fait sa propre
        # vérification : dossiers/test_tva_ca3m.py, dossiers/test_tva_ca3t_ca12.py.
        # Même chose pour la fiscalité (fiscal_cellule) : dossiers/test_urssaf.py.
        tva_annee = TVAAnnee.objects.create(annee=2026)
        TVAClientAnnee.objects.create(
            client=archive, annee=tva_annee,
            module=TVAModule.objects.create(annee=tva_annee, type="CA3T"))
        for url in (
            reverse("fiche_client", args=[archive.pk]),
            reverse("tva_historique_client", args=[archive.pk, tva_annee.pk]),
        ):
            with self.subTest(url=url):
                self.assertRedirects(self.client.post(url, {}), reverse("client_archive_interdit"),
                                     fetch_redirect_response=False)
