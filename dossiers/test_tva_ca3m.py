"""Page de gestion TVA CA3M et cellule modifiable.

Phase 4.1b : page au nouveau thème, cellule montant et pastille.
Phase 4.2a : point d'entrée commun de la TVA (tva_cellule), responsable
modifiable (cellule texte), nom du client vers la fiche client, page de
détail CA3M supprimée.
"""

import json
import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, User
from django.test import Client as Navigateur, TestCase
from django.urls import NoReverseMatch, reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.cellule import analyser_montant_entier, CelluleRefusee, format_montant
from dossiers.models import (
    AuditLog, Client, SuiviComptable, TVAAnnee, TVAClientAnnee, TVADeclaration, TVAModule,
)
from dossiers.views.tva_gestion import dernier_mois_echu

AUJOURDHUI = date(2026, 12, 15)


def sans_indicateurs(reponse):
    """Réponse JSON d'une cellule sans les indicateurs de la page (vérifiés
    dans dossiers/test_indicateurs_immediats.py)."""
    donnees = reponse.json()
    donnees.pop("indicateurs", None)
    return donnees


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

    def lignes(self, html, tableau=1):
        """Lignes du tableau principal (1) ou des clients archivés (2, 4.5b)."""
        corps = html.split("<tbody>")[tableau].split("</tbody>")[0]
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
        # Échéance croissante (15, 19), puis sans échéance ; Epsilon (CA3T) absent ;
        # Delta (archivé) dans le tableau des archivés (4.5b).
        self.assertEqual(noms, ["beta", "Alpha", "Gamma"])

    def test_meme_echeance_ordre_alphabetique(self):
        Client.objects.filter(pk=self.beta.client_id).update(jour_echeance_tva=19)
        lignes = self.lignes(self.ouvrir().content.decode())
        self.assertIn("Alpha", lignes[0])
        self.assertIn("beta", lignes[1])

    def test_colonnes(self):
        html = self.ouvrir().content.decode()
        entete = re.search(r"<thead>.*?</thead>", html, re.S).group()
        self.assertEqual(len(re.findall(r"<th[ >]", entete)), 17)
        # Mois en cours (décembre 2026) mis en évidence, en-tête et cellules.
        self.assertEqual(re.findall(r'<th class="num is-current"[^>]*><button type="button" class="th-tri">([^<]+)<', entete), ["Déc."])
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
        Client.objects.filter(pk__in=[self.alpha.client_id, self.beta.client_id, self.delta.client_id]) \
            .update(module_saisie=True)
        html = self.ouvrir().content.decode()
        premiere = [re.search(r"<td[^>]*>(.*?)</td>", l, re.S).group(1) for l in self.lignes(html)]
        self.assertIn('class="suivi-doc is-todo"', premiere[0])   # beta, posé le mois dernier
        self.assertIn('class="suivi-doc is-done"', premiere[1])   # Alpha
        self.assertIn('title="Suivi comptable : Terminé — ouvrir"', premiere[1])
        self.assertIn('class="status-absent"', premiere[2])    # Gamma, sans saisie comptable
        archive = re.search(r"<td[^>]*>(.*?)</td>", self.lignes(html, 2)[0], re.S).group(1)
        self.assertIn('class="suivi-doc is-todo"', archive)        # Delta, sans suivi, sans lien
        self.assertNotIn("<a ", archive)

    def test_cellules(self):
        TVADeclaration.objects.create(
            tva_client_annee=self.alpha, responsable_declaration="JB",
            tva_janvier=Decimal("1240"), statut_janvier="VERT_FONCE", user_janvier="MD",
            tva_fevrier=Decimal("1240.50"), statut_fevrier="NONE",
            statut_mars="ROUGE",
        )
        ligne = [l for l in self.lignes(self.ouvrir().content.decode()) if "Alpha" in l][0]
        cellules = re.findall(r'<td (?:data-tri="[^"]*" )?class="cell-edit.*?</td>', ligne, re.S)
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
        self.assertIn("<span data-cell-texte>JB</span>", ligne)

    def test_responsable_modifiable(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, responsable_declaration="JB")
        lignes = self.lignes(self.ouvrir().content.decode())
        alpha = [l for l in lignes if "Alpha" in l][0]
        resp = re.search(r'<td class="col-fixe cell-edit is-texte"[^>]*>.*?</td>', alpha, re.S).group()
        self.assertIn('style="--w: 56px; --left: 44px"', resp)
        self.assertIn(f'data-url="{reverse("tva_cellule")}"', resp)
        self.assertIn(f'data-ligne="{self.alpha.pk}"', resp)
        self.assertIn('data-colonne="responsable"', resp)
        self.assertIn('data-cell-texte-zone data-valeur="JB"', resp)
        self.assertIn('title="JB"', resp)
        self.assertIn('tabindex="0"', resp)
        # Sans responsable : l'indication au survol.
        gamma = [l for l in lignes if "Gamma" in l][0]
        self.assertIn('title="Responsable de la déclaration : double-clic ou Entrée pour modifier"',
                      gamma)

    def test_client_archive(self):
        TVADeclaration.objects.create(tva_client_annee=self.delta, tva_mars=Decimal("50"),
                                      responsable_declaration="ZZ")
        html = self.ouvrir().content.decode()
        self.assertFalse([l for l in self.lignes(html) if "Delta" in l])
        ligne = [l for l in self.lignes(html, 2) if "Delta" in l][0]
        self.assertIn('class="is-archived"', ligne)
        self.assertNotIn("Archivé</span>", ligne)   # le titre du tableau le dit (4.5b)
        self.assertNotIn("data-cell", ligne)
        self.assertNotIn("tabindex", ligne)
        self.assertNotIn("<a ", ligne)
        self.assertNotIn(reverse("fiche_client", args=[self.delta.client_id]), ligne)
        self.assertIn(">50</span>", ligne)
        self.assertIn('title="ZZ">ZZ</td>', ligne)

    def test_nom_mene_a_la_fiche_client(self):
        html = self.ouvrir().content.decode()
        self.assertIn(
            f'<a href="{reverse("fiche_client", args=[self.alpha.client_id])}">Alpha</a>', html)

    def test_page_de_detail_supprimee(self):
        with self.assertRaises(NoReverseMatch):
            reverse("tva_saisie_ca3m", args=[self.alpha.pk])
        with self.assertRaises(NoReverseMatch):
            reverse("tva_ca3m_cellule")
        ancienne = f"/dossiers/tva/module/client/{self.alpha.pk}/ca3m/"
        self.assertEqual(self.client.get(ancienne).status_code, 404)
        self.assertNotIn("tva/module/client", self.ouvrir().content.decode())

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
            "clients": 3, "periode": "Novembre", "acceptees": 1, "attente_client": 1, "a_faire": 1})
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
        self.assertNotIn("periode", reponse.context["indicateurs"])
        self.assertContains(reponse, "Aucun mois échu")

    def test_sans_annee_tva(self):
        TVAAnnee.objects.all().delete()
        self.assertContains(self.ouvrir(), "Aucune année de TVA")

    def test_filtre_en_direct(self):
        html = self.ouvrir().content.decode()
        self.assertIn('data-filtre-lignes="tableau-ca3m tableau-ca3m-archives"', html)
        self.assertIn('<tr data-recherche="Alpha 101">', html)
        self.assertIn("js/filtres.js", html)


