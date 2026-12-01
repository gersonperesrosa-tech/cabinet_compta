"""Tests de la page « État des données » et de l'export de sauvegarde."""

import gzip
import json
import os
import tempfile
from datetime import date, time
from decimal import Decimal

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import models
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from administration.etat_donnees import modeles_suivis
from dossiers.models import AuditLog, Client

SECRET = "MotDePasseEnClair!42"


def ligne_ancienne(user=None, champ="password"):
    """Une ligne d'audit comme avant le masquage."""
    return AuditLog.objects.create(
        user=user, app="x", action="POST sur login",
        metadata={"POST": {champ: [SECRET], "username": ["quelquun"]}},
    )


def permission_orpheline():
    """Une permission sur un modèle qui n'existe plus."""
    type_ = ContentType.objects.create(app_label="dossiers", model="modelesupprime")
    return Permission.objects.create(
        content_type=type_, codename="view_modelesupprime", name="x")


def lire_export(reponse):
    return json.loads(gzip.decompress(reponse.content))


class RefusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.client_ = User.objects.create_user("unclient", password="x")
        cls.client_.groups.add(Group.objects.create(name="Client"))
        Client.objects.create(nom="Alpha", forme_juridique="SARL", user=cls.client_)
        cls.partenaire = User.objects.create_user("partenaire", password="x")
        cls.partenaire.groups.add(Group.objects.create(name="Partenaire"))

    def appels(self):
        for nom in ("etat_donnees", "etat_donnees_export"):
            for methode in (self.client.get, self.client.post):
                with self.subTest(url=nom, methode=methode.__name__):
                    yield methode(reverse(nom))

    def assert_aucun_export(self):
        self.assertFalse(AuditLog.objects.filter(app="administration").exists())

    def test_non_connecte(self):
        for reponse in self.appels():
            self.assertEqual(reponse.status_code, 302)
            self.assertTrue(reponse.url.startswith("/login/?next="), reponse.url)
        self.assert_aucun_export()

    def test_personnel_non_superutilisateur(self):
        self.client.force_login(self.staff)
        for reponse in self.appels():
            self.assertEqual(reponse.status_code, 403)
        self.assert_aucun_export()

    def test_client_et_partenaire(self):
        for user, accueil in ((self.client_, "paie:paie_client_dashboard"),
                              (self.partenaire, "paie:partenaire_dashboard")):
            self.client.force_login(user)
            for reponse in self.appels():
                self.assertRedirects(reponse, reverse(accueil), fetch_redirect_response=False)
        self.assert_aucun_export()

    def test_lien_dans_le_tableau_de_bord_seulement(self):
        lien = f'href="{reverse("etat_donnees")}"'
        tableau = reverse("admin_dashboard")

        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(reverse("mon_profil")), lien)
        reponse = self.client.get(tableau)
        self.assertEqual(reponse.status_code, 302)

        self.client.force_login(User.objects.create_superuser("super", password="x"))
        self.assertContains(self.client.get(tableau), lien)
        # Le menu latéral ne contient plus le lien
        self.assertNotContains(self.client.get(reverse("mon_profil")), lien)


class PageEtExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser("super", password="x")
        cls.autre = User.objects.create_user("compte_concerne", password="x")
        for nom in ("Alpha", "Beta", "Gamma"):
            Client.objects.create(nom=nom, forme_juridique="SARL")

    def setUp(self):
        self.client.force_login(self.superuser)

    def ligne(self, reponse, app, modele):
        return next(m for m in reponse.context["modeles"]
                    if (m["app"], m["modele"]) == (app, modele))

    def test_comptes_exacts(self):
        journal = ligne_ancienne()
        reponse = self.client.get(reverse("etat_donnees"))
        self.assertEqual(reponse.status_code, 200)
        for modele in modeles_suivis():
            with self.subTest(modele=modele._meta.label):
                ligne = self.ligne(reponse, modele._meta.app_label, modele.__name__)
                self.assertEqual(ligne["nombre"], modele.objects.count())
                self.assertEqual(ligne["table"], modele._meta.db_table)
        self.assertEqual(self.ligne(reponse, "dossiers", "Client")["nombre"], 3)
        self.assertEqual(self.ligne(reponse, "auth", "User")["nombre"], 2)
        self.assertEqual(self.ligne(reponse, "dossiers", "AuditLog")["derniere"],
                         journal.created_at)
        self.assertIsNone(self.ligne(reponse, "dossiers", "Client")["derniere"])

    def test_la_consultation_n_ecrit_rien(self):
        self.client.get(reverse("etat_donnees"))
        self.assertEqual(AuditLog.objects.count(), 0)

    def test_bilan_des_mots_de_passe(self):
        ligne_ancienne(self.autre, "password")
        ligne_ancienne(self.autre, "new_password1")
        ligne_ancienne(self.superuser, "old_password")
        ligne_ancienne(None)  # connexion : pas d'utilisateur sur la ligne
        # Ne comptent pas : déjà masqué, vide, jeton CSRF, sans mot de passe.
        for post in ({"password": ["***"]}, {"password": [""]},
                     {"csrfmiddlewaretoken": ["abc"]}, {"nom": ["x"]}):
            AuditLog.objects.create(user=self.autre, app="x", action="x",
                                    metadata={"POST": post})
        AuditLog.objects.create(app="x", action="x", metadata=None)

        reponse = self.client.get(reverse("etat_donnees"))
        self.assertEqual(reponse.context["mots_de_passe"],
                         {"lignes": 4, "utilisateurs": 2})
        self.assertNotContains(reponse, SECRET)
        self.assertNotContains(reponse, "compte_concerne")

    def test_permissions_orphelines(self):
        self.assertEqual(
            self.client.get(reverse("etat_donnees")).context["permissions_orphelines"], 0)

        valide, orpheline = Permission.objects.get(codename="view_client"), permission_orpheline()
        groupe = Group.objects.create(name="Groupe")
        groupe.permissions.add(valide, orpheline)
        self.autre.user_permissions.add(valide, orpheline)

        reponse = self.client.get(reverse("etat_donnees"))
        self.assertEqual(reponse.context["permissions_orphelines"], 2)
        self.assertContains(reponse, "<strong>2</strong>")

        objets = lire_export(self.client.post(reverse("etat_donnees_export")))
        exportees = {o["model"]: o["fields"] for o in objets
                     if o["model"] == "auth.group"
                     or (o["model"] == "auth.user" and o["fields"]["username"] == "compte_concerne")}
        attendu = [["view_client", "dossiers", "client"]]
        self.assertEqual(exportees["auth.group"]["permissions"], attendu)
        self.assertEqual(exportees["auth.user"]["user_permissions"], attendu)

        # La base n'est pas modifiée.
        self.assertIn(orpheline, groupe.permissions.all())
        self.assertIn(orpheline, self.autre.user_permissions.all())

    def test_export(self):
        ancienne = ligne_ancienne(self.autre)
        reponse = self.client.post(reverse("etat_donnees_export"))

        self.assertEqual(reponse.status_code, 200)
        self.assertRegex(
            reponse["Content-Disposition"],
            r'^attachment; filename="expertea-sauvegarde-\d{4}-\d\d-\d\d-\d{4}\.json\.gz"$',
        )
        self.assertIn("no-store", reponse["Cache-Control"])

        modeles = {objet["model"] for objet in lire_export(reponse)}
        self.assertLessEqual({"auth.user", "dossiers.client", "dossiers.auditlog"}, modeles)
        self.assertFalse(modeles & {"contenttypes.contenttype", "auth.permission",
                                    "sessions.session", "admin.logentry"})

        # Masqué dans le fichier, intact dans la base.
        self.assertNotIn(SECRET.encode(), gzip.decompress(reponse.content))
        ancienne.refresh_from_db()
        self.assertEqual(ancienne.metadata["POST"]["password"], [SECRET])

        trace = AuditLog.objects.get(app="administration")
        self.assertEqual(trace.user, self.superuser)
        self.assertEqual(trace.action, "Export de la sauvegarde des données")
        self.assertIsNotNone(trace.created_at)


# ----------------------------------------------------
#   ALLER-RETOUR : export puis loaddata dans une base vide
# ----------------------------------------------------

def valeur_factice(champ, rang):
    if champ.choices:
        return champ.flatchoices[0][0]
    for type_champ, valeur in (
        (models.EmailField, f"a{rang}@exemple.test"),
        (models.CharField, str(rang)[: champ.max_length or 10]),
        (models.TextField, "texte"),
        (models.BooleanField, True),
        (models.DecimalField, Decimal("1.00")),
        (models.IntegerField, 1),
        (models.FloatField, 1.0),
        (models.DateTimeField, timezone.now()),
        (models.DateField, date(2026, 1, 15)),
        (models.TimeField, time(9, 0)),
        (models.JSONField, {"a": 1}),
    ):
        if isinstance(champ, type_champ):
            return valeur
    raise AssertionError(f"Type de champ non géré par le test : {champ}")


