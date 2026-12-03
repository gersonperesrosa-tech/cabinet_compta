"""Tests du contrôle d'accès central (cabinet_compta/acces.py)."""

import re

from django.contrib.auth.models import AnonymousUser, Group, User
from django.core import mail
from django.http import HttpResponse
from django.test import Client as Navigateur, RequestFactory, TestCase
from django.urls import get_resolver, reverse

from cabinet_compta import acces
from dossiers.models import (
    AuditLog,
    Client,
    NotificationEmail,
    NotificationPaie,
    SeuilFiscal,
    SuiviComptable,
)
from paie.models import PaieMois, Salarie, VariablePaie


# Écrit en dur, exprès : ces adresses ne sont pas relues depuis acces.py.
CHEMINS_PUBLICS = {
    "/",
    "/login/",
    "/dossiers/login/",
    "/dossiers/logout/",
    "/dossiers/reset-password/",
    "/dossiers/reset-password/done/",
    "/dossiers/reset-password/confirm/x/x/",
    "/dossiers/reset-password/complete/",
    "/cron/ping/",
}
CHEMINS_CONNECTES = {
    "/dossiers/mon-profil/",
    "/dossiers/changer-mot-de-passe/",
    "/dossiers/changer-mot-de-passe/succes/",
    "/admin-panel/access-denied/",
}


def toutes_les_urls():
    """[(chemin, nom, public visé)] pour toutes les URL, hors /admin/ et /static/.

    Le public visé (« public », « connecte », « client », « partenaire » ou
    « cabinet ») est déduit du fichier de la vue, pas des listes d'acces.py :
    une URL mal rangée dans ces listes fait donc échouer les tests.
    """
    resultat = []

    def parcourir(patterns, prefixe, espace):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                if p.app_name == "admin":
                    continue
                parcourir(
                    p.url_patterns,
                    prefixe + str(p.pattern),
                    espace + (f"{p.namespace}:" if p.namespace else ""),
                )
                continue
            route = str(p.pattern)
            if route.startswith("^static/"):
                continue
            chemin = re.sub(r"<int:\w+>", "1", prefixe + route)
            chemin = "/" + re.sub(r"<[^>]+>", "x", chemin)
            module = p.callback.__module__
            if chemin in CHEMINS_PUBLICS:
                public = "public"
            elif chemin in CHEMINS_CONNECTES:
                public = "connecte"
            elif module in ("paie.views_client", "paie.views"):
                public = "client"
            elif module == "paie.views_partenaire":
                public = "partenaire"
            else:
                public = "cabinet"
            resultat.append((chemin, f"{espace}{p.name}", public))

    parcourir(get_resolver().url_patterns, "", "")
    return resultat


class BaseAcces(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Noms avec majuscule, comme en production.
        cls.groupe_client = Group.objects.create(name="Client")
        cls.groupe_partenaire = Group.objects.create(name="Partenaire")

        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)
        cls.superuser = User.objects.create_user("super", password="x", is_superuser=True)
        cls.partenaire = User.objects.create_user("partenaire", password="x")
        cls.partenaire.groups.add(cls.groupe_partenaire)
        cls.sans_role = User.objects.create_user("sans_role", password="x")
        cls.client_sans_fiche = User.objects.create_user("sans_fiche", password="x")
        cls.client_sans_fiche.groups.add(cls.groupe_client)

        cls.user_a, cls.fiche_a, cls.salarie_a, cls.mois_a = cls._client("Alpha")
        cls.user_b, cls.fiche_b, cls.salarie_b, cls.mois_b = cls._client("Beta")

    @classmethod
    def _client(cls, nom):
        user = User.objects.create_user(nom.lower(), password="x")
        user.groups.add(cls.groupe_client)
        fiche = Client.objects.create(
            nom=nom, forme_juridique="SARL", user=user, module_paie=True,
        )
        salarie = Salarie.objects.create(client=fiche, nom=f"Salarie{nom}", prenom="Jean")
        mois = PaieMois.objects.create(client=fiche, annee=2026, mois=10)
        return user, fiche, salarie, mois

    def assert_renvoye(self, reponse, nom_url):
        self.assertRedirects(reponse, reverse(nom_url), fetch_redirect_response=False)

    def assert_renvoye_connexion(self, reponse):
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse.url.startswith("/login/?next="), reponse.url)


