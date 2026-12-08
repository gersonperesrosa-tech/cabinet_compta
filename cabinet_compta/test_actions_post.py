"""Les actions qui modifient la base n'acceptent que le POST."""

import re

from django.apps import apps
from django.core import mail, serializers
from django.db import connection
from django.test import Client as Navigateur
from django.test.utils import CaptureQueriesContext
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from cabinet_compta.tests import BaseAcces
from cloture.models import ClotureAnnee, ClotureExperimentaleLigne
from dossiers.models import (
    AnneeFiscale,
    AuditLog,
    Client,
    ClientModuleFiscal,
    ClientNote,
    ModuleFiscal,
    NoteCategorie,
    NotificationEmail,
    NotificationPaie,
    NotificationPaieLu,
    SubTask,
    Todo,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
    TVSDeclaration,
    TVSVehicule,
    UserNote,
)
from paie.models import PaieMois, Salarie


def photo_de_la_base():
    """Le contenu de toutes les tables, sessions exceptées."""
    return {
        modele._meta.label: serializers.serialize("json", modele._base_manager.order_by("pk"))
        for modele in apps.get_models()
        if modele._meta.app_label != "sessions"
    }


class BaseActions(BaseAcces):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.archive = Client.objects.create(nom="Gamma", forme_juridique="SARL", archive=True)
        # Un client sans mois de paie, pour le bouton « Créer mois de paie »
        cls.sans_mois = Client.objects.create(nom="Delta", forme_juridique="SARL", module_paie=True)
        cls.user_a.email = "alpha@example.com"
        cls.user_a.save()
        NotificationEmail.objects.create(event="PAIE_VALIDEE", email="cabinet@example.com")

        cls.tva_annee = TVAAnnee.objects.create(annee=2026)
        cls.tva_module = TVAModule.objects.create(annee=cls.tva_annee, type="CA3M")
        cls.tca = TVAClientAnnee.objects.create(
            client=cls.fiche_a, annee=cls.tva_annee, module=cls.tva_module)
        TVADeclaration.objects.create(tva_client_annee=cls.tca, statut_janvier="VERT_CLAIR")

        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.module = ModuleFiscal.objects.create(nom="IS")
        cls.cm = ClientModuleFiscal.objects.create(
            client=cls.fiche_a, module=cls.module, annee=cls.annee)
        # TVS : ajout et suppression d'un véhicule (détail déplié de la page)
        cls.cm_tvs = ClientModuleFiscal.objects.create(
            client=cls.fiche_a, module=ModuleFiscal.objects.create(nom="TVS"), annee=cls.annee)
        cls.vehicule = TVSVehicule.objects.create(
            declaration=TVSDeclaration.objects.create(client_module=cls.cm_tvs), immatriculation="AB-123-CD")
        page_tvs = f'{reverse("tvs_gestion")}?annee={cls.annee.pk}'

        cls.categorie = NoteCategorie.objects.create(client=cls.fiche_a, nom="Cat")
        cls.note = ClientNote.objects.create(user=cls.staff, client=cls.fiche_a, contenu="x")
        cls.note_perso = UserNote.objects.create(user=cls.staff, contenu="x")
        cls.todo = Todo.objects.create(user=cls.staff, title="T")
        cls.sous_tache = SubTask.objects.create(todo=cls.todo, title="S")
        cls.notif = NotificationPaie.objects.create(client=cls.fiche_a, paie_mois=cls.mois_a)

        # Clôture : une année, le client inscrit au Juridique (pas à l'ECF)
        cls.cloture = ClotureAnnee.objects.create(annee=2026)
        cls.cloture.clients.add(cls.fiche_a)
        ClotureExperimentaleLigne.objects.create(
            cloture=cls.cloture, client=cls.fiche_a, tableau=ClotureExperimentaleLigne.TABLEAU_JURIDIQUE)
        page_annee = reverse("cloture_detail", args=[cls.cloture.pk])
        annee_client = [cls.cloture.pk, cls.fiche_a.pk]

        # (qui, action, page qui porte le bouton, confirmation attendue)
        liste_mois = reverse("paie:liste_mois_client", args=[cls.fiche_a.pk])
        cls.boutons = [
            (cls.staff, reverse("restaurer_client", args=[cls.archive.pk]),
             reverse("archives_clients"), True),
            (cls.staff, reverse("tva_clients_module_supprimer", args=[cls.tca.pk]),
             reverse("tva_clients_module", args=[cls.tva_module.pk]), True),
            (cls.staff, reverse("fiscal_supprimer_client_module", args=[cls.cm.pk]),
             reverse("fiscal_clients_module", args=[cls.annee.pk, cls.module.pk]), True),
            (cls.staff, reverse("delete_note", args=[cls.note.pk]),
             reverse("client_notes", args=[cls.fiche_a.pk]), True),
            (cls.staff, reverse("delete_categorie", args=[cls.categorie.pk]),
             reverse("client_notes", args=[cls.fiche_a.pk]), True),
            (cls.staff, reverse("delete_user_note", args=[cls.note_perso.pk]),
             reverse("user_notes"), True),
            (cls.staff, reverse("delete_user_note", args=[cls.note_perso.pk]),
             reverse("edit_user_note", args=[cls.note_perso.pk]), True),
            (cls.staff, reverse("todo_toggle", args=[cls.todo.pk]), reverse("todo_list"), False),
            (cls.staff, reverse("todo_toggle", args=[cls.todo.pk]), reverse("user_space"), False),
            (cls.staff, reverse("todo_delete", args=[cls.todo.pk]), reverse("todo_list"), True),
            (cls.staff, reverse("subtask_toggle", args=[cls.sous_tache.pk]), reverse("todo_list"), False),
            (cls.staff, reverse("paie:cabinet_supprimer_salarie", args=[cls.salarie_a.pk]),
             reverse("paie:cabinet_liste_salaries_client", args=[cls.fiche_a.pk]), True),
            (cls.staff, reverse("paie:cabinet_creer_mois_paie", args=[cls.sans_mois.pk]),
             reverse("paie:cabinet_clients_paie"), False),
            (cls.staff, reverse("paie:cabinet_creer_mois_suivant", args=[cls.fiche_a.pk]),
             liste_mois, False),
            (cls.staff, reverse("paie:forcer_validation_mois", args=[cls.mois_a.pk]), liste_mois, True),
            (cls.staff, reverse("paie:valider_pour_client", args=[cls.mois_a.pk]), liste_mois, True),
            (cls.staff, reverse("paie:relancer_mois_client", args=[cls.mois_a.pk]), liste_mois, True),
            (cls.user_a, reverse("paie:client_valider_mois", args=[cls.mois_a.pk]),
             reverse("paie:client_mois_detail", args=[cls.mois_a.pk]), True),
            (cls.user_a, reverse("paie:client_creer_mois_suivant"),
             reverse("paie:client_liste_mois"), False),
            (cls.partenaire, reverse("paie:partenaire_bs_a_verifier", args=[cls.mois_a.pk]),
             reverse("paie:partenaire_variables_mois", args=[cls.mois_a.pk]), False),
            (cls.partenaire, reverse("paie:notification_lue", args=[cls.notif.pk]),
             reverse("paie:partenaire_dashboard"), False),
            (cls.staff, reverse("tvs_vehicule_ajouter", args=[cls.cm_tvs.pk]), page_tvs, False),
            (cls.staff, reverse("tvs_vehicule_supprimer", args=[cls.vehicule.pk]), page_tvs, True),
            (cls.staff, reverse("cloture_remove_client", args=annee_client), page_annee, True),
            (cls.staff, reverse("cloture_remove_juridique", args=annee_client), page_annee, True),
            (cls.staff, reverse("cloture_add_ecf", args=annee_client), page_annee, False),
        ]
        for regime in ("ca3m", "ca3t", "ca12"):
            TVAModule.objects.get_or_create(annee=cls.tva_annee, type=regime.upper())
            cls.boutons.append((
                cls.staff, reverse(f"tva_valider_{regime}", args=[cls.tva_annee.pk]),
                reverse(f"tva_gestion_{regime}"), False,
            ))
        # Ces boutons n'apparaissent pas dans l'état de départ, ou passent par du JS
        cls.autres = [
            (cls.staff, reverse("paie:devalider_mois", args=[cls.mois_a.pk])),
            (cls.staff, reverse("paie:cabinet_bs_verifie", args=[cls.mois_a.pk])),
            (cls.staff, reverse("notification_paie_lu", args=[cls.notif.pk])),
            # Cellule modifiable (JSON envoyé par static/js/cellule.js)
            (cls.staff, reverse("tva_cellule")),
            (cls.staff, reverse("fiscal_cellule")),
            (cls.staff, reverse("suivi_cellule")),
            # Clôture : boutons absents dans l'état de départ, et cellule (Tabulator)
            (cls.staff, reverse("cloture_add_juridique", args=annee_client)),
            (cls.staff, reverse("cloture_remove_ecf", args=annee_client)),
            (cls.staff, reverse("sauvegarder_cellule_experimentale")),
        ]
        cls.actions = {(u, a) for u, a, _, _ in cls.boutons} | set(cls.autres)