# ----------------------------------------------------
#   CELLULE MODIFIABLE (point d'entrée commun tva_cellule)
# ----------------------------------------------------

class CelluleTests(BaseCA3M):
    url = reverse("tva_cellule")

    def poster(self, donnees, navigateur=None):
        return (navigateur or self.client).post(
            self.url, json.dumps(donnees), content_type="application/json")

    def montant(self, valeur, avant="", mois="janvier", tca=None):
        return self.poster({"ligne": (tca or self.alpha).pk, "colonne": mois,
                            "champ": "montant", "valeur": valeur, "avant": avant})

    def statut(self, valeur, avant="BLANC", mois="janvier", tca=None):
        return self.poster({"ligne": (tca or self.alpha).pk, "colonne": mois,
                            "champ": "statut", "valeur": valeur, "avant": avant})

    def responsable(self, valeur, avant="", tca=None):
        return self.poster({"ligne": (tca or self.alpha).pk, "colonne": "responsable",
                            "champ": "texte", "valeur": valeur, "avant": avant})

    def declaration(self):
        return TVADeclaration.objects.get(tva_client_annee=self.alpha)

    # --- création, utilisateur, audit ---

    def test_premiere_saisie_cree_la_declaration(self):
        self.assertFalse(TVADeclaration.objects.exists())
        reponse = self.montant("1 240")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "valeur": "1240", "affichage": "1 240",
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
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "valeur": "VERT_FONCE", "classe": "accepte",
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

    def test_regime_non_declare(self):
        # Franchise : pas de saisie directe (CA3T et CA12 déclarés depuis la 4.2b).
        franchise = TVAClientAnnee.objects.create(
            client=Client.objects.create(nom="Zeta", forme_juridique="SARL"), annee=self.annee,
            module=TVAModule.objects.create(annee=self.annee, type="FR"))
        self.assert_refus(self.montant("5", tca=franchise), 400,
                          "Saisie directe impossible pour ce régime de TVA")
        self.assert_refus(self.responsable("JB", tca=franchise), 400,
                          "Saisie directe impossible")

    def test_colonne_ca3m_refusee_pour_un_client_ca3t(self):
        # Epsilon est en CA3T : « janvier » n'est pas une de ses colonnes.
        self.assert_refus(self.montant("5", tca=self.epsilon), 400, "Colonne inconnue")

    def test_module_d_une_autre_annee(self):
        autre = TVAModule.objects.create(annee=TVAAnnee.objects.create(annee=2025), type="CA3M")
        TVAClientAnnee.objects.filter(pk=self.alpha.pk).update(module=autre)
        self.assert_refus(self.montant("5"), 400, "pas inscrit à ce module")

    def test_colonne_ou_champ_non_declares(self):
        self.assert_refus(self.montant("5", mois="treizieme"), 400, "Colonne inconnue")
        self.assert_refus(self.montant("5", mois="t1"), 400, "Colonne inconnue")
        # Champ d'une autre colonne : texte sur un mois, montant sur le responsable.
        self.assert_refus(self.poster({"ligne": self.alpha.pk, "colonne": "janvier",
                                       "champ": "texte", "valeur": "JB", "avant": ""}), 400)
        self.assert_refus(self.poster({"ligne": self.alpha.pk, "colonne": "responsable",
                                       "champ": "montant", "valeur": "5", "avant": ""}), 400)
        self.assert_refus(self.poster({"ligne": self.alpha.pk, "colonne": "user_janvier",
                                       "champ": "texte", "valeur": "JB", "avant": ""}), 400)

    def test_ligne_mois_champ_statut_inconnus(self):
        self.assert_refus(self.poster({"ligne": 99999, "colonne": "janvier", "champ": "montant",
                                       "valeur": "1", "avant": ""}), 404)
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
#   RESPONSABLE (cellule texte)
# ----------------------------------------------------