def une_ligne(modele, crees):
    """Crée (une seule fois) une ligne de `modele` et des modèles qu'il exige."""
    if modele in crees:
        return crees[modele]
    if modele is User:
        crees[modele] = User.objects.create_user("lie", password="x")
        return crees[modele]
    valeurs = {}
    for champ in modele._meta.concrete_fields:
        if champ.primary_key and not champ.is_relation:
            continue
        if champ.is_relation:
            if champ.related_model is not modele:
                valeurs[champ.name] = une_ligne(champ.related_model, crees)
        elif not champ.has_default() and not champ.null:
            valeurs[champ.name] = valeur_factice(champ, len(crees) + 1)
    objet = modele.objects.create(**valeurs)
    for relation in modele._meta.many_to_many:
        getattr(objet, relation.name).add(une_ligne(relation.related_model, crees))
    crees[modele] = objet
    return objet


def comptes():
    """Nombre de lignes de chaque table exportée, tables de liaison comprises."""
    tous = []
    for modele in modeles_suivis() + [Group]:
        tous.append(modele)
        tous += [r.remote_field.through for r in modele._meta.many_to_many]
    return {m._meta.label: m._default_manager.count() for m in tous}


def recharger(reponse):
    """loaddata du fichier renvoyé par la page d'export."""
    with tempfile.TemporaryDirectory() as dossier:
        chemin = os.path.join(dossier, "sauvegarde.json.gz")
        with open(chemin, "wb") as fichier:
            fichier.write(reponse.content)
        call_command("loaddata", chemin, verbosity=0)


class AllerRetourTests(TransactionTestCase):
    def test_loaddata_dans_une_base_vide(self):
        superuser = User.objects.create_superuser("super", password="secret-super")
        permission = Permission.objects.get(codename="view_client")
        groupe = Group.objects.create(name="Client")
        groupe.permissions.add(permission)
        superuser.groups.add(groupe)
        superuser.user_permissions.add(permission)

        # Une ligne au moins dans chaque modèle du projet.
        crees = {}
        for modele in modeles_suivis():
            une_ligne(modele, crees)
        Client.objects.create(nom="Alpha", forme_juridique="SARL", user=superuser)
        ancienne = ligne_ancienne(superuser)

        self.client.force_login(superuser)
        reponse = self.client.post(reverse("etat_donnees_export"))
        self.assertEqual(reponse.status_code, 200)

        # La ligne « Export » est écrite après la production du fichier ; celle
        # du middleware d'audit, avant : seule la première manque au fichier.
        attendus = comptes()
        attendus["dossiers.AuditLog"] -= 1
        self.assertEqual([m for m, n in attendus.items() if n == 0], [])

        call_command("flush", interactive=False, verbosity=0)
        self.assertEqual(set(comptes().values()), {0})

        recharger(reponse)

        self.assertEqual(comptes(), attendus)

        # Les liens et les empreintes sont conservés.
        relu = User.objects.get(username="super")
        self.assertTrue(relu.check_password("secret-super"))
        self.assertEqual(relu.client.nom, "Alpha")
        self.assertEqual(list(relu.groups.values_list("name", flat=True)), ["Client"])
        self.assertEqual(
            list(relu.user_permissions.values_list("codename", flat=True)), ["view_client"])
        journal = AuditLog.objects.get(pk=ancienne.pk)
        self.assertEqual(journal.user, relu)
        self.assertEqual(journal.created_at.replace(microsecond=0),
                         ancienne.created_at.replace(microsecond=0))
        self.assertEqual(journal.metadata["POST"]["password"], ["***"])

    def test_une_permission_orpheline_n_empeche_pas_le_rechargement(self):
        superuser = User.objects.create_superuser("super", password="x")
        valide, orpheline = Permission.objects.get(codename="view_client"), permission_orpheline()
        groupe = Group.objects.create(name="Groupe")
        for permissions in (groupe.permissions, superuser.user_permissions):
            permissions.add(valide, orpheline)

        self.client.force_login(superuser)
        reponse = self.client.post(reverse("etat_donnees_export"))
        self.assertEqual(reponse.status_code, 200)

        # Comme dans une base neuve : plus aucun type de contenu orphelin.
        call_command("flush", interactive=False, verbosity=0)
        ContentType.objects.filter(model="modelesupprime").delete()
        ContentType.objects.clear_cache()
        self.assertFalse(Permission.objects.filter(codename="view_modelesupprime").exists())

        recharger(reponse)

        for permissions in (Group.objects.get(name="Groupe").permissions,
                            User.objects.get(username="super").user_permissions):
            self.assertEqual(
                list(permissions.values_list("codename", flat=True)), ["view_client"])