class ActionsEnPostTests(BaseActions):
    def test_un_get_ne_change_rien(self):
        for user, action in self.actions:
            with self.subTest(action=action):
                self.client.force_login(user)
                avant = photo_de_la_base()
                self.assertEqual(self.client.get(action).status_code, 405)
                self.assertEqual(photo_de_la_base(), avant)
        self.assertEqual(mail.outbox, [])

    def test_un_post_sans_csrf_est_refuse(self):
        for user, action in self.actions:
            with self.subTest(action=action):
                navigateur = Navigateur(enforce_csrf_checks=True)
                navigateur.force_login(user)
                avant = photo_de_la_base()
                self.assertEqual(navigateur.post(action).status_code, 403)
                self.assertEqual(photo_de_la_base(), avant)

    def assert_bouton(self, contenu, action, confirmation):
        self.assertNotIn(f'href="{action}"', contenu)
        formulaire = re.search(
            rf'<form method="post"\s+action="{action}".*?</form>', contenu, re.S | re.I)
        self.assertIsNotNone(formulaire, action)
        self.assertIn("csrfmiddlewaretoken", formulaire.group())
        if confirmation:
            # Ancien thème : onsubmit="return confirm(…)" ; nouveau thème :
            # data-confirmer (filtres.js, docs/theme.md § 5).
            self.assertRegex(formulaire.group(), r"return confirm\(|data-confirmer=")

    def test_les_pages_ont_un_formulaire(self):
        for user, action, page, confirmation in self.boutons:
            with self.subTest(action=action, page=page):
                self.client.force_login(user)
                reponse = self.client.get(page)
                self.assertEqual(reponse.status_code, 200)
                self.assert_bouton(reponse.content.decode(), action, confirmation)

    def test_boutons_d_un_mois_avance(self):
        PaieMois.objects.filter(pk=self.mois_a.pk).update(bs_a_verifier=True, bs_fait=True)
        self.client.force_login(self.staff)
        contenu = self.client.get(
            reverse("paie:liste_mois_client", args=[self.fiche_a.pk])).content.decode()
        self.assert_bouton(contenu, reverse("paie:devalider_mois", args=[self.mois_a.pk]), True)
        self.assert_bouton(contenu, reverse("paie:cabinet_bs_verifie", args=[self.mois_a.pk]), False)

    def test_adresses_supprimees(self):
        for nom in ("supprimer_client", "archiver_client", "delete_tag", "subtask_delete",
                    "suivi_comptable_formulaire", "suivi_comptable_save", "test_email"):
            with self.subTest(nom=nom), self.assertRaises(NoReverseMatch):
                reverse(nom, args=[1])
        self.client.force_login(self.superuser)
        for chemin in (
            f"/dossiers/clients/{self.fiche_a.pk}/supprimer/",
            f"/dossiers/clients/{self.fiche_a.pk}/archiver/",
            "/dossiers/test-email/",
        ):
            for methode in (self.client.get, self.client.post):
                with self.subTest(chemin=chemin, methode=methode.__name__):
                    self.assertEqual(methode(chemin).status_code, 404)
        self.fiche_a.refresh_from_db()
        self.assertFalse(self.fiche_a.archive)


