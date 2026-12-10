import json
from datetime import date
from pathlib import Path

from django.apps import apps
from django.contrib.auth.models import User
from django.test import Client as DjangoClient, TestCase
from django.urls import NoReverseMatch, reverse

from dossiers.models import Client
from .models import (
    ClotureAnnee,
    ClotureExperimentaleCellule,
    ClotureExperimentaleLigne,
)
from .views import COLONNES_CLOTURE, COLONNES_JURIDIQUE, _statut

EXPERIMENTAL_COLUMNS = [(c.cle, c.libelle) for c in COLONNES_CLOTURE]
JURIDIQUE_COLUMNS = [(c.cle, c.libelle) for c in COLONNES_JURIDIQUE]
_experimental_status = _statut
# Script de la page des trois tableaux (phase 4.5a : sorti du gabarit)
SCRIPT_TABLEAU = (Path(__file__).resolve().parent.parent / "dossiers" / "static" / "js"
                  / "suivi_cloture.js").read_text(encoding="utf-8")


def lignes(reponse):
    """Les lignes envoyées à Tabulator (json_script « donnees-cloture »)."""
    return reponse.context["donnees"]["lignes"]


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
        (row,) = lignes(response)
        self.assertEqual((row["version"], row["statut_code"]), (0, "non_commence"))
        self.assertEqual(set(row["colors"].values()), {"none"})
        self.assertFalse(ClotureExperimentaleLigne.objects.exists())
        self.assertFalse(ClotureExperimentaleCellule.objects.exists())

    def test_renomme_en_suivi_cloture(self):
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertContains(response, '<h1 class="page-title">Suivi Clôture</h1>', html=False)
        self.assertContains(response, '<span class="nav-label">Suivi Clôture</span>')
        for texte in ("xpérimental", "Espace de test", ">Prêt<"):
            self.assertNotContains(response, texte)
        line = ClotureExperimentaleLigne(cloture=self.cloture, client=self.included_client)
        self.assertEqual(str(line), f"Suivi Clôture — {self.included_client} (2026)")

    def test_texte_saisi_jamais_interprete_comme_html(self):
        """Faille corrigée en phase 2c : un texte de cellule contenant du code
        s'exécutait dans le navigateur des collègues (formatteur renvoyant une
        chaîne, insérée comme HTML par Tabulator)."""
        pieges = {
            "pre_revision": "<script>alert('cellule')</script>",
            "relance_pieces": '<img src=x onerror="alert(1)">',
        }
        version = 0
        for colonne, texte in pieges.items():
            reponse = self._save(column=colonne, text=texte, version=version)
            self.assertEqual(reponse.status_code, 200)
            version = reponse.json()["version"]

        # Enregistré tel quel
        self.assertEqual(
            dict(ClotureExperimentaleCellule.objects.values_list("colonne", "texte")), pieges)

        page = self.client.get(self.page_url, {"annee": 2026})
        ligne = lignes(page)[0]
        self.assertEqual({k: ligne[k] for k in pieges}, pieges)
        html = page.content.decode()
        # Au rechargement, les données arrivent échappées (json_script)…
        for texte in pieges.values():
            self.assertNotIn(texte, html)
        inferieur = "\\" + "u003C"  # « < » échappé par json_script
        self.assertIn(inferieur + "script" + "\\" + "u003Ealert(", html)
        self.assertIn(inferieur + "img src=x onerror=", html)
        # …et chaque formatteur renvoie un élément rempli par textContent,
        # jamais une chaîne (que Tabulator insérerait comme HTML). Le collé
        # et la mise à jour après un conflit passent par ces mêmes formatteurs.
        self.assertIn('src="/static/js/suivi_cloture.js"', html)
        self.assertIn("span.textContent = valeur == null", SCRIPT_TABLEAU)
        self.assertIn("nom.textContent = data.client;", SCRIPT_TABLEAU)
        self.assertNotIn("return cell.getValue()", SCRIPT_TABLEAU)
        self.assertEqual(SCRIPT_TABLEAU.count("return texteSeul("), 2)  # identité, suivi
        for interdit in ("innerHTML", "insertAdjacentHTML", "outerHTML", "document.write"):
            self.assertNotIn(interdit, SCRIPT_TABLEAU)
            self.assertNotIn(interdit, html.split('id="donnees-cloture"')[0].split("<main")[1])

    def test_ligne_d_un_client_retire_non_affichee_puis_revenue(self):
        """4.5a : seuls les clients de l'année sont affichés ; la ligne d'un
        client retiré reste en base et revient s'il est réinscrit."""
        self.assertEqual(self._save().status_code, 200)
        self.cloture.clients.clear()
        response = self.client.get(self.page_url, {"annee": 2026})
        self.assertEqual(lignes(response), [])
        self.assertEqual(ClotureExperimentaleCellule.objects.get().texte, "À contrôler")
        self.cloture.clients.add(self.included_client)
        (ligne,) = lignes(self.client.get(self.page_url, {"annee": 2026}))
        self.assertEqual((ligne["client"], ligne["pre_revision"]), ("Alpha", "À contrôler"))

    def test_page_subscribes_to_tabulator_edit_and_selection_events(self):
        # Tabulator 6 : abonnements par table.on(), jamais en options
        self.assertIn('table.on("cellEdited"', SCRIPT_TABLEAU)
        self.assertIn('table.on("dataFiltered"', SCRIPT_TABLEAU)
        self.assertNotIn("cellEdited:", SCRIPT_TABLEAU)

    def test_palette_sur_la_plage_selectionnee(self):
        self.assertIn('editTriggerEvent: "dblclick"', SCRIPT_TABLEAU)
        self.assertIn("selectableRange: true", SCRIPT_TABLEAU)
        self.assertIn("table.getRanges()", SCRIPT_TABLEAU)
        page = self.client.get(self.page_url, {"annee": 2026})
        # 7 carrés, sans libellé, nom au survol
        self.assertEqual(page.content.decode().count('class="palette-swatch'), 7)
        self.assertContains(page, 'data-couleur="dark_green" title="Vert foncé"')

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
        self.assertEqual(lignes(response)[0]["pre_revision"], "Texte conservé")
        self.assertEqual(lignes(response)[0]["colors"]["pre_revision"], "red")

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
        row = lignes(response)[0]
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
        self.assertEqual([r["client"] for r in lignes(cloture)], ["Alpha", "Beta"])
        self.assertIn("pre_revision", lignes(cloture)[0])

        juridique = self.client.get(self.juridique_url, {"annee": 2026})
        self.assertEqual(juridique.status_code, 200)
        # Seuls les clients inscrits au juridique
        (ligne,) = lignes(juridique)
        self.assertEqual(ligne["client"], "Alpha")
        self.assertEqual(set(ligne["colors"]), {cle for cle, _ in JURIDIQUE_COLUMNS})
        self.assertNotIn("pre_revision", ligne)
        self.assertEqual(juridique.context["donnees"]["tableau"], "juridique")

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

        affichage = lignes(self.client.get(self.juridique_url, {"annee": 2026}))[0]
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

        rows = lignes(self.client.get(self.cloture_url, {"annee": 2026}))
        alpha = rows[0]
        self.assertEqual((alpha["liasse"], alpha["colors"]["liasse"], alpha["version"]), ("Envoyée", "gray", 3))
        self.assertEqual(lignes(self.client.get(self.juridique_url, {"annee": 2026})), [])

    def _archiver_alpha_en_2026(self):
        Client.objects.filter(pk=self.alpha.pk).update(archive=True, date_archivage=date(2026, 3, 15))

    def _clients_affiches(self, url, annee):
        # Tableau principal et tableau des clients archivés (4.5b).
        donnees = self.client.get(url, {"annee": annee}).context["donnees"]
        return {row["client"]: row["archive"] for row in donnees["lignes"] + donnees["archives"]}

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


