"""Un utilisateur lié à des données ne peut pas être supprimé."""

from django.apps import apps
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from cabinet_compta.suppression_utilisateur import LIENS_TECHNIQUES, donnees_liees, motif_refus
from dossiers.models import (
    AuditLog,
    Client,
    ClientNote,
    ClotureAnnee,
    ClotureClient,
    KanbanCard,
    KanbanColumn,
    KanbanTag,
    NotificationPaie,
    NotificationPaieLu,
    SubTask,
    Todo,
    UserNote,
    UserNoteCategorie,
)
from facturation_sociale.models import PrestataireSocial, PrestationSociale, TypePrestation
from paie.models import PaieMois, Salarie, VariablePaie


# Ces deux journaux se remplissent tout seuls pendant les tests.
JOURNAUX = {"dossiers.AuditLog", "admin.LogEntry", "sessions.Session"}


class BaseSuppression(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser("super", password="x")
        self.client.force_login(self.superuser)
        self.autre_client = Client.objects.create(nom="Autre", forme_juridique="SARL")
        self.autre_mois = PaieMois.objects.create(client=self.autre_client, annee=2026, mois=1)

    # --- une fabrique par lien vers User ---------------------------------

    def fabriques(self):
        return {
            "dossiers.Client.user": self.lier_fiche_client,
            "dossiers.ClientNote.user": lambda u: ClientNote.objects.create(
                user=u, client=self.autre_client, contenu="x"),
            "dossiers.UserNoteCategorie.user": lambda u: UserNoteCategorie.objects.create(user=u, nom="x"),
            "dossiers.UserNote.user": lambda u: UserNote.objects.create(user=u, contenu="x"),
            "dossiers.KanbanColumn.user": lambda u: KanbanColumn.objects.create(user=u, title="x"),
            "dossiers.KanbanTag.user": lambda u: KanbanTag.objects.create(user=u, name="x"),
            "dossiers.KanbanCard.user": lambda u: KanbanCard.objects.create(
                user=u, title="x",
                column=KanbanColumn.objects.create(user=self.superuser, title="x")),
            "dossiers.Todo.user": lambda u: SubTask.objects.create(
                todo=Todo.objects.create(user=u, title="x"), title="x"),
            "dossiers.NotificationPaieLu.user": lambda u: NotificationPaieLu.objects.create(
                user=u,
                notification=NotificationPaie.objects.create(
                    client=self.autre_client, paie_mois=self.autre_mois)),
            "dossiers.AuditLog.user": lambda u: AuditLog.objects.create(user=u, app="x", action="x"),
            "dossiers.ClotureClient.utilisateur_maj": lambda u: ClotureClient.objects.create(
                utilisateur_maj=u, client=self.autre_client,
                annee=ClotureAnnee.objects.create(annee=2000 + u.pk)),
            "admin.LogEntry.user": lambda u: LogEntry.objects.create(
                user=u, content_type=ContentType.objects.get_for_model(User),
                object_id="1", object_repr="x", action_flag=2),
        }

    def lier_fiche_client(self, user):
        fiche = Client.objects.create(nom=f"Fiche {user}", forme_juridique="SARL", user=user)
        salarie = Salarie.objects.create(client=fiche, nom="x", prenom="x")
        mois = PaieMois.objects.create(client=fiche, annee=2026, mois=1)
        VariablePaie.objects.create(salarie=salarie, paie_mois=mois)
        return fiche

    def utilisateur(self, nom="cible"):
        """Un compte sans donnée liée : seulement un groupe et une permission."""
        user = User.objects.create_user(nom)
        user.groups.add(Group.objects.get_or_create(name="Client")[0])
        user.user_permissions.add(Permission.objects.first())
        return user

    def photo(self):
        """Le contenu de toutes les tables, hors journaux."""
        return {
            modele._meta.label: list(modele._base_manager.order_by("pk").values())
            for modele in apps.get_models(include_auto_created=True)
            if modele._meta.label not in JOURNAUX and modele is not User
        } | {"utilisateurs": sorted(User.objects.values_list("pk", flat=True))}

    # --- les trois façons de supprimer depuis l'interface ------------------

    def par_page_utilisateurs(self, *users):
        for user in users:
            reponse = self.client.post(reverse("admin_user_delete", args=[user.pk]), follow=True)
        return reponse

    def par_fiche_admin(self, *users):
        for user in users:
            reponse = self.client.post(
                reverse("admin:auth_user_delete", args=[user.pk]), {"post": "yes"}, follow=True)
        return reponse

    def par_action_admin(self, *users, confirmer=True):
        donnees = {"action": "delete_selected", "_selected_action": [u.pk for u in users]}
        if confirmer:
            donnees["post"] = "yes"
        return self.client.post(reverse("admin:auth_user_changelist"), donnees, follow=True)

    def chemins(self):
        return (self.par_page_utilisateurs, self.par_fiche_admin, self.par_action_admin)


class RefusTests(BaseSuppression):
    def test_tous_les_liens_vers_un_utilisateur_sont_testes(self):
        # Un nouveau champ pointant vers User doit avoir sa fabrique ici.
        liens = {
            f"{lien.related_model._meta.label}.{lien.field.name}"
            for lien in User._meta.get_fields(include_hidden=True)
            if lien.auto_created and not lien.concrete
            and (lien.one_to_one or lien.one_to_many)
            and lien.related_model not in LIENS_TECHNIQUES
        }
        self.assertEqual(liens, set(self.fabriques()))

    def test_chaque_type_de_donnee_bloque_partout(self):
        for i, (lien, fabrique) in enumerate(self.fabriques().items()):
            for j, chemin in enumerate(self.chemins()):
                with self.subTest(lien=lien, chemin=chemin.__name__):
                    user = self.utilisateur(f"cible{i}-{j}")
                    fabrique(user)
                    avant = self.photo()
                    journaux = (AuditLog.objects.filter(user=user).count(),
                                LogEntry.objects.filter(user=user).count())
                    reponse = chemin(user)
                    self.assertEqual(reponse.status_code, 200)
                    self.assertContains(reponse, "Suppression refusée")
                    self.assertContains(reponse, "Désactivez ce compte")
                    self.assertContains(reponse, "Rien n&#x27;a été supprimé")
                    self.assertEqual(self.photo(), avant)
                    self.assertEqual(journaux, (
                        AuditLog.objects.filter(user=user).count(),
                        LogEntry.objects.filter(user=user).count()))

    def test_aucune_fausse_trace_de_suppression_dans_l_historique(self):
        user = self.utilisateur()
        self.lier_fiche_client(user)
        for chemin in (self.par_fiche_admin, self.par_action_admin):
            chemin(user)
        self.assertFalse(LogEntry.objects.filter(action_flag=3).exists())

    def test_action_groupee_un_seul_compte_lie_bloque_toute_la_selection(self):
        libre, lie = self.utilisateur("libre"), self.utilisateur("lie")
        self.lier_fiche_client(lie)
        avant = self.photo()
        reponse = self.par_action_admin(libre, lie)
        self.assertContains(reponse, "« lie »")
        self.assertNotContains(reponse, "« libre »")
        self.assertEqual(self.photo(), avant)

    def test_refus_annonce_des_la_page_de_confirmation_de_l_admin(self):
        user = self.utilisateur()
        self.lier_fiche_client(user)
        for reponse in (
            self.client.get(reverse("admin:auth_user_delete", args=[user.pk])),
            self.par_action_admin(user, confirmer=False),
        ):
            self.assertContains(reponse, "Suppression refusée")
            self.assertNotContains(reponse, 'name="post"')

    def test_client_avec_facturation_sociale_message_et_non_erreur(self):
        user = self.utilisateur()
        fiche = self.lier_fiche_client(user)
        PrestationSociale.objects.create(
            client=fiche, mois=4, annee=2026, quantite=1,
            prestation=TypePrestation.objects.create(nom="Bulletin", tarif_client_standard=50),
            prestataire=PrestataireSocial.objects.create(nom="Prestataire"),
            tarif_client_standard_snapshot=50, tarif_client_applique=50,
            cout_prestataire_standard_snapshot=20, cout_prestataire_unitaire_snapshot=20,
        )
        avant = self.photo()
        for chemin in self.chemins():
            with self.subTest(chemin=chemin.__name__):
                self.assertContains(chemin(user), "Suppression refusée")
                self.assertEqual(self.photo(), avant)

    def test_filet_de_securite_hors_interface(self):
        # Shell, commande, future page : même refus, rien n'est supprimé.
        for i, (lien, fabrique) in enumerate(self.fabriques().items()):
            user = self.utilisateur(f"cible{i}")
            fabrique(user)
            avant = self.photo()
            for supprimer in (user.delete, User.objects.filter(pk=user.pk).delete):
                with self.subTest(lien=lien):
                    with self.assertRaises(ProtectedError), transaction.atomic():
                        supprimer()
                    self.assertEqual(self.photo(), avant)

    def test_message_detaille(self):
        user = self.utilisateur()
        self.lier_fiche_client(user)
        Todo.objects.create(user=user, title="x")
        Todo.objects.create(user=user, title="y")
        self.assertCountEqual(donnees_liees(user), [
            "la fiche client « Fiche cible » et tout son dossier", "2 tâche(s) todo",
        ])

    def test_desactiver_reste_possible(self):
        user = self.utilisateur()
        self.lier_fiche_client(user)
        self.client.post(reverse("admin_user_toggle", args=[user.pk]))
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertTrue(Salarie.objects.filter(client__user=user).exists())


class SuppressionAutoriseeTests(BaseSuppression):
    def test_compte_sans_donnee_supprimable_partout(self):
        for chemin in self.chemins():
            with self.subTest(chemin=chemin.__name__):
                user = self.utilisateur(chemin.__name__)
                self.assertIsNone(motif_refus(user))
                reponse = chemin(user)
                self.assertNotContains(reponse, "Suppression refusée")
                self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertTrue(Group.objects.filter(name="Client").exists())

    def test_action_groupee_sur_plusieurs_comptes_sans_donnee(self):
        users = [self.utilisateur("un"), self.utilisateur("deux")]
        self.par_action_admin(*users)
        self.assertFalse(User.objects.filter(pk__in=[u.pk for u in users]).exists())

    def test_hors_interface(self):
        self.utilisateur().delete()
        self.assertFalse(User.objects.filter(username="cible").exists())

    def test_les_donnees_des_autres_ne_bloquent_pas(self):
        self.lier_fiche_client(self.utilisateur("voisin"))
        self.assertIsNone(motif_refus(self.utilisateur()))

    def test_fiche_utilisateur_admin_toujours_utilisable(self):
        user = self.utilisateur()
        for nom, args in (("changelist", []), ("add", []), ("change", [user.pk])):
            with self.subTest(nom=nom):
                url = reverse(f"admin:auth_user_{nom}", args=args)
                self.assertEqual(self.client.get(url).status_code, 200)