# ----------------------------------------------------
#   TOUTES LES URL DU PROJET
# ----------------------------------------------------

class ToutesLesUrlsTests(BaseAcces):
    def test_le_parcours_trouve_bien_les_urls(self):
        urls = toutes_les_urls()
        # 172 depuis la phase 2c (15 routes des anciens modules de clôture retirées)
        self.assertGreater(len(urls), 165)
        publics = [public for _, _, public in urls]
        self.assertEqual(publics.count("public"), len(CHEMINS_PUBLICS))
        self.assertEqual(publics.count("connecte"), len(CHEMINS_CONNECTES))
        self.assertEqual(publics.count("client"), 9)
        self.assertEqual(publics.count("partenaire"), 9)

    def test_les_listes_ne_contiennent_que_des_urls_existantes(self):
        noms = {nom for _, nom, _ in toutes_les_urls()}
        listes = (acces.URLS_PUBLIQUES, acces.URLS_CONNECTES,
                  acces.URLS_CLIENT, acces.URLS_PARTENAIRE)
        for liste in listes:
            self.assertEqual(liste - noms, set())

    def test_anonyme_renvoye_a_la_connexion(self):
        for chemin, _, public in toutes_les_urls():
            if public == "public":
                continue
            for methode in (self.client.get, self.client.post):
                with self.subTest(chemin=chemin, methode=methode.__name__):
                    self.assert_renvoye_connexion(methode(chemin))
        # Aucune vue n'a été exécutée.
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_pages_publiques_ouvertes_sans_connexion(self):
        for chemin in CHEMINS_PUBLICS - {"/dossiers/logout/"}:
            with self.subTest(chemin=chemin):
                self.assertEqual(self.client.get(chemin).status_code, 200)
        self.assertRedirects(self.client.get("/dossiers/logout/"), reverse("login"))

    def _verifier_refus(self, user, autorises, accueil):
        self.client.force_login(user)
        for chemin, _, public in toutes_les_urls():
            if public in autorises:
                continue
            for methode in (self.client.get, self.client.post):
                with self.subTest(chemin=chemin, methode=methode.__name__):
                    self.assert_renvoye(methode(chemin), accueil)
        self.assertEqual(AuditLog.objects.count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_client_refuse_hors_de_ses_pages(self):
        self._verifier_refus(
            self.user_a, {"public", "connecte", "client"}, "paie:paie_client_dashboard",
        )

    def test_partenaire_refuse_hors_de_ses_pages(self):
        self._verifier_refus(
            self.partenaire, {"public", "connecte", "partenaire"}, "paie:partenaire_dashboard",
        )

    def test_chaque_role_passe_sur_ses_pages(self):
        # Middleware seul : les vues ne sont pas exécutées.
        ok = HttpResponse("ok")
        middleware = acces.AccesMiddleware(lambda request: ok)
        tout = {"public", "connecte", "client", "partenaire", "cabinet"}
        roles = (
            (AnonymousUser(), {"public"}),
            (self.sans_role, {"public", "connecte"}),
            (self.user_a, {"public", "connecte", "client"}),
            (self.partenaire, {"public", "connecte", "partenaire"}),
            (self.staff, tout),
            (self.superuser, tout),
        )
        for user, autorises in roles:
            for chemin, _, public in toutes_les_urls():
                if public not in autorises:
                    continue
                with self.subTest(user=str(user), chemin=chemin):
                    request = RequestFactory().get(chemin)
                    request.user = user
                    self.assertIs(middleware(request), ok)


# ----------------------------------------------------
#   COMPORTEMENT DU CONTRÔLE
# ----------------------------------------------------

class ComportementTests(BaseAcces):
    def test_next_garde_l_adresse_demandee(self):
        reponse = self.client.get("/dossiers/seuils/?a=1")
        self.assertEqual(reponse.url, "/login/?next=/dossiers/seuils/%3Fa%3D1")

    def test_url_inconnue_reste_un_404(self):
        for user in (None, self.user_a, self.staff):
            if user:
                self.client.force_login(user)
            self.assertEqual(self.client.get("/nexiste/pas/").status_code, 404)

    def test_slash_final_manquant_redirige_comme_avant(self):
        self.client.force_login(self.staff)
        reponse = self.client.get("/dossiers/seuils")
        self.assertEqual((reponse.status_code, reponse.url), (301, "/dossiers/seuils/"))

    def test_admin_django_garde_son_propre_controle(self):
        reponse = self.client.get("/admin/")
        self.assertTrue(reponse.url.startswith("/admin/login/"))
        self.client.force_login(self.user_a)
        self.assertTrue(self.client.get("/admin/").url.startswith("/admin/login/"))
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_message_affiche_sur_l_accueil(self):
        for user in (self.user_a, self.partenaire):
            self.client.force_login(user)
            reponse = self.client.get(reverse("liste_clients"), follow=True)
            self.assertEqual(len(reponse.redirect_chain), 1)
            self.assertContains(reponse, "pas accès à cette page")

    def test_compte_sans_role_deconnecte_sans_boucle(self):
        self.client.force_login(self.sans_role)
        reponse = self.client.get(reverse("user_space"), follow=True)
        self.assertEqual(len(reponse.redirect_chain), 1)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "aucune page")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_connexion_envoie_chacun_sur_son_accueil(self):
        for user, accueil in (
            (self.staff, "user_space"),
            (self.superuser, "user_space"),
            (self.user_a, "paie:paie_client_dashboard"),
            (self.partenaire, "paie:partenaire_dashboard"),
        ):
            with self.subTest(user=user.username):
                reponse = Navigateur().post(
                    "/login/", {"username": user.username, "password": "x"},
                )
                self.assert_renvoye(reponse, accueil)

    def test_connexion_d_un_compte_sans_role(self):
        reponse = self.client.post(
            "/login/", {"username": "sans_role", "password": "x"}, follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "aucune page")

    def test_compte_desactive_renvoye_a_la_connexion(self):
        self.client.force_login(self.user_a)
        User.objects.filter(pk=self.user_a.pk).update(is_active=False)
        self.assert_renvoye_connexion(self.client.get(reverse("paie:paie_client_dashboard")))

    def test_groupes_sans_tenir_compte_des_majuscules(self):
        Group.objects.filter(pk=self.groupe_client.pk).update(name="cLIENT")
        Group.objects.filter(pk=self.groupe_partenaire.pk).update(name="partenaire")
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse("paie:paie_client_dashboard")).status_code, 200)
        self.client.force_login(self.partenaire)
        self.assertEqual(self.client.get(reverse("paie:partenaire_dashboard")).status_code, 200)

    def test_profil_et_mot_de_passe_avec_le_bon_menu(self):
        for user, base in (
            (self.user_a, "base_paie_client.html"),
            (self.partenaire, "base_partenaire.html"),
            (self.staff, "base.html"),
        ):
            self.client.force_login(user)
            for nom in ("mon_profil", "change_password", "password_change_done"):
                with self.subTest(user=user.username, nom=nom):
                    reponse = self.client.get(reverse(nom))
                    self.assertEqual(reponse.status_code, 200)
                    self.assertTemplateUsed(reponse, base)