class AnciennesPagesTests(TestCase):
    """Push 2 de la phase 2c : seuls le Suivi Clôture et le Juridique restent."""

    ANCIENNES_ADRESSES = (
        "/cloture/revisions/", "/cloture/revision/1/",
        "/cloture/plaquettes-liasse/", "/cloture/plaquettes-liasse/1/",
        "/cloture/ca12/", "/cloture/ca12/1/",
        "/cloture/isci/", "/cloture/isci/1/",
        "/cloture/declarations/", "/cloture/declarations/1/",
        "/cloture/mission/", "/cloture/mission/1/",
        "/cloture/juridique/1/",
        "/cloture/global/",
    )
    ANCIENS_NOMS = (
        "gestion_revisions", "revision_detail", "gestion_plaquettes_liasse",
        "plaquettes_liasse_detail", "gestion_ca12", "ca12_detail", "gestion_isci", "isci_detail",
        "gestion_declarations", "declarations_detail", "gestion_mission", "mission_detail",
        "gestion_juridique", "juridique_detail", "gestion_globale_cloture",
    )

    def setUp(self):
        self.client.force_login(User.objects.create_user("cabinet", is_staff=True))
        ClotureAnnee.objects.create(annee=2026)

    def test_menu_suivi_cloture_juridique_ecf(self):
        page = self.client.get(reverse("cloture_home"))
        self.assertContains(page, f'href="{reverse("tableau_experimental_cloture")}?annee=2026"')
        self.assertContains(page, f'href="{reverse("suivi_juridique")}?annee=2026"')
        self.assertContains(page, f'href="{reverse("suivi_ecf")}?annee=2026"')
        # « Inscriptions clôture » mène à la page unique des années
        self.assertContains(page, f'href="{reverse("cloture_home")}"')
        self.assertNotContains(page, f'href="{reverse("cloture_create")}"')

    def test_anciennes_adresses_supprimees(self):
        for chemin in self.ANCIENNES_ADRESSES:
            with self.subTest(chemin=chemin):
                self.assertEqual(self.client.get(chemin).status_code, 404)
        for nom in self.ANCIENS_NOMS:
            with self.subTest(nom=nom), self.assertRaises(NoReverseMatch):
                reverse(nom)

    def test_ancienne_adresse_du_juridique_redirige(self):
        reponse = self.client.get("/cloture/juridique/", {"annee": 2026})
        self.assertRedirects(reponse, f'{reverse("suivi_juridique")}?annee=2026')