class ActionsQuiFonctionnentTests(BaseActions):
    """Chaque action, en POST, fait toujours son travail."""

    def poster(self, user, nom, *args):
        self.client.force_login(user)
        reponse = self.client.post(reverse(nom, args=args))
        self.assertIn(reponse.status_code, (200, 302))
        return reponse

    def test_suppressions(self):
        for nom, objet in (
            ("tva_clients_module_supprimer", self.tca),
            ("fiscal_supprimer_client_module", self.cm),
            ("delete_note", self.note),
            ("delete_categorie", self.categorie),
            ("delete_user_note", self.note_perso),
            ("todo_delete", self.todo),
            ("paie:cabinet_supprimer_salarie", self.salarie_a),
        ):
            with self.subTest(nom=nom):
                self.poster(self.staff, nom, objet.pk)
                self.assertFalse(type(objet).objects.filter(pk=objet.pk).exists())
        # Rien d'autre n'est parti
        self.assertTrue(Client.objects.filter(pk=self.fiche_a.pk).exists())
        self.assertTrue(Salarie.objects.filter(pk=self.salarie_b.pk).exists())

    def test_taches(self):
        self.poster(self.staff, "subtask_toggle", self.sous_tache.pk)
        self.sous_tache.refresh_from_db()
        self.assertTrue(self.sous_tache.done)
        self.poster(self.staff, "todo_toggle", self.todo.pk)
        self.todo.refresh_from_db()
        self.assertTrue(self.todo.done)

    def test_mois_de_paie_cabinet(self):
        self.poster(self.staff, "paie:cabinet_creer_mois_paie", self.sans_mois.pk)
        aujourd_hui = timezone.now()
        self.assertTrue(PaieMois.objects.filter(
            client=self.sans_mois, annee=aujourd_hui.year, mois=aujourd_hui.month).exists())

        self.poster(self.staff, "paie:cabinet_creer_mois_suivant", self.fiche_a.pk)
        self.assertTrue(PaieMois.objects.filter(client=self.fiche_a, annee=2026, mois=11).exists())

        self.poster(self.staff, "paie:relancer_mois_client", self.mois_a.pk)
        self.assertEqual([m.to for m in mail.outbox], [["alpha@example.com"]])

        self.poster(self.staff, "paie:valider_pour_client", self.mois_a.pk)
        self.poster(self.staff, "paie:forcer_validation_mois", self.mois_a.pk)
        self.poster(self.staff, "paie:cabinet_bs_verifie", self.mois_a.pk)
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.client_valide and self.mois_a.bs_fait and self.mois_a.dsn_faite)
        self.assertTrue(self.mois_a.bs_verifie_par_cabinet)

        self.poster(self.staff, "paie:devalider_mois", self.mois_a.pk)
        self.mois_a.refresh_from_db()
        self.assertFalse(self.mois_a.client_valide or self.mois_a.bs_fait or self.mois_a.dsn_faite)

    def test_valider_les_teletransmissions(self):
        self.poster(self.staff, "tva_valider_ca3m", self.tva_annee.pk)
        self.assertEqual(TVADeclaration.objects.get().statut_janvier, "VERT_FONCE")

    def test_notifications(self):
        self.assertEqual(
            self.poster(self.staff, "notification_paie_lu", self.notif.pk).json(), {"status": "ok"})
        self.assertTrue(NotificationPaieLu.objects.filter(
            notification=self.notif, user=self.staff).exists())
        self.poster(self.partenaire, "paie:notification_lue", self.notif.pk)
        self.notif.refresh_from_db()
        self.assertTrue(self.notif.lu_partenaire)


