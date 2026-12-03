"""Phase 4.1b : page de gestion TVA CA3M au nouveau thème et cellule modifiable."""

import json
import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, User
from django.test import Client as Navigateur, TestCase
from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.cellule import analyser_montant_entier, CelluleRefusee, format_montant
from dossiers.models import (
    AuditLog, Client, SuiviComptable, TVAAnnee, TVAClientAnnee, TVADeclaration, TVAModule,
)
from dossiers.views.tva_gestion import dernier_mois_echu

AUJOURDHUI = date(2026, 12, 15)


def figer_la_date(test, jour=AUJOURDHUI):
    for cible in ("dossiers.views.tva_gestion.timezone.localdate",
                  "dossiers.statut_suivi.timezone.localdate"):
        patch = mock.patch(cible, return_value=jour)
        patch.start()
        test.addCleanup(patch.stop)


class BaseCA3M(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        cls.annee = TVAAnnee.objects.create(annee=2026)
        cls.module = TVAModule.objects.create(annee=cls.annee, type="CA3M")
        cls.module_ca3t = TVAModule.objects.create(annee=cls.annee, type="CA3T")

        def inscrire(nom, echeance=None, numero=None, archive=False, module=None):
            client = Client.objects.create(nom=nom, forme_juridique="SARL", numero=numero,
                                           jour_echeance_tva=echeance, archive=archive)
            return TVAClientAnnee.objects.create(client=client, annee=cls.annee,
                                                 module=module or cls.module)

        cls.alpha = inscrire("Alpha", echeance=19, numero=101)
        cls.beta = inscrire("beta", echeance=15, numero=102)
        cls.gamma = inscrire("Gamma", numero=103)
        cls.delta = inscrire("Delta", echeance=10, numero=104, archive=True)
        cls.epsilon = inscrire("Epsilon", echeance=12, module=cls.module_ca3t)

    def setUp(self):
        figer_la_date(self)
        self.client.force_login(self.staff)


# ----------------------------------------------------
#   PAGE DE GESTION
# ----------------------------------------------------

class PageGestionTests(BaseCA3M):
    def ouvrir(self, **params):
        reponse = self.client.get(reverse("tva_gestion_ca3m"), params)
        self.assertEqual(reponse.status_code, 200)
        return reponse

    def lignes(self, html):
        corps = html.split("<tbody>")[1].split("</tbody>")[0]
        return re.findall(r"<tr.*?</tr>", corps, re.S)

    def test_nouveau_theme(self):
        reponse = self.ouvrir()
        self.assertTemplateUsed(reponse, "layout/app.html")
        self.assertTemplateNotUsed(reponse, "base.html")
        html = reponse.content.decode()
        self.assertIn("Fiscal · Déclarations TVA · 2026", html)
        self.assertIn('<h1 class="page-title">TVA mensuelle (CA3M)</h1>', html)
        self.assertIn("js/cellule.js", html)
        self.assertNotIn("Total", html)
        self.assertNotIn("Réinitialiser", html)
        self.assertRegex(html, r'<form method="post" action="%s">\s*<input type="hidden" '
                               r'name="csrfmiddlewaretoken"' % reverse("tva_valider_ca3m", args=[self.annee.pk]))
        self.assertIn("Valider les télétransmissions", html)

    def test_ouvrir_n_ecrit_rien(self):
        avant = photo_de_la_base()
        self.ouvrir()
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(apres, avant)
        self.assertFalse(TVADeclaration.objects.exists())

    def test_clients_et_tri(self):
        lignes = self.lignes(self.ouvrir().content.decode())
        noms = [re.search(r'title="([^"]+)"', l.split('--left: 164px"')[1]).group(1) for l in lignes]
        # Échéance croissante (10, 15, 19), puis sans échéance ; Epsilon (CA3T) absent.
        self.assertEqual(noms, ["Delta", "beta", "Alpha", "Gamma"])

    def test_meme_echeance_ordre_alphabetique(self):
        Client.objects.filter(pk=self.beta.client_id).update(jour_echeance_tva=19)
        lignes = self.lignes(self.ouvrir().content.decode())
        self.assertIn("Alpha", lignes[1])
        self.assertIn("beta", lignes[2])

    def test_colonnes(self):
        html = self.ouvrir().content.decode()
        entete = re.search(r"<thead>.*?</thead>", html, re.S).group()
        self.assertEqual(len(re.findall(r"<th[ >]", entete)), 17)
        # Mois en cours (décembre 2026) mis en évidence, en-tête et cellules.
        self.assertEqual(re.findall(r'<th class="num is-current"[^>]*>([^<]+)<', entete), ["Déc."])
        for ligne in self.lignes(html):
            self.assertEqual(ligne.count("is-current"), 1)
            self.assertEqual(len(re.findall(r"<td[ >]", ligne)), 17)
            self.assertNotIn("None", ligne)
        # Colonnes fixes : largeur imposée, dernière marquée.
        self.assertIn('class="col-fixe col-fixe-fin center" style="--w: 90px; --left: 394px"', entete)

    def test_annee_passee_sans_mois_en_cours(self):
        ancienne = TVAAnnee.objects.create(annee=2025)
        html = self.ouvrir(annee=ancienne.pk).content.decode()
        self.assertNotIn("is-current", html)
        self.assertIn("Fiscal · Déclarations TVA · 2025", html)

    def test_statut_du_suivi_comptable_en_premiere_colonne(self):
        SuiviComptable.objects.create(client=self.alpha.client, annee=2026, statut="termine",
                                      statut_mois=date(2026, 12, 1))
        SuiviComptable.objects.create(client=self.beta.client, annee=2026, statut="en_cours",
                                      statut_mois=date(2026, 11, 1))
        lignes = self.lignes(self.ouvrir().content.decode())
        premiere = [re.search(r"<td[^>]*>(.*?)</td>", l, re.S).group(1) for l in lignes]
        self.assertIn('class="status is-todo"', premiere[0])   # Delta, sans suivi
        self.assertIn('class="status is-todo"', premiere[1])   # beta, posé le mois dernier
        self.assertIn('class="status is-done"', premiere[2])   # Alpha
        self.assertIn('title="Suivi comptable : Terminé"', premiere[2])

    def test_cellules(self):
        TVADeclaration.objects.create(
            tva_client_annee=self.alpha, responsable_declaration="JB",
            tva_janvier=Decimal("1240"), statut_janvier="VERT_FONCE", user_janvier="MD",
            tva_fevrier=Decimal("1240.50"), statut_fevrier="NONE",
            statut_mars="ROUGE",
        )
        ligne = [l for l in self.lignes(self.ouvrir().content.decode()) if "Alpha" in l][0]
        cellules = re.findall(r'<td class="cell-edit.*?</td>', ligne, re.S)
        self.assertEqual(len(cellules), 12)
        janvier, fevrier, mars = cellules[:3]
        self.assertIn('data-colonne="janvier"', janvier)
        self.assertIn('data-valeur="1240"', janvier)
        self.assertIn("<span data-cell-texte>1 240</span>", janvier)
        self.assertIn('class="dot cell-dot accepte"', janvier)
        self.assertIn('aria-label="Statut de janvier : Accepté"', janvier)
        self.assertIn(">MD</span>", janvier)
        # Ancien montant à centimes : affiché tel quel ; NONE s'affiche « À faire ».
        self.assertIn("<span data-cell-texte>1 240,50</span>", fevrier)
        self.assertIn('data-valeur="1240.50"', fevrier)
        self.assertIn('data-valeur="BLANC"', fevrier)
        self.assertIn('title="À faire"', fevrier)
        self.assertIn('title="Rejeté"', mars)
        self.assertIn(">JB</td>", ligne)

    def test_client_archive(self):
        TVADeclaration.objects.create(tva_client_annee=self.delta, tva_mars=Decimal("50"))
        ligne = [l for l in self.lignes(self.ouvrir().content.decode()) if "Delta" in l][0]
        self.assertIn('class="is-archived"', ligne)
        self.assertIn('<span class="badge neutral">Archivé</span>', ligne)
        self.assertNotIn("data-cell", ligne)
        self.assertNotIn("tabindex", ligne)
        self.assertNotIn(reverse("tva_saisie_ca3m", args=[self.delta.pk]), ligne)
        self.assertIn(">50</span>", ligne)

    def test_nom_mene_a_la_saisie(self):
        html = self.ouvrir().content.decode()
        self.assertIn(f'<a href="{reverse("tva_saisie_ca3m", args=[self.alpha.pk])}">Alpha</a>', html)

    def test_legende_et_palette(self):
        html = self.ouvrir().content.decode()
        pied = html.split('class="card-foot"')[1].split("</section>")[0]
        for libelle in ("À faire", "À envoyer client", "Envoyé client", "Télétransmis",
                        "Accepté", "Rejeté", "Non concerné"):
            self.assertIn(libelle, pied)
        palette = html.split('id="palette-tva" hidden>')[1].split("</div>")[0]
        self.assertEqual(re.findall(r'data-valeur="(\w+)"', palette),
                         ["BLANC", "ORANGE", "JAUNE", "VERT_CLAIR", "VERT_FONCE", "ROUGE", "NA"])
        self.assertNotIn("Blanc", html)

    def test_indicateurs(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, statut_novembre="VERT_FONCE")
        TVADeclaration.objects.create(tva_client_annee=self.beta, statut_novembre="ORANGE")
        # Gamma : pas de déclaration → à faire. Delta : archivé → exclu.
        TVADeclaration.objects.create(tva_client_annee=self.delta, statut_novembre="JAUNE")
        reponse = self.ouvrir()
        self.assertEqual(reponse.context["indicateurs"], {
            "clients": 3, "mois": "novembre", "acceptees": 1, "attente_client": 1, "a_faire": 1})
        self.assertContains(reponse, "Acceptées · Novembre")

        TVADeclaration.objects.filter(tva_client_annee=self.alpha).update(statut_novembre="NONE")
        TVADeclaration.objects.filter(tva_client_annee=self.beta).update(statut_novembre="VERT_CLAIR")
        indicateurs = self.ouvrir().context["indicateurs"]
        # NONE compte « à faire » ; Télétransmis n'est dans aucun des trois.
        self.assertEqual((indicateurs["acceptees"], indicateurs["attente_client"],
                          indicateurs["a_faire"]), (0, 0, 2))

    def test_dernier_mois_echu(self):
        self.assertEqual(dernier_mois_echu(2025, AUJOURDHUI), 12)
        self.assertEqual(dernier_mois_echu(2026, AUJOURDHUI), 11)
        self.assertIsNone(dernier_mois_echu(2026, date(2026, 1, 20)))
        self.assertIsNone(dernier_mois_echu(2027, AUJOURDHUI))

    def test_sans_mois_echu(self):
        future = TVAAnnee.objects.create(annee=2027)
        reponse = self.ouvrir(annee=future.pk)
        self.assertNotIn("mois", reponse.context["indicateurs"])
        self.assertContains(reponse, "Aucun mois échu")

    def test_sans_annee_tva(self):
        TVAAnnee.objects.all().delete()
        self.assertContains(self.ouvrir(), "Aucune année de TVA")

    def test_filtre_en_direct(self):
        html = self.ouvrir().content.decode()
        self.assertIn('data-filtre-lignes="tableau-ca3m"', html)
        self.assertIn('<tr data-recherche="Alpha 101">', html)
        self.assertIn("js/filtres.js", html)


# ----------------------------------------------------
#   CELLULE MODIFIABLE (tva_ca3m_cellule)
# ----------------------------------------------------

class CelluleTests(BaseCA3M):
    url = reverse("tva_ca3m_cellule")

    def poster(self, donnees, navigateur=None):
        return (navigateur or self.client).post(
            self.url, json.dumps(donnees), content_type="application/json")

    def montant(self, valeur, avant="", mois="janvier", tca=None):
        return self.poster({"ligne": (tca or self.alpha).pk, "colonne": mois,
                            "champ": "montant", "valeur": valeur, "avant": avant})

    def statut(self, valeur, avant="BLANC", mois="janvier", tca=None):
        return self.poster({"ligne": (tca or self.alpha).pk, "colonne": mois,
                            "champ": "statut", "valeur": valeur, "avant": avant})

    def declaration(self):
        return TVADeclaration.objects.get(tva_client_annee=self.alpha)

    # --- création, utilisateur, audit ---

    def test_premiere_saisie_cree_la_declaration(self):
        self.assertFalse(TVADeclaration.objects.exists())
        reponse = self.montant("1 240")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"ok": True, "valeur": "1240", "affichage": "1 240",
                                          "initiales": "MD"})
        decl = self.declaration()
        self.assertEqual((decl.tva_janvier, decl.user_janvier), (Decimal("1240"), "MD"))
        # Deuxième saisie : toujours une seule déclaration.
        self.montant("1 300", avant="1240", mois="janvier")
        self.statut("VERT_FONCE", mois="fevrier")
        self.assertEqual(TVADeclaration.objects.count(), 1)

    def test_statut(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha)  # statuts « NONE »
        reponse = self.statut("VERT_FONCE", avant="BLANC")
        self.assertEqual(reponse.json(), {"ok": True, "valeur": "VERT_FONCE", "classe": "accepte",
                                          "libelle": "Accepté", "initiales": "MD"})
        decl = self.declaration()
        self.assertEqual((decl.statut_janvier, decl.user_janvier), ("VERT_FONCE", "MD"))
        self.assertEqual(self.statut("ROUGE", avant="VERT_FONCE").json()["libelle"], "Rejeté")

    def test_initiales_comme_la_barre_du_haut(self):
        sans_nom = User.objects.create_user("jbertrand", password="x", is_staff=True)
        self.client.force_login(sans_nom)
        self.montant("5")
        self.assertEqual(self.declaration().user_janvier, "JB")

    def test_n_ecrit_que_la_cellule(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_fevrier=7,
                                      statut_fevrier="JAUNE", user_fevrier="ZZ")
        self.montant("12", mois="mars")
        decl = self.declaration()
        self.assertEqual((decl.tva_fevrier, decl.statut_fevrier, decl.user_fevrier),
                         (Decimal("7"), "JAUNE", "ZZ"))
        self.assertEqual((decl.tva_mars, decl.user_mars), (Decimal("12"), "MD"))

    def test_ligne_d_audit(self):
        self.montant("1 240")
        ligne = AuditLog.objects.filter(app="dossiers").get()
        self.assertEqual(ligne.action, "TVA CA3M 2026, janvier, montant : (vide) → 1 240")
        self.assertEqual((ligne.client, ligne.user), (self.alpha.client, self.staff))
        self.assertEqual(ligne.metadata["ancienne"], None)
        self.assertEqual(ligne.metadata["nouvelle"], "1240")
        self.assertEqual(ligne.metadata["champ"], "tva_janvier")

        self.statut("JAUNE")
        ligne = AuditLog.objects.filter(app="dossiers").latest("pk")
        self.assertEqual(ligne.action, "TVA CA3M 2026, janvier, statut : À faire → Envoyé client")
        self.assertEqual((ligne.metadata["ancienne"], ligne.metadata["nouvelle"]), ("NONE", "JAUNE"))

    def test_valeur_inchangee_rien_n_est_ecrit(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_janvier=10)
        reponse = self.montant("10", avant="10")
        self.assertTrue(reponse.json()["ok"])
        self.assertFalse(AuditLog.objects.filter(app="dossiers").exists())
        self.assertIsNone(self.declaration().user_janvier)
        # Aucune ligne créée pour une valeur vide inchangée.
        self.montant("", tca=self.beta)
        self.assertFalse(TVADeclaration.objects.filter(tva_client_annee=self.beta).exists())

    # --- format des montants ---

    def test_montants_acceptes(self):
        for saisie, attendu in (("1240", "1240"), ("1 240", "1240"), ("1 240", "1240"),
                                ("1 240 €", "1240"), (" -350 ", "-350"), ("0", "0")):
            with self.subTest(saisie=saisie):
                TVADeclaration.objects.all().delete()
                reponse = self.montant(saisie)
                self.assertEqual(reponse.json()["valeur"], attendu)
                self.assertEqual(self.declaration().tva_janvier, Decimal(attendu))

    def test_montant_vide_efface(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_janvier=10)
        reponse = self.montant("", avant="10")
        self.assertEqual(reponse.json()["affichage"], "")
        self.assertIsNone(self.declaration().tva_janvier)

    def test_montants_refuses(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_janvier=10)
        for saisie in ("1 240,50", "1240.5", "12,00", "1.240"):
            with self.subTest(saisie=saisie):
                reponse = self.montant(saisie, avant="10")
                self.assertEqual(reponse.status_code, 400)
                self.assertIn("Montant en euros entiers", reponse.json()["erreur"])
        for saisie in ("abc", "1e3", "12a", "--5", "999999999"):
            with self.subTest(saisie=saisie):
                reponse = self.montant(saisie, avant="10")
                self.assertEqual(reponse.status_code, 400)
                self.assertFalse(reponse.json()["ok"])
        self.assertEqual(self.declaration().tva_janvier, Decimal("10"))
        self.assertFalse(AuditLog.objects.filter(app="dossiers").exists())

    def test_analyse_sans_arrondi(self):
        with self.assertRaises(CelluleRefusee):
            analyser_montant_entier("1240,99")
        self.assertIsNone(analyser_montant_entier("  "))
        self.assertEqual(format_montant(Decimal("1234567")), "1 234 567")
        self.assertEqual(format_montant(Decimal("-350")), "-350")

    # --- conflit ---

    def test_conflit_montant(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_janvier=100)
        reponse = self.montant("200", avant="90")
        self.assertEqual(reponse.status_code, 409)
        self.assertIn("modifiée par quelqu'un d'autre", reponse.json()["erreur"])
        self.assertEqual(self.declaration().tva_janvier, Decimal("100"))
        # La page affichait « vide », un collègue a saisi entre-temps.
        self.assertEqual(self.montant("5", avant="", tca=self.alpha).status_code, 409)

    def test_conflit_statut(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, statut_janvier="VERT_CLAIR")
        reponse = self.statut("ROUGE", avant="BLANC")
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(self.declaration().statut_janvier, "VERT_CLAIR")

    def test_deux_onglets(self):
        # Onglet 1 et 2 affichent « vide » ; l'onglet 1 enregistre, l'onglet 2 est refusé.
        self.assertEqual(self.montant("100", avant="").status_code, 200)
        self.assertEqual(self.montant("200", avant="").status_code, 409)
        self.assertEqual(self.declaration().tva_janvier, Decimal("100"))

    # --- refus ---

    def assert_refus(self, reponse, code, message=None):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        if message:
            self.assertIn(message, reponse.json()["erreur"])
        self.assertFalse(TVADeclaration.objects.exists())
        self.assertFalse(AuditLog.objects.filter(app="dossiers").exists())

    def test_client_archive(self):
        self.assert_refus(self.montant("5", tca=self.delta), 403, "Client archivé")
        self.assert_refus(self.statut("ROUGE", tca=self.delta), 403, "Client archivé")

    def test_pas_inscrit_au_ca3m(self):
        self.assert_refus(self.montant("5", tca=self.epsilon), 400, "pas inscrit à la TVA mensuelle")

    def test_ligne_mois_champ_statut_inconnus(self):
        self.assert_refus(self.poster({"ligne": 99999, "colonne": "janvier", "champ": "montant",
                                       "valeur": "1", "avant": ""}), 404)
        self.assert_refus(self.montant("5", mois="treizieme"), 400, "Mois inconnu")
        self.assert_refus(self.poster({"ligne": self.alpha.pk, "colonne": "janvier",
                                       "champ": "user", "valeur": "XX", "avant": ""}), 400)
        self.assert_refus(self.statut("VERT"), 400, "Statut inconnu")
        self.assert_refus(self.statut("NONE"), 400, "Statut inconnu")
        self.assert_refus(self.poster({"ligne": "abc"}), 400)
        self.assert_refus(self.poster({"ligne": self.alpha.pk, "colonne": "janvier",
                                       "champ": "montant", "valeur": ["1"], "avant": ""}), 400)

    def test_json_illisible(self):
        reponse = self.client.post(self.url, "pas du json", content_type="application/json")
        self.assert_refus(reponse, 400, "Requête illisible")

    def test_reserve_au_cabinet(self):
        client_user = User.objects.create_user("alpha", password="x")
        client_user.groups.add(Group.objects.create(name="Client"))
        partenaire = User.objects.create_user("partenaire", password="x")
        partenaire.groups.add(Group.objects.create(name="Partenaire"))
        for user in (client_user, partenaire):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                reponse = self.montant("5")
                self.assertNotEqual(reponse.status_code, 200)
        self.client.logout()
        self.assertEqual(self.montant("5").status_code, 302)
        self.assertFalse(TVADeclaration.objects.exists())

    def test_get_refuse_et_rien_ecrit(self):
        avant = photo_de_la_base()
        self.assertEqual(self.client.get(self.url).status_code, 405)
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(apres, avant)

    def test_csrf_obligatoire(self):
        navigateur = Navigateur(enforce_csrf_checks=True)
        navigateur.force_login(self.staff)
        reponse = navigateur.post(self.url, json.dumps({
            "ligne": self.alpha.pk, "colonne": "janvier", "champ": "montant",
            "valeur": "5", "avant": ""}), content_type="application/json")
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(TVADeclaration.objects.exists())

    def test_csrf_par_en_tete_comme_le_script(self):
        navigateur = Navigateur(enforce_csrf_checks=True)
        navigateur.force_login(self.staff)
        page = navigateur.get(reverse("tva_gestion_ca3m")).content.decode()
        jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
        reponse = navigateur.post(self.url, json.dumps({
            "ligne": self.alpha.pk, "colonne": "janvier", "champ": "montant",
            "valeur": "5", "avant": ""}), content_type="application/json",
            headers={"X-CSRFToken": jeton})
        self.assertEqual(reponse.status_code, 200)


# ----------------------------------------------------
#   SAISIE CA3M : « Rejeté » dans la liste
# ----------------------------------------------------

class SaisieTests(BaseCA3M):
    def test_liste_des_statuts(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, statut_mars="ROUGE")
        html = self.client.get(reverse("tva_saisie_ca3m", args=[self.alpha.pk])).content.decode()
        mars = html.split('name="statut_mars"')[1].split("</select>")[0]
        self.assertIn('<option value="ROUGE" selected>Rejeté</option>', mars)
        self.assertIn('<option value="BLANC">À faire</option>', mars)
        self.assertEqual(len(re.findall("<option", mars)), 7)

    def test_rejete_conserve_a_l_enregistrement(self):
        url = reverse("tva_saisie_ca3m", args=[self.alpha.pk])
        self.client.post(url, {"statut_mars": "ROUGE", "tva_mars": "1 240"})
        decl = TVADeclaration.objects.get()
        self.assertEqual((decl.statut_mars, decl.tva_mars), ("ROUGE", Decimal("1240")))