class AdressesSignaleesTests(BaseAcces):
    """Les adresses qui étaient ouvertes."""

    def test_inscription_supprimee(self):
        donnees = {"username": "pirate", "password1": "Zx81-azerty", "password2": "Zx81-azerty"}
        self.assertEqual(self.client.get("/dossiers/register/").status_code, 404)
        self.assertEqual(self.client.post("/dossiers/register/", donnees).status_code, 404)
        self.assertFalse(User.objects.filter(username="pirate").exists())

    def test_fermees_a_tous_sauf_au_cabinet(self):
        seuil = SeuilFiscal.objects.create(module="IS", code="ACOMPTE", valeur=1)
        chemins = (
            "/dossiers/notifications/emails/",
            f"/dossiers/seuils/{seuil.pk}/delete/",
            f"/dossiers/suivi-comptable/{self.fiche_a.pk}/2026/",
            "/paie/cabinet/",
        )
        for user in (None, self.user_a, self.partenaire):
            navigateur = Navigateur()
            if user:
                navigateur.force_login(user)
            for chemin in chemins:
                for methode in (navigateur.get, navigateur.post):
                    with self.subTest(user=str(user), chemin=chemin, methode=methode.__name__):
                        reponse = methode(chemin, {"event": "BS_FAIT", "email": "x@example.com"})
                        if user:
                            self.assert_renvoye(reponse, acces.accueil(user))
                        else:
                            self.assert_renvoye_connexion(reponse)
        self.assertTrue(SeuilFiscal.objects.filter(pk=seuil.pk).exists())
        self.assertFalse(SuiviComptable.objects.exists())
        self.assertFalse(NotificationEmail.objects.exists())
        self.assertEqual(mail.outbox, [])