class ResponsableTests(BaseCA3M):
    # Outils de CelluleTests (sans hériter de ses tests).
    url = CelluleTests.url
    poster = CelluleTests.poster
    responsable = CelluleTests.responsable
    declaration = CelluleTests.declaration
    assert_refus = CelluleTests.assert_refus

    def test_premiere_saisie_cree_la_declaration(self):
        self.assertFalse(TVADeclaration.objects.exists())
        reponse = self.responsable("jb")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "valeur": "JB", "affichage": "JB",
                                          "initiales": ""})
        decl = self.declaration()
        self.assertEqual(decl.responsable_declaration, "JB")
        # Pas d'initiales enregistrées pour un champ texte.
        self.assertEqual([getattr(decl, f"user_{m}") for m in ("janvier", "decembre")],
                         [None, None])

    def test_majuscules_et_espaces(self):
        for saisie, attendu in (("md", "MD"), (" Jb ", "JB"), ("a", "A"), ("Z", "Z")):
            with self.subTest(saisie=saisie):
                TVADeclaration.objects.all().delete()
                self.assertEqual(self.responsable(saisie).json()["valeur"], attendu)
                self.assertEqual(self.declaration().responsable_declaration, attendu)

    def test_refus(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, responsable_declaration="JB")
        for saisie, message in (("ABC", "2 lettres maximum"), ("jbx", "2 lettres maximum"),
                                ("J1", "lettres uniquement"), ("12", "lettres uniquement"),
                                ("J B", "lettres uniquement"), ("J-", "lettres uniquement"),
                                ("ÉB", "lettres uniquement")):
            with self.subTest(saisie=saisie):
                reponse = self.responsable(saisie, avant="JB")
                self.assertEqual(reponse.status_code, 400)
                self.assertIn(message, reponse.json()["erreur"])
        self.assertEqual(self.declaration().responsable_declaration, "JB")
        self.assertFalse(AuditLog.objects.filter(app="dossiers").exists())

    def test_effacer(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, responsable_declaration="JB")
        reponse = self.responsable("", avant="JB")
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "valeur": "", "affichage": "", "initiales": ""})
        self.assertEqual(self.declaration().responsable_declaration, "")
        # Vide sur une ligne sans déclaration : rien n'est créé.
        self.responsable("  ", tca=self.beta)
        self.assertFalse(TVADeclaration.objects.filter(tva_client_annee=self.beta).exists())

    def test_ancienne_valeur_de_trois_lettres_remplacee(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, responsable_declaration="ABC")
        html = self.client.get(reverse("tva_gestion_ca3m")).content.decode()
        self.assertIn('data-valeur="ABC"', html)
        self.assertIn("<span data-cell-texte>ABC</span>", html)
        self.assertEqual(self.responsable("MD", avant="ABC").status_code, 200)
        self.assertEqual(self.declaration().responsable_declaration, "MD")

    def test_conflit(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, responsable_declaration="JB")
        reponse = self.responsable("MD", avant="")
        self.assertEqual(reponse.status_code, 409)
        self.assertIn("modifiée par quelqu'un d'autre", reponse.json()["erreur"])
        self.assertEqual(self.declaration().responsable_declaration, "JB")

    def test_deux_onglets(self):
        self.assertEqual(self.responsable("JB", avant="").status_code, 200)
        self.assertEqual(self.responsable("MD", avant="").status_code, 409)
        self.assertEqual(self.declaration().responsable_declaration, "JB")

    def test_client_archive(self):
        self.assert_refus(self.responsable("JB", tca=self.delta), 403, "Client archivé")

    def test_audit(self):
        self.responsable("jb")
        ligne = AuditLog.objects.filter(app="dossiers").get()
        self.assertEqual(ligne.action, "TVA CA3M 2026, responsable : (vide) → JB")
        self.assertEqual((ligne.client, ligne.user), (self.alpha.client, self.staff))
        self.assertEqual(ligne.metadata["champ"], "responsable_declaration")
        self.assertEqual((ligne.metadata["ancienne"], ligne.metadata["nouvelle"]), (None, "JB"))

        self.responsable("", avant="JB")
        ligne = AuditLog.objects.filter(app="dossiers").latest("pk")
        self.assertEqual(ligne.action, "TVA CA3M 2026, responsable : JB → (vide)")

    def test_n_ecrit_que_le_responsable(self):
        TVADeclaration.objects.create(tva_client_annee=self.alpha, tva_mars=7,
                                      statut_mars="JAUNE", user_mars="ZZ")
        self.responsable("MD")
        decl = self.declaration()
        self.assertEqual((decl.tva_mars, decl.statut_mars, decl.user_mars),
                         (Decimal("7"), "JAUNE", "ZZ"))


