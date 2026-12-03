import json
from datetime import date

from django.contrib.auth.models import User
from django.test import Client as DjangoClient, TestCase
from django.urls import reverse

from dossiers.models import Client
from .models import (
    ClotureAnnee,
    ClotureExperimentaleCellule,
    ClotureExperimentaleLigne,
    ModuleCA12,
    ModuleDeclarations,
    ModuleISCI,
    ModuleJuridique,
    ModuleMission,
    ModulePlaquettesLiasse,
    ModuleRevision,
)
from .views import EXPERIMENTAL_COLUMNS, JURIDIQUE_COLUMNS, _experimental_status


class TableauExperimentalClotureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("cabinet", password="secret", is_staff=True)
        self.client.force_login(self.user)
        self.cloture = ClotureAnnee.objects.create(annee=2026)
        self.included_client = Client.objects.create(numero=10, nom="Alpha", forme_juridique="SARL")
        self.excluded_client = Client.objects.create(numero=20, nom="Beta", forme_juridique="SAS")
        self.cloture.clients.add(self.included_client)
        self.page_url = reverse("tableau_experimental_cloture")
        self.save_url = reverse("sauvegarder_cellule_experimentale")

    def _save(self, **updates):
        payload = {
            "cloture_id": self.cloture.id,
            "client_id": self.included_client.id,
            "column": "pre_revision",
            "text": "À contrôler",
            "color": "yellow",
            "version": 0,
        }
        payload.update(updates)
        return self.client.post(self.save_url, data=json.dumps(payload), content_type="application/json")

    def test_page_shows_closure_clients_and_creates_nothing(self):
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertContains(response, "Alpha")
        self.assertNotContains(response, '"client":"Beta"')
        (row,) = response.context["table_rows"]
        self.assertEqual((row["version"], row["statut_code"]), (0, "non_commence"))
        self.assertEqual(set(row["colors"].values()), {"none"})
        self.assertFalse(ClotureExperimentaleLigne.objects.exists())
        self.assertFalse(ClotureExperimentaleCellule.objects.exists())

    def test_renomme_en_suivi_cloture(self):
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertContains(response, "<h1 class=\"mb-1\">Suivi Clôture</h1>", html=False)
        self.assertContains(response, '<span class="sidebar-text">Suivi Clôture</span>')
        for texte in ("xpérimental", "Espace de test", ">Prêt<"):
            self.assertNotContains(response, texte)
        line = ClotureExperimentaleLigne(cloture=self.cloture, client=self.included_client)
        self.assertEqual(str(line), f"Suivi Clôture — {self.included_client} (2026)")

    def test_saved_line_of_a_removed_client_is_still_shown(self):
        self._save()
        self.cloture.clients.clear()
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertEqual([row["client"] for row in response.context["table_rows"]], ["Alpha"])

    def test_page_subscribes_to_tabulator_edit_and_selection_events(self):
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertContains(response, 'table.on("cellClick"')
        self.assertContains(response, 'table.on("cellEdited"')
        self.assertContains(response, 'table.on("dataFiltered"')
        self.assertNotContains(response, 'cellEdited: cell =>')

    def test_palette_keeps_the_selected_tabulator_cell_component(self):
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertContains(response, "activeCell = cell;")
        self.assertNotContains(response, "table.getRow(activeCell.rowId)")
        self.assertContains(response, 'editTriggerEvent: "dblclick"')
        self.assertContains(response, "experimental-active-cell")
        self.assertContains(response, "activeCellKey = {rowId: cell.getRow().getData().id, field: cell.getField()}")
        self.assertContains(response, "refreshActiveCellOutline();")

    def test_save_persists_text_color_and_recalculates_status(self):
        response = self._save()
        self.assertEqual(response.status_code, 200)
        line = ClotureExperimentaleLigne.objects.get()
        cell = line.cellules.get(colonne="pre_revision")
        self.assertEqual((cell.texte, cell.couleur), ("À contrôler", "yellow"))
        self.assertEqual(line.statut_general, "en_cours")

        version = response.json()["version"]
        response = self._save(color="dark_green", version=version)
        self.assertEqual(response.status_code, 200)
        line.refresh_from_db()
        self.assertEqual(line.statut_general, "en_cours")  # les autres cellules restent blanches

    def test_color_is_independent_from_text_and_persists_after_reload(self):
        response = self._save(text="Texte conservé", color="yellow")
        self.assertEqual(response.status_code, 200)

        response = self._save(
            text="Texte conservé",
            color="red",
            version=response.json()["version"],
        )
        self.assertEqual(response.status_code, 200)
        cell = ClotureExperimentaleCellule.objects.get(colonne="pre_revision")
        self.assertEqual((cell.texte, cell.couleur), ("Texte conservé", "red"))

        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertEqual(response.context["table_rows"][0]["pre_revision"], "Texte conservé")
        self.assertEqual(response.context["table_rows"][0]["colors"]["pre_revision"], "red")

    def test_all_palette_colors_are_accepted(self):
        version = 0
        for color in ("none", "gray", "yellow", "orange", "light_green", "dark_green", "red"):
            response = self._save(text="", color=color, version=version)
            self.assertEqual(response.status_code, 200)
            version = response.json()["version"]
            self.assertEqual(
                ClotureExperimentaleCellule.objects.get(colonne="pre_revision").couleur,
                color,
            )

    def test_successive_changes_on_one_line_persist_after_reload(self):
        first = self._save(text="Première étape", color="yellow")
        self.assertEqual(first.status_code, 200)
        second = self._save(
            column="relance_pieces",
            text="Deuxième étape",
            color="dark_green",
            version=first.json()["version"],
        )
        self.assertEqual(second.status_code, 200)

        response = self.client.get(self.page_url, {"annee": 2026})
        row = response.context["table_rows"][0]
        self.assertEqual(row["pre_revision"], "Première étape")
        self.assertEqual(row["colors"]["pre_revision"], "yellow")
        self.assertEqual(row["relance_pieces"], "Deuxième étape")
        self.assertEqual(row["colors"]["relance_pieces"], "dark_green")
        self.assertEqual(row["version"], second.json()["version"])

    def test_page_issues_csrf_cookie_for_ajax_save(self):
        csrf_client = DjangoClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        page = csrf_client.get(self.page_url, {"annee": 2026})
        self.assertIn("csrftoken", page.cookies)

        payload = {
            "cloture_id": self.cloture.id,
            "client_id": self.included_client.id,
            "column": "pre_revision",
            "text": "Sauvegarde AJAX",
            "color": "yellow",
            "version": 0,
        }
        response = csrf_client.post(
            self.save_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=page.cookies["csrftoken"].value,
        )
        self.assertEqual(response.status_code, 200)

    def test_all_gray_or_dark_green_is_completed_and_stale_write_is_rejected(self):
        columns = [key for key, _label in EXPERIMENTAL_COLUMNS]
        version = 0
        for column in columns:
            line = ClotureExperimentaleLigne.objects.filter(statut_general="termine")
            self.assertFalse(line.exists())
            color = "dark_green" if column == "pre_revision" else "gray"
            response = self._save(column=column, color=color, version=version)
            self.assertEqual(response.status_code, 200)
            version = response.json()["version"]
        line = ClotureExperimentaleLigne.objects.get()
        self.assertEqual((line.statut_general, line.version), ("termine", 17))
        self.assertEqual(line.cellules.count(), 17)
        stale_response = self._save(version=4)
        self.assertEqual(stale_response.status_code, 409)

    def test_invalid_color_and_client_outside_closure_are_rejected(self):
        self.assertEqual(self._save(color="blue").status_code, 400)
        self.assertEqual(self._save(client_id=self.excluded_client.id).status_code, 404)

    def test_status_rules_apply_in_the_required_priority_order(self):
        self.assertEqual(_experimental_status(["none"] * 17), "non_commence")
        self.assertEqual(_experimental_status(["gray", "dark_green"] * 8 + ["gray"]), "termine")
        self.assertEqual(_experimental_status(["none", "gray"] + ["dark_green"] * 15), "en_cours")