def lignes_des_anciens_modules():
    """Nombre de lignes des modèles de clôture autres que ceux conservés."""
    gardes = {ClotureAnnee, ClotureExperimentaleLigne, ClotureExperimentaleCellule}
    return sum(
        modele.objects.count()
        for modele in apps.get_app_config("cloture").get_models()
        if modele not in gardes
    )


class InscriptionClotureJuridiqueTests(TestCase):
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

    def _juridique(self, client=None):
        """Inscrit au juridique = une ligne du tableau Juridique existe."""
        return ClotureExperimentaleLigne.objects.filter(
            cloture=self.cloture, client=client or self.alpha, tableau="juridique")

    def test_ajout_sans_juridique(self):
        self.assertRedirects(self._inscrire(), self.detail_url)
        self.assertIn(self.alpha, self.cloture.clients.all())
        self.assertFalse(self._juridique().exists())
        # Plus aucune ancienne fiche créée ; la ligne du Suivi Clôture attend
        # la première saisie
        self.assertEqual(lignes_des_anciens_modules(), 0)
        self.assertFalse(ClotureExperimentaleLigne.objects.exists())

    def test_ajout_avec_juridique(self):
        self._inscrire(juridique=True)
        self.assertEqual(self._juridique().count(), 1)
        self.assertEqual(lignes_des_anciens_modules(), 0)

    def test_juridique_ignore_sans_cloture(self):
        self.client.post(self.add_url, {"juridique": [self.alpha.id]})
        self.assertNotIn(self.alpha, self.cloture.clients.all())
        self.assertFalse(self._juridique().exists())

    def test_page_ajout_ne_propose_pas_les_clients_inscrits(self):
        self._inscrire()
        response = self.client.get(self.add_url)
        self.assertEqual([l["client"] for l in response.context["lignes"]], [self.beta])

        # Un envoi forcé pour un client déjà inscrit n'ajoute rien
        self._inscrire(juridique=True)
        self.assertFalse(self._juridique().exists())

    def test_ajout_puis_retrait_du_juridique(self):
        self._inscrire()
        self.assertRedirects(self.client.post(self._url("cloture_add_juridique")), self.detail_url)
        self.client.post(self._url("cloture_add_juridique"))
        self.assertEqual(self._juridique().count(), 1)

        self.assertRedirects(self.client.post(self._url("cloture_remove_juridique")), self.detail_url)
        self.assertFalse(self._juridique().exists())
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

    def test_retraits_refuses_sans_jeton_csrf(self):
        self._inscrire(juridique=True)
        navigateur = DjangoClient(enforce_csrf_checks=True)
        navigateur.force_login(self.user)
        for name in ("cloture_remove_juridique", "cloture_remove_client"):
            self.assertEqual(navigateur.post(self._url(name)).status_code, 403, name)
        self.assertEqual(self._juridique().count(), 1)

    def test_confirmation_signale_une_ligne_renseignee(self):
        self._inscrire(juridique=True)
        alerte = "sa ligne contient des données"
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
        self.assertNotIn(self.alpha, self.cloture.clients.all())
        self.assertFalse(self._juridique().exists())
        self.assertTrue(ClotureExperimentaleLigne.objects.filter(pk=suivi.pk).exists())

    def test_inscription_visible_dans_le_tableau_juridique(self):
        self._inscrire(juridique=True)
        rows = lignes(self.client.get(reverse("suivi_juridique"), {"annee": 2026}))
        self.assertEqual([r["client"] for r in rows], ["Alpha"])


class LibellesColonnesTests(TestCase):
    def test_lab_maintien(self):
        # Libellé corrigé (phase 3) ; la clé, enregistrée dans les cellules, ne change pas.
        self.assertIn(("lab_maintien", "LAB/Maintien"), EXPERIMENTAL_COLUMNS)