# ----------------------------------------------------
#   LIENS VERS LA PAGE DE GESTION (Modules TVA, hub client)
# ----------------------------------------------------

class LiensVersLaGestionTests(TestCase):
    """Les liens passent l'id de TVAAnnee dans ?annee=, pas l'année en chiffres."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("marie", password="x", is_staff=True)
        annee = date.today().year   # le hub client prend l'année du jour
        # Quelques années avant : l'id de l'année ne peut pas se confondre avec un petit nombre.
        for a in (annee - 3, annee - 2, annee - 1):
            TVAAnnee.objects.create(annee=a)
        cls.annee = TVAAnnee.objects.create(annee=annee)
        cls.module = TVAModule.objects.create(annee=cls.annee, type="CA3M")
        cls.client_ca3m = Client.objects.create(nom="Alpha", forme_juridique="SARL")
        cls.tca = TVAClientAnnee.objects.create(client=cls.client_ca3m, annee=cls.annee,
                                                module=cls.module)

    def setUp(self):
        self.client.force_login(self.staff)
        self.lien = f'{reverse("tva_gestion_ca3m")}?annee={self.annee.pk}'
        self.assertNotEqual(self.annee.pk, self.annee.annee)

    def test_modules_tva(self):
        html = self.client.get(reverse("tva_clients_module", args=[self.module.pk])).content.decode()
        self.assertIn(f'href="{self.lien}"', html)
        self.assertNotIn(f"?annee={self.annee.annee}", html)
        self.assertNotIn(f"/tva/module/client/{self.tca.pk}/ca3m/", html)

    def test_hub_client(self):
        reponse = self.client.get(reverse("client_hub", args=[self.client_ca3m.pk]))
        self.assertEqual(reponse.status_code, 200)
        html = reponse.content.decode()
        self.assertIn(f'href="{self.lien}"', html)
        self.assertNotIn(f"?annee={self.annee.annee}", html)
        self.assertNotIn(f"/tva/module/client/{self.tca.pk}/ca3m/", html)

    def test_le_lien_ouvre_la_bonne_annee(self):
        reponse = self.client.get(self.lien)
        self.assertEqual(reponse.context["annee"], self.annee)
        self.assertContains(reponse, "Alpha")