class DeuxTableauxTests(TestCase):
    """Suivi Clôture et Juridique partagent le même moteur."""

    def setUp(self):
        self.user = User.objects.create_user("cabinet", password="secret", is_staff=True)
        self.client.force_login(self.user)
        self.cloture = ClotureAnnee.objects.create(annee=2026)
        self.alpha = Client.objects.create(numero=10, nom="Alpha", forme_juridique="SARL")
        self.beta = Client.objects.create(numero=20, nom="Beta", forme_juridique="SAS")
        self.cloture.clients.add(self.alpha, self.beta)
        self.save_url = reverse("sauvegarder_cellule_experimentale")
        self.cloture_url = reverse("tableau_experimental_cloture")
        self.juridique_url = reverse("suivi_juridique")

    def _inscrire_juridique(self, client=None):
        return ClotureExperimentaleLigne.objects.create(
            cloture=self.cloture, client=client or self.alpha, tableau="juridique")

    def _save(self, **updates):
        payload = {
            "tableau": "juridique",
            "cloture_id": self.cloture.id,
            "client_id": self.alpha.id,
            "column": "juridique_fait",
            "text": "Fait",
            "color": "yellow",
            "version": 0,
        }
        payload.update(updates)
        payload = {cle: valeur for cle, valeur in payload.items() if valeur is not None}
        return self.client.post(self.save_url, data=json.dumps(payload), content_type="application/json")

    def test_les_deux_tableaux_s_affichent_sans_rien_creer(self):
        self._inscrire_juridique()
        nb_lignes = ClotureExperimentaleLigne.objects.count()

        cloture = self.client.get(self.cloture_url, {"annee": 2026})
        self.assertEqual(cloture.status_code, 200)
        self.assertEqual([r["client"] for r in cloture.context["table_rows"]], ["Alpha", "Beta"])
        self.assertIn("pre_revision", cloture.context["table_rows"][0])

        juridique = self.client.get(self.juridique_url, {"annee": 2026})
        self.assertEqual(juridique.status_code, 200)
        # Seuls les clients inscrits au juridique
        (ligne,) = juridique.context["table_rows"]
        self.assertEqual(ligne["client"], "Alpha")
        self.assertEqual(set(ligne["colors"]), {cle for cle, _ in JURIDIQUE_COLUMNS})
        self.assertNotIn("pre_revision", ligne)
        self.assertContains(juridique, 'tableauCode = "juridique"')

        self.assertEqual(ClotureExperimentaleLigne.objects.count(), nb_lignes)
        self.assertFalse(ClotureExperimentaleCellule.objects.exists())

    def test_une_cellule_s_enregistre_dans_le_bon_tableau(self):
        ligne = self._inscrire_juridique()
        self.assertEqual(self._save().status_code, 200)
        cellule = ClotureExperimentaleCellule.objects.get()
        self.assertEqual((cellule.ligne, cellule.colonne, cellule.texte), (ligne, "juridique_fait", "Fait"))
        # Aucune ligne du Suivi Clôture n'a été créée
        self.assertFalse(ClotureExperimentaleLigne.objects.filter(tableau="cloture").exists())

        reponse = self._save(tableau="cloture", column="pre_revision", text="Révision")
        self.assertEqual(reponse.status_code, 200)
        ligne_cloture = ClotureExperimentaleLigne.objects.get(tableau="cloture")
        self.assertEqual(ligne_cloture.cellules.get().colonne, "pre_revision")
        self.assertEqual(ligne.cellules.count(), 1)

        affichage = self.client.get(self.juridique_url, {"annee": 2026}).context["table_rows"][0]
        self.assertEqual((affichage["juridique_fait"], affichage["colors"]["juridique_fait"]), ("Fait", "yellow"))

    def test_colonne_refusee_dans_l_autre_tableau(self):
        self._inscrire_juridique()
        self.assertEqual(self._save(column="pre_revision").status_code, 400)
        self.assertEqual(self._save(tableau="cloture", column="juridique_fait").status_code, 400)
        self.assertEqual(self._save(tableau="inconnu").status_code, 400)
        self.assertFalse(ClotureExperimentaleCellule.objects.exists())
        self.assertFalse(ClotureExperimentaleLigne.objects.filter(tableau="cloture").exists())

    def test_juridique_refuse_sans_inscription(self):
        self.assertEqual(self._save().status_code, 404)
        self.assertFalse(ClotureExperimentaleLigne.objects.exists())

    def test_ancienne_page_sans_tableau_ecrit_dans_le_suivi_cloture(self):
        reponse = self._save(tableau=None, column="pre_revision")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(ClotureExperimentaleLigne.objects.get().tableau, "cloture")

    def test_lignes_existantes_dans_le_suivi_cloture(self):
        # Une ligne créée sans préciser le tableau, comme avant la migration 0014
        ligne = ClotureExperimentaleLigne.objects.create(cloture=self.cloture, client=self.alpha, version=3)
        ClotureExperimentaleCellule.objects.create(ligne=ligne, colonne="liasse", texte="Envoyée", couleur="gray")
        self.assertEqual(ligne.tableau, "cloture")

        rows = self.client.get(self.cloture_url, {"annee": 2026}).context["table_rows"]
        alpha = rows[0]
        self.assertEqual((alpha["liasse"], alpha["colors"]["liasse"], alpha["version"]), ("Envoyée", "gray", 3))
        self.assertEqual(self.client.get(self.juridique_url, {"annee": 2026}).context["table_rows"], [])

    def _archiver_alpha_en_2026(self):
        Client.objects.filter(pk=self.alpha.pk).update(archive=True, date_archivage=date(2026, 3, 15))

    def _clients_affiches(self, url, annee):
        rows = self.client.get(url, {"annee": annee}).context["table_rows"]
        return {row["client"]: row["archive"] for row in rows}

    def test_archive_visible_jusqu_a_son_annee_d_archivage(self):
        annees = {annee: ClotureAnnee.objects.create(annee=annee) for annee in (2025, 2027)}
        annees[2026] = self.cloture
        for cloture in annees.values():
            cloture.clients.add(self.alpha, self.beta)
            ClotureExperimentaleLigne.objects.create(cloture=cloture, client=self.alpha, tableau="juridique")
        self._archiver_alpha_en_2026()

        for annee in (2025, 2026):
            for url in (self.cloture_url, self.juridique_url):
                affiches = self._clients_affiches(url, annee)
                self.assertTrue(affiches["Alpha"], (url, annee))  # visible, marqué archivé
        self.assertEqual(self._clients_affiches(self.cloture_url, 2026), {"Alpha": True, "Beta": False})
        self.assertEqual(self._clients_affiches(self.cloture_url, 2027), {"Beta": False})
        self.assertEqual(self._clients_affiches(self.juridique_url, 2027), {})
        # Rien n'est supprimé : la ligne Juridique 2027 existe toujours
        self.assertTrue(ClotureExperimentaleLigne.objects.filter(cloture=annees[2027], client=self.alpha).exists())

    def test_saisie_autorisee_pour_un_archive_visible(self):
        self._inscrire_juridique()
        self._archiver_alpha_en_2026()
        for tableau, colonne in (("juridique", "juridique_fait"), ("cloture", "pre_revision")):
            reponse = self._save(tableau=tableau, column=colonne)
            self.assertEqual(reponse.status_code, 200, tableau)
        self.assertEqual(ClotureExperimentaleCellule.objects.count(), 2)

    def test_saisie_refusee_pour_un_archive_d_une_annee_anterieure(self):
        cloture_2027 = ClotureAnnee.objects.create(annee=2027)
        cloture_2027.clients.add(self.alpha)
        ClotureExperimentaleLigne.objects.create(cloture=cloture_2027, client=self.alpha, tableau="juridique")
        self._archiver_alpha_en_2026()
        for tableau, colonne in (("juridique", "juridique_fait"), ("cloture", "pre_revision")):
            reponse = self._save(tableau=tableau, column=colonne, cloture_id=cloture_2027.id)
            self.assertEqual(reponse.status_code, 403, tableau)
            self.assertIn("archivé", reponse.json()["error"])
        self.assertFalse(ClotureExperimentaleCellule.objects.exists())
        self.assertEqual(ClotureExperimentaleLigne.objects.count(), 1)

    def test_ailleurs_un_client_archive_reste_en_lecture_seule(self):
        self._archiver_alpha_en_2026()
        reponse = self.client.post(reverse("cloture_add_juridique", args=[self.cloture.id, self.alpha.id]))
        self.assertRedirects(reponse, reverse("client_archive_interdit"), fetch_redirect_response=False)
        self.assertFalse(ClotureExperimentaleLigne.objects.exists())

    def test_statut_juridique_calcule_sur_ses_colonnes(self):
        self._inscrire_juridique()
        version = 0
        for colonne, _label in JURIDIQUE_COLUMNS:
            reponse = self._save(column=colonne, color="gray", version=version)
            self.assertEqual(reponse.status_code, 200)
            version = reponse.json()["version"]
        self.assertEqual(reponse.json()["statut_code"], "termine")