# ----------------------------------------------------
#   CHACUN OUVRE TOUJOURS SES PAGES
# ----------------------------------------------------

class PagesOuvertesTests(BaseAcces):
    def assert_ouvre(self, user, urls):
        self.client.force_login(user)
        for url in urls:
            with self.subTest(user=user.username, url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_cabinet(self):
        noms = (
            "user_space", "liste_clients", "seuils_list", "notification_email_settings",
            "todo_list", "user_notes", "tva_annees", "fiscal_annees",
            "cloture_create", "dp_gestion", "facturation_sociale:gestion",
            "paie:cabinet_dashboard", "paie:cabinet_clients_paie", "paie:cabinet_suivi_annuel",
            "paie:partenaire_dashboard", "paie:partenaire_liste_clients", "paie:client_salaries",
        )
        for user in (self.staff, self.superuser):
            self.assert_ouvre(user, [reverse(nom) for nom in noms])
        self.assert_ouvre(self.staff, [
            reverse("paie:client_fiche_salarie", args=[self.salarie_a.pk]),
            reverse("paie:client_salarie_remunerations", args=[self.salarie_b.pk]),
            reverse("paie:client_mois_detail", args=[self.mois_a.pk]),
            reverse("paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_a.pk]),
        ])
        self.assert_ouvre(self.superuser, [
            reverse("admin_dashboard"), reverse("admin_users_list"), reverse("admin_groups_list"),
        ])

    def test_client(self):
        self.assert_ouvre(self.user_a, [
            reverse("paie:paie_client_dashboard"),
            reverse("paie:client_salaries"),
            reverse("paie:client_liste_mois"),
            reverse("paie:client_fiche_salarie", args=[self.salarie_a.pk]),
            reverse("paie:client_salarie_remunerations", args=[self.salarie_a.pk]),
            reverse("paie:client_mois_detail", args=[self.mois_a.pk]),
            reverse("paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_a.pk]),
            reverse("mon_profil"),
        ])

    def test_client_saisit_et_valide_ses_variables(self):
        self.client.force_login(self.user_a)
        self.client.post(
            reverse("paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_a.pk]),
            {"primes": "100"},
        )
        self.assertEqual(VariablePaie.objects.get(salarie=self.salarie_a).primes, "100")
        self.client.post(reverse("paie:client_valider_mois", args=[self.mois_a.pk]))
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.client_valide)
        self.client.post(reverse("paie:client_creer_mois_suivant"))
        self.assertTrue(PaieMois.objects.filter(client=self.fiche_a, mois=11).exists())

    def test_partenaire(self):
        self.assert_ouvre(self.partenaire, [
            reverse("paie:partenaire_dashboard"),
            reverse("paie:partenaire_liste_clients"),
            reverse("paie:partenaire_mois_client", args=[self.fiche_a.pk]),
            reverse("paie:partenaire_variables_mois", args=[self.mois_a.pk]),
            reverse("paie:partenaire_detail_salarie_mois", args=[self.mois_a.pk, self.salarie_a.pk]),
            reverse("mon_profil"),
        ])

    def test_partenaire_actions(self):
        self.client.force_login(self.partenaire)
        notif = NotificationPaie.objects.create(client=self.fiche_a, paie_mois=self.mois_a)
        self.client.post(reverse("paie:notification_lue", args=[notif.pk]))
        notif.refresh_from_db()
        self.assertTrue(notif.lu_partenaire)
        for nom in ("partenaire_bs_a_verifier", "partenaire_bs_fait", "partenaire_dsn_faite"):
            self.client.post(reverse(f"paie:{nom}", args=[self.mois_a.pk]))
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.bs_a_verifier and self.mois_a.bs_fait and self.mois_a.dsn_faite)


# ----------------------------------------------------
#   CLOISONNEMENT ENTRE CLIENTS
# ----------------------------------------------------

class CloisonnementClientTests(BaseAcces):
    def test_un_client_ne_voit_pas_les_donnees_d_un_autre(self):
        self.client.force_login(self.user_a)
        chemins = (
            reverse("paie:client_fiche_salarie", args=[self.salarie_b.pk]),
            reverse("paie:client_salarie_remunerations", args=[self.salarie_b.pk]),
            reverse("paie:client_mois_detail", args=[self.mois_b.pk]),
            reverse("paie:client_variables_salarie", args=[self.mois_b.pk, self.salarie_b.pk]),
            reverse("paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_b.pk]),
            reverse("paie:client_variables_salarie", args=[self.mois_b.pk, self.salarie_a.pk]),
        )
        for chemin in chemins:
            for methode in (self.client.get, self.client.post):
                with self.subTest(chemin=chemin, methode=methode.__name__):
                    self.assertEqual(methode(chemin, {"primes": "999"}).status_code, 404)
        # POST uniquement
        valider = reverse("paie:client_valider_mois", args=[self.mois_b.pk])
        self.assertEqual(self.client.get(valider).status_code, 405)
        self.assertEqual(self.client.post(valider).status_code, 404)
        self.mois_b.refresh_from_db()
        self.assertFalse(self.mois_b.client_valide)
        self.assertFalse(VariablePaie.objects.exists())

    def test_les_listes_sont_filtrees(self):
        self.client.force_login(self.user_a)
        reponse = self.client.get(reverse("paie:client_salaries"))
        self.assertContains(reponse, "SalarieAlpha")
        self.assertNotContains(reponse, "SalarieBeta")

    def test_groupe_utilisateur_ne_donne_plus_acces_a_tout(self):
        self.user_a.groups.add(Group.objects.create(name="Utilisateur"))
        self.client.force_login(self.user_a)
        reponse = self.client.get(reverse("paie:client_salaries"))
        self.assertNotContains(reponse, "SalarieBeta")
        chemin = reverse("paie:client_mois_detail", args=[self.mois_b.pk])
        self.assertEqual(self.client.get(chemin).status_code, 404)

    def test_client_sans_fiche_ne_plante_pas(self):
        self.client.force_login(self.client_sans_fiche)
        for chemin, _, public in toutes_les_urls():
            if public != "client":
                continue
            with self.subTest(chemin=chemin):
                reponse = self.client.get(chemin, follow=True)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.redirect_chain[-1][0], reverse("mon_profil"))
                self.assertContains(reponse, "lié à aucun client")

    def test_client_sans_fiche_sur_une_page_du_cabinet(self):
        self.client.force_login(self.client_sans_fiche)
        reponse = self.client.get(reverse("liste_clients"), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.redirect_chain[-1][0], reverse("mon_profil"))

    def test_cabinet_sur_les_pages_propres_a_un_client(self):
        self.client.force_login(self.staff)
        for nom in ("paie_client_dashboard", "client_liste_mois", "client_creer_mois_suivant"):
            with self.subTest(nom=nom):
                reponse = self.client.get(reverse(f"paie:{nom}"), follow=True)
                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, "lié à aucun client")
        self.assertEqual(PaieMois.objects.count(), 2)

    def test_cabinet_valide_un_mois(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("paie:client_valider_mois", args=[self.mois_b.pk]))
        self.mois_b.refresh_from_db()
        self.assertTrue(self.mois_b.client_valide)


# ----------------------------------------------------
#   SUPPRESSIONS EN POST
# ----------------------------------------------------

class SuppressionsEnPostTests(BaseAcces):
    def setUp(self):
        self.seuil = SeuilFiscal.objects.create(module="IS", code="ACOMPTE", valeur=1)
        self.email = NotificationEmail.objects.create(event="BS_FAIT", email="x@example.com")
        self.cible = User.objects.create_user("cible")
        self.actions = (
            reverse("seuils_delete", args=[self.seuil.pk]),
            reverse("notification_email_delete", args=[self.email.pk]),
            reverse("admin_user_toggle", args=[self.cible.pk]),
            reverse("admin_user_delete", args=[self.cible.pk]),
        )
        self.pages = (
            reverse("seuils_list"),
            reverse("notification_email_settings"),
            reverse("admin_users_list"),
        )
        self.client.force_login(self.superuser)

    def assert_rien_change(self):
        self.assertTrue(SeuilFiscal.objects.filter(pk=self.seuil.pk).exists())
        self.assertTrue(NotificationEmail.objects.filter(pk=self.email.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.cible.pk, is_active=True).exists())

    def test_get_ne_change_rien(self):
        for action in self.actions:
            with self.subTest(action=action):
                self.assertEqual(self.client.get(action).status_code, 405)
        self.assert_rien_change()

    def test_post_sans_csrf_refuse(self):
        navigateur = Navigateur(enforce_csrf_checks=True)
        navigateur.force_login(self.superuser)
        for action in self.actions:
            with self.subTest(action=action):
                self.assertEqual(navigateur.post(action).status_code, 403)
        self.assert_rien_change()

    def test_post_fonctionne(self):
        seuil, email, toggle, delete = self.actions
        self.assert_renvoye(self.client.post(seuil), "seuils_list")
        self.assertFalse(SeuilFiscal.objects.filter(pk=self.seuil.pk).exists())

        self.assert_renvoye(self.client.post(email), "notification_email_settings")
        self.assertFalse(NotificationEmail.objects.filter(pk=self.email.pk).exists())

        self.client.post(toggle)
        self.cible.refresh_from_db()
        self.assertFalse(self.cible.is_active)

        reponse = self.client.post(delete, follow=True)
        self.assertFalse(User.objects.filter(pk=self.cible.pk).exists())
        self.assertContains(reponse, "Utilisateur supprimé")

    def test_les_pages_utilisent_des_formulaires_avec_csrf_et_confirmation(self):
        contenu = "".join(self.client.get(page).content.decode() for page in self.pages)
        for action in self.actions:
            with self.subTest(action=action):
                self.assertNotIn(f'href="{action}"', contenu)
                formulaire = re.search(
                    rf'<form method="post" action="{action}".*?</form>', contenu, re.S,
                )
                self.assertIsNotNone(formulaire)
                self.assertIn("csrfmiddlewaretoken", formulaire.group())
                self.assertIn("return confirm(", formulaire.group())

    def test_utilisateurs_reserves_au_superutilisateur(self):
        self.client.force_login(self.staff)
        for action in self.actions[2:]:
            self.client.post(action)
        self.assert_rien_change()


# ----------------------------------------------------
#   JOURNAL D'AUDIT
# ----------------------------------------------------

class AuditMotsDePasseTests(BaseAcces):
    def assert_masque(self, *secrets):
        journal = str(list(AuditLog.objects.values_list("metadata", flat=True)))
        self.assertIn("***", journal)
        for secret in secrets:
            self.assertNotIn(secret, journal)
        return journal

    def test_connexion(self):
        self.client.post("/login/", {"username": "staff", "password": "Secret-Connexion"})
        self.assertIn("staff", self.assert_masque("Secret-Connexion"))

    def test_changement_de_mot_de_passe(self):
        self.client.force_login(self.user_a)
        self.client.post(reverse("change_password"), {
            "old_password": "Ancien-Secret", "new_password1": "Nouveau-Secret",
            "new_password2": "Nouveau-Secret", "csrfmiddlewaretoken": "Jeton-Secret",
        })
        self.assert_masque("Ancien-Secret", "Nouveau-Secret", "Jeton-Secret")

    def test_creation_d_un_compte(self):
        self.client.force_login(self.superuser)
        self.client.post(reverse("admin_user_add"), {
            "username": "nouveau", "password": "Secret-Creation", "group": self.groupe_client.pk,
        })
        self.assertTrue(User.objects.get(username="nouveau").check_password("Secret-Creation"))
        self.assertIn("nouveau", self.assert_masque("Secret-Creation"))