class ValidationEnDoubleTests(BaseActions):
    """Valider un mois déjà validé ne fait rien."""

    def setUp(self):
        self.url = reverse("paie:client_valider_mois", args=[self.mois_a.pk])
        NotificationPaie.objects.all().delete()

    def test_client(self):
        self.client.force_login(self.user_a)
        self.client.post(self.url)
        self.mois_a.refresh_from_db()
        date = self.mois_a.date_validation_client
        self.assertTrue(self.mois_a.client_valide)
        self.assertIsNotNone(date)
        self.assertEqual(NotificationPaie.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

        reponse = self.client.post(self.url)
        self.assertEqual(reponse.url, reverse("paie:client_mois_detail", args=[self.mois_a.pk]))
        self.mois_a.refresh_from_db()
        self.assertEqual(self.mois_a.date_validation_client, date)
        self.assertEqual(NotificationPaie.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(AuditLog.objects.filter(action__startswith="Validation du mois").count(), 1)

    def test_cabinet(self):
        self.client.force_login(self.staff)
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(NotificationPaie.objects.count(), 1)

    def test_un_mois_devalide_se_revalide(self):
        self.client.force_login(self.user_a)
        self.client.post(self.url)
        PaieMois.objects.filter(pk=self.mois_a.pk).update(client_valide=False)
        self.client.post(self.url)
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.client_valide)
        self.assertEqual(NotificationPaie.objects.count(), 2)


class ClientArchiveTests(BaseActions):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_restaurer_un_client_archive(self):
        self.client.post(reverse("restaurer_client", args=[self.archive.pk]))
        self.archive.refresh_from_db()
        self.assertFalse(self.archive.archive)

    def test_les_autres_post_restent_bloques(self):
        for nom in ("fiche_client", "dp_saisie", "paie:cabinet_creer_mois_paie"):
            with self.subTest(nom=nom):
                reponse = self.client.post(reverse(nom, args=[self.archive.pk]), {"nom": "Autre"})
                self.assert_renvoye(reponse, "client_archive_interdit")
        self.archive.refresh_from_db()
        self.assertEqual((self.archive.nom, self.archive.archive), ("Gamma", True))
        self.assertFalse(PaieMois.objects.filter(client=self.archive).exists())

    def test_seul_un_module_paie_a_true_est_ecrit(self):
        url = reverse("client_hub", args=[self.archive.pk])
        with CaptureQueriesContext(connection) as requetes:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertFalse([r for r in requetes if r["sql"].startswith("UPDATE")])

        Client.objects.filter(pk=self.archive.pk).update(module_paie=True)
        self.client.get(url)
        self.archive.refresh_from_db()
        self.assertFalse(self.archive.module_paie)


class BugsTests(BaseActions):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_recherche_sans_texte(self):
        for donnees in ({}, {"q": ""}, {"q": "   "}):
            with self.subTest(donnees=donnees):
                reponse = self.client.get(reverse("client_search"), donnees)
                self.assertContains(reponse, "Saisissez un nom de client")
                self.assertNotContains(reponse, "Aucun client trouvé")
        self.assertContains(self.client.get(reverse("client_search"), {"q": "zzz"}), "Aucun client trouvé")

    def test_tableau_de_bord_appelle_une_adresse_qui_existe(self):
        contenu = self.client.get(reverse("user_space")).content.decode()
        self.assertEqual(contenu.count("function marquerNotificationLu"), 1)
        self.assertNotIn("notification-paie-lu", contenu)
        url = reverse("notification_paie_lu", args=[self.notif.pk])
        self.assertIn(f"marquerNotificationLu({self.notif.pk}, '{url}')", contenu)

        # Comme le fait le script : POST avec le jeton de la page
        navigateur = Navigateur(enforce_csrf_checks=True)
        navigateur.force_login(self.staff)
        page = navigateur.get(reverse("user_space")).content.decode()
        jeton = re.search(r'"X-CSRFToken": "([^"]+)"', page).group(1)
        reponse = navigateur.post(url, headers={"X-CSRFToken": jeton})
        self.assertEqual(reponse.json(), {"status": "ok"})

    def test_historique_tva_sans_module_cette_annee(self):
        reponse = self.client.get(
            reverse("tva_historique_client", args=[self.fiche_b.pk, self.tva_annee.pk]))
        self.assertRedirects(reponse, reverse("fiche_client", args=[self.fiche_b.pk]))