class MenuClotureTests(TestCase):
    ANCIENNES_PAGES = (
        "gestion_revisions", "gestion_plaquettes_liasse", "gestion_ca12", "gestion_isci",
        "gestion_declarations", "gestion_mission", "gestion_juridique", "gestion_globale_cloture",
    )

    def setUp(self):
        self.client.force_login(User.objects.create_user("cabinet", is_staff=True))
        ClotureAnnee.objects.create(annee=2026)

    def test_menu_avec_suivi_cloture_et_juridique_seulement(self):
        page = self.client.get(reverse("cloture_home"))
        self.assertContains(page, f'href="{reverse("tableau_experimental_cloture")}?annee=2026"')
        self.assertContains(page, f'href="{reverse("suivi_juridique")}?annee=2026"')
        for nom in self.ANCIENNES_PAGES:
            self.assertNotContains(page, f'href="{reverse(nom)}', msg_prefix=nom)
        # La gestion des années reste (choix des clients)
        self.assertContains(page, f'href="{reverse("cloture_create")}"')

    def test_anciennes_pages_toujours_accessibles_par_leur_adresse(self):
        for nom in self.ANCIENNES_PAGES:
            self.assertEqual(self.client.get(reverse(nom), {"annee": 2026}).status_code, 200, nom)


class InscriptionClotureJuridiqueTests(TestCase):
    MODULES_CLOTURE = (
        ModuleRevision,
        ModulePlaquettesLiasse,
        ModuleCA12,
        ModuleISCI,
        ModuleDeclarations,
        ModuleMission,
    )

    def setUp(self):
        self.user = User.objects.create_user("cabinet", password="secret", is_staff=True)
        self.client.force_login(self.user)
        self.cloture = ClotureAnnee.objects.create(annee=2026)
        self.alpha = Client.objects.create(numero=10, nom="Alpha", forme_juridique="SARL")
        self.beta = Client.objects.create(numero=20, nom="Beta", forme_juridique="SAS")
        self.add_url = reverse("cloture_add_clients", args=[self.cloture.id])
        self.detail_url = reverse("cloture_detail", args=[self.cloture.id])

    def _url(self, name, client=None):
        return reverse(name, args=[self.cloture.id, (client or self.alpha).id])

    def _inscrire(self, juridique=False):
        data = {"cloture": [self.alpha.id]}
        if juridique:
            data["juridique"] = [self.alpha.id]
        return self.client.post(self.add_url, data)

    def _ids_modules_cloture(self):
        return [
            list(modele.objects.filter(cloture=self.cloture, client=self.alpha).values_list("id", flat=True))
            for modele in self.MODULES_CLOTURE
        ]

    def _juridique(self, client=None):
        """Inscrit au juridique = une ligne du tableau Juridique existe."""
        return ClotureExperimentaleLigne.objects.filter(
            cloture=self.cloture, client=client or self.alpha, tableau="juridique")

    def test_ajout_sans_juridique(self):
        self.assertRedirects(self._inscrire(), self.detail_url)
        self.assertIn(self.alpha, self.cloture.clients.all())
        self.assertEqual([len(ids) for ids in self._ids_modules_cloture()], [1] * 6)
        self.assertFalse(self._juridique().exists())

    def test_ajout_avec_juridique(self):
        self._inscrire(juridique=True)
        self.assertEqual([len(ids) for ids in self._ids_modules_cloture()], [1] * 6)
        self.assertEqual(self._juridique().count(), 1)

    def test_juridique_ignore_sans_cloture(self):
        self.client.post(self.add_url, {"juridique": [self.alpha.id]})
        self.assertNotIn(self.alpha, self.cloture.clients.all())
        self.assertFalse(self._juridique().exists())
        self.assertFalse(ModuleRevision.objects.exists())

    def test_page_ajout_ne_propose_pas_les_clients_inscrits(self):
        self._inscrire()
        response = self.client.get(self.add_url)
        self.assertEqual(list(response.context["clients"]), [self.beta])

        # Un envoi forcé pour un client déjà inscrit n'ajoute rien
        self._inscrire(juridique=True)
        self.assertFalse(self._juridique().exists())

    def test_ajout_puis_retrait_du_juridique_sans_toucher_aux_autres_modules(self):
        self._inscrire()
        avant = self._ids_modules_cloture()

        self.assertRedirects(self.client.post(self._url("cloture_add_juridique")), self.detail_url)
        self.client.post(self._url("cloture_add_juridique"))
        self.assertEqual(self._juridique().count(), 1)

        self.assertRedirects(self.client.post(self._url("cloture_remove_juridique")), self.detail_url)
        self.assertFalse(self._juridique().exists())
        self.assertEqual(self._ids_modules_cloture(), avant)
        self.assertIn(self.alpha, self.cloture.clients.all())

    def test_juridique_refuse_pour_un_client_hors_cloture(self):
        response = self.client.post(self._url("cloture_add_juridique", self.beta))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self._juridique(self.beta).exists())

    def test_retraits_et_ajout_refuses_en_get(self):
        self._inscrire(juridique=True)
        for name in ("cloture_remove_juridique", "cloture_remove_client", "cloture_add_juridique"):
            self.assertEqual(self.client.get(self._url(name)).status_code, 405, name)
        self.assertEqual(self._juridique().count(), 1)
        self.assertIn(self.alpha, self.cloture.clients.all())
        self.assertEqual([len(ids) for ids in self._ids_modules_cloture()], [1] * 6)

    def test_retraits_refuses_sans_jeton_csrf(self):
        self._inscrire(juridique=True)
        navigateur = DjangoClient(enforce_csrf_checks=True)
        navigateur.force_login(self.user)
        for name in ("cloture_remove_juridique", "cloture_remove_client"):
            self.assertEqual(navigateur.post(self._url(name)).status_code, 403, name)
        self.assertEqual(self._juridique().count(), 1)

    def test_retrait_du_client_supprime_toutes_ses_fiches(self):
        self._inscrire(juridique=True)
        self.client.post(self._url("cloture_remove_client"))
        self.assertNotIn(self.alpha, self.cloture.clients.all())
        self.assertEqual(self._ids_modules_cloture(), [[]] * 6)
        self.assertFalse(self._juridique().exists())

    def test_confirmation_signale_une_ligne_renseignee(self):
        self._inscrire(juridique=True)
        alerte = "le tableau Juridique contient déjà des informations"
        self.assertNotContains(self.client.get(self.detail_url), alerte)

        cellule = ClotureExperimentaleCellule.objects.create(
            ligne=self._juridique().get(), colonne="juridique_fait", texte="Fait le 12/03")
        self.assertContains(self.client.get(self.detail_url), alerte)

        cellule.texte, cellule.couleur = "", "yellow"
        cellule.save()
        self.assertContains(self.client.get(self.detail_url), alerte)

        cellule.couleur = "none"
        cellule.save()
        self.assertNotContains(self.client.get(self.detail_url), alerte)

    def test_l_ancien_juridique_n_est_plus_utilise(self):
        ModuleJuridique.objects.create(cloture=self.cloture, client=self.beta)
        self._inscrire(juridique=True)
        self.client.post(self._url("cloture_add_juridique"))
        self.assertEqual(list(ModuleJuridique.objects.values_list("client", flat=True)), [self.beta.id])
        # Une ancienne fiche ne vaut pas inscription au nouveau Juridique
        self.cloture.clients.add(self.beta)
        donnees = {d["client"]: d["juridique"] for d in self.client.get(self.detail_url).context["clients_data"]}
        self.assertEqual(donnees, {self.alpha: True, self.beta: False})

    def test_retrait_du_juridique_supprime_ses_cellules_pas_le_suivi_cloture(self):
        self._inscrire(juridique=True)
        ClotureExperimentaleCellule.objects.create(ligne=self._juridique().get(), colonne="envoi_greffe")
        suivi = ClotureExperimentaleLigne.objects.create(cloture=self.cloture, client=self.alpha)
        ClotureExperimentaleCellule.objects.create(ligne=suivi, colonne="liasse")

        self.client.post(self._url("cloture_remove_juridique"))
        self.assertFalse(self._juridique().exists())
        self.assertEqual(list(ClotureExperimentaleCellule.objects.values_list("ligne", flat=True)), [suivi.id])

    def test_retrait_du_client_garde_sa_ligne_du_suivi_cloture(self):
        self._inscrire(juridique=True)
        suivi = ClotureExperimentaleLigne.objects.create(cloture=self.cloture, client=self.alpha)
        self.client.post(self._url("cloture_remove_client"))
        self.assertFalse(self._juridique().exists())
        self.assertTrue(ClotureExperimentaleLigne.objects.filter(pk=suivi.pk).exists())

    def test_inscription_visible_dans_le_tableau_juridique(self):
        self._inscrire(juridique=True)
        rows = self.client.get(reverse("suivi_juridique"), {"annee": 2026}).context["table_rows"]
        self.assertEqual([r["client"] for r in rows], ["Alpha"])

    def test_vue_globale_sans_juridique(self):
        self._inscrire()
        for modele in (ModuleRevision, ModuleDeclarations, ModuleMission):
            modele.objects.update(statut_general="termine")
        response = self.client.get(reverse("gestion_globale_cloture"), {"annee": 2026})
        ligne = response.context["data"][0]
        self.assertIsNone(ligne["juridique"])
        self.assertEqual(ligne["statut_global"], "termine")
        self.assertContains(response, "—")
