"""IS, CFE et CVAE au nouveau thème (phase 4.3b).

Même construction que l'URSSAF (GESTIONS_FISCALES, fiscal_cellule), avec des
montants enregistrés en texte (MontantTexte), un Total calculé, N-1 / N-2
calculés ou saisis, une marque de seuil, et sur la CFE le bouton « Masquer les
CFE acceptées ».
"""

import json
import re
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.cellule import (
    apparence_montant_texte,
    lire_montant_texte,
    somme_montants_texte,
)
from dossiers.models import (
    AnneeFiscale,
    AuditLog,
    CFEDeclaration,
    Client,
    ClientModuleFiscal,
    CVAEDeclaration,
    ISDeclaration,
    ModuleFiscal,
    SeuilFiscal,
)
from dossiers.test_tva_ca3m import figer_la_date
from dossiers.views.fiscal_gestion import (
    CELLULES_FISCAL,
    prochaine_echeance_cfe,
    prochaine_echeance_cvae,
    prochaine_echeance_is,
)

AUJOURDHUI = date(2026, 12, 7)


# ----------------------------------------------------
#   LECTURE DES MONTANTS ENREGISTRÉS EN TEXTE
# ----------------------------------------------------

class LectureMontantTexteTests(SimpleTestCase):
    def test_cas_reels_de_la_sauvegarde(self):
        # texte enregistré : (sorte, montant compté, affichage, texte au survol, texte libre)
        cas = {
            "N/A": ("libre", None, "N/A", "N/A", True),
            "391+413": ("calcul", Decimal(804), "804", "Saisi : 391+413", False),
            "416+416": ("calcul", Decimal(832), "832", "Saisi : 416+416", False),
            "ROLE SUPP EN 2027": ("libre", None, "ROLE SUPP EN 2027", "ROLE SUPP EN 2027", True),
            "1234,00 €": ("nombre", Decimal(1234), "1 234", "", False),
            "0,00 €": ("nombre", Decimal(0), "0", "", False),
            "5000": ("nombre", Decimal(5000), "5 000", "", False),
        }
        for texte, (sorte, montant, affichage, titre, libre) in cas.items():
            with self.subTest(texte=texte):
                self.assertEqual(lire_montant_texte(texte), (sorte, montant))
                apparence = apparence_montant_texte(texte)
                self.assertEqual(apparence["affichage"], affichage)
                self.assertEqual(apparence["titre"], titre)
                self.assertEqual(apparence["libre"], libre)
                self.assertFalse(apparence["seuil"])

    def test_formats_acceptes(self):
        for texte, montant in (
            ("1 234,00 €", 1234), ("1 234", 1234), ("1 234 €", 1234),
            ("1240.5", 1241), ("1240,49", 1240), ("-350", -350), ("100-30", 70),
            ("  5000  ", 5000), ("+12", 12), ("1,5 + 1,5", 3),
        ):
            with self.subTest(texte=texte):
                self.assertEqual(lire_montant_texte(texte)[1], Decimal(montant))

    def test_vide_et_textes(self):
        for texte in ("", None, "   "):
            self.assertEqual(lire_montant_texte(texte), ("vide", None))
        for texte in ("NaN €", "1.234,00", "12 €/mois", "+", "€", "391++413"):
            with self.subTest(texte=texte):
                self.assertEqual(lire_montant_texte(texte), ("libre", None))

    def test_somme(self):
        self.assertIsNone(somme_montants_texte(["N/A", "", None]))
        self.assertEqual(somme_montants_texte(["391+413", "5000", "N/A", ""]), Decimal(5804))
        self.assertEqual(somme_montants_texte(["0,00 €"]), Decimal(0))

    def test_seuil(self):
        self.assertTrue(apparence_montant_texte("3001", Decimal(3000))["seuil"])
        self.assertFalse(apparence_montant_texte("3000", Decimal(3000))["seuil"])
        self.assertTrue(apparence_montant_texte("2000+1500", Decimal(3000))["seuil"])
        self.assertFalse(apparence_montant_texte("N/A", Decimal(0))["seuil"])
        self.assertFalse(apparence_montant_texte("9000", None)["seuil"])


# ----------------------------------------------------
#   RÈGLES D'INDICATEUR : PROCHAINE ÉCHÉANCE
# ----------------------------------------------------

class EcheancesTests(SimpleTestCase):
    def attendus(self, fonction, par_mois, passee, future):
        for mois, index in enumerate(par_mois, start=1):
            with self.subTest(fonction=fonction.__name__, mois=mois):
                self.assertEqual(fonction(2026, date(2026, mois, 15)), index)
        self.assertEqual(fonction(2025, date(2026, 3, 1)), passee)
        self.assertEqual(fonction(2027, date(2026, 11, 1)), future)

    def test_is(self):
        # janvier-mars → A1 ; avril-juin → A2 ; juillet-septembre → A3 ; octobre-décembre → A4
        self.attendus(prochaine_echeance_is, [0] * 3 + [1] * 3 + [2] * 3 + [3] * 3, 4, 0)

    def test_cfe(self):
        self.attendus(prochaine_echeance_cfe, [0] * 6 + [1] * 6, 1, 0)

    def test_cvae(self):
        self.attendus(prochaine_echeance_cvae, [0] * 6 + [1] * 3 + [2] * 3, 2, 0)


# ----------------------------------------------------
#   PAGES
# ----------------------------------------------------

class BaseImpots(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.n_1 = AnneeFiscale.objects.create(annee=2025)
        cls.n_2 = AnneeFiscale.objects.create(annee=2024)
        cls.modules = {nom: ModuleFiscal.objects.create(nom=nom) for nom in ("IS", "CFE", "CVAE", "TVS")}
        for module, valeur in (("IS", 3000), ("CFE", 3000), ("CVAE", 1500)):
            SeuilFiscal.objects.create(module=module, code="N_1", valeur=valeur)
        cls.alpha = Client.objects.create(nom="Alpha", forme_juridique="SARL", numero=101,
                                          date_cloture="31/12")
        cls.beta = Client.objects.create(nom="beta", forme_juridique="SARL", numero=102)
        cls.eta = Client.objects.create(nom="Éta", forme_juridique="SARL", numero=105)
        cls.delta = Client.objects.create(nom="Delta", forme_juridique="SARL", numero=104, archive=True)
        cls.cms = {}
        for nom in ("IS", "CFE", "CVAE"):
            for client in (cls.alpha, cls.beta, cls.eta, cls.delta):
                cls.cms[nom, client.nom] = cls.inscrire(nom, client)

    @classmethod
    def inscrire(cls, module, client, annee=None):
        return ClientModuleFiscal.objects.create(
            client=client, module=cls.modules[module], annee=annee or cls.annee)

    def setUp(self):
        figer_la_date(self, AUJOURDHUI)
        self.client.force_login(self.staff)

    def ouvrir(self, nom, annee=None):
        """Ouvre la page et vérifie qu'elle n'écrit rien (journal d'audit excepté)."""
        avant = photo_de_la_base()
        reponse = self.client.get(reverse(nom), {"annee": (annee or self.annee).pk})
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(apres, avant)
        return reponse

    def html(self, nom, annee=None):
        return self.ouvrir(nom, annee).content.decode()

    def lignes(self, html, tableau=1):
        """Lignes du tableau principal (1) ou des clients archivés (2, 4.5b)."""
        parties = html.split("</thead>")
        if len(parties) <= tableau:
            return []
        return [re.sub(r"\s+", " ", li)
                for li in re.findall(r"<tr.*?</tr>", parties[tableau].split("</tbody>")[0], re.S)]

    def ligne(self, html, nom):
        """Ligne d'un client, dans le tableau principal ou celui des archivés."""
        (ligne,) = [li for li in self.lignes(html) + self.lignes(html, 2) if f'data-recherche="{nom} ' in li]
        return ligne

    def cellule(self, ligne, colonne):
        return re.search(rf'<td[^>]*data-colonne="{colonne}".*?</td>', ligne).group()

    def entetes(self, html):
        thead = re.search(r"<thead>.*?</thead>", html, re.S).group()
        return [re.sub(r"<.*?>", "", th).strip() for th in re.findall(r"<th.*?</th>", thead, re.S)]

    def kpis(self, html):
        return [re.sub(r"\s+", " ", re.sub(r"<.*?>", " ", k)).strip()
                for k in re.findall(r'<div class="kpi">.*?</div>', html, re.S)]

    def poster(self, cm, colonne, champ, valeur, avant=""):
        return self.client.post(reverse("fiscal_cellule"), json.dumps(
            {"ligne": cm.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant}),
            content_type="application/json")

    def assert_refus(self, reponse, code, message):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        self.assertIn(message, reponse.json()["erreur"])


class PagesTests(BaseImpots):
    def test_colonnes(self):
        sans_nom = ["Statut du suivi comptable", "N°", "Client"]
        self.assertEqual(self.entetes(self.html("is_gestion")), sans_nom + [
            "Clôture", "IS N‑2", "IS N‑1", "Acompte 1", "Acompte 2", "Acompte 3", "Acompte 4",
            "Solde", "Total", "Commentaire"])
        self.assertEqual(self.entetes(self.html("cfe_gestion")), sans_nom + [
            "CFE N‑1", "Acompte", "Solde", "Total", "Mode de paiement", "Dégrèvement", "1447C",
            "Commentaire"])
        self.assertEqual(self.entetes(self.html("cvae_gestion")), sans_nom + [
            "CVAE N‑1", "Acompte 1", "Acompte 2", "Solde", "Total"])

    def test_theme_et_aucune_ligne_creee(self):
        for nom, modele in (("is_gestion", ISDeclaration), ("cfe_gestion", CFEDeclaration),
                            ("cvae_gestion", CVAEDeclaration)):
            with self.subTest(page=nom):
                reponse = self.ouvrir(nom)
                self.assertTemplateUsed(reponse, "layout/app.html")
                self.assertFalse(modele.objects.exists())
                html = reponse.content.decode()
                # Pas de Responsable, d'initiales, d'échéance ni de bouton de validation
                for absent in ("Resp.", "data-cell-initiales", "Échéance", "Valider"):
                    self.assertNotIn(absent, html)

    def test_tri_sans_accents_statut_et_nom(self):
        html = self.html("is_gestion")
        noms = re.findall(r'data-recherche="(\w+) ', html)
        # Delta (archivé) : tableau des archivés, sous le principal (4.5b).
        self.assertEqual(noms, ["Alpha", "beta", "Éta", "Delta"])
        ligne = self.ligne(html, "Alpha")
        self.assertRegex(ligne, r'^<tr[^>]*> <td class="col-fixe center"[^>]*><span class="status')
        self.assertIn(f'href="{reverse("fiche_client", args=[self.alpha.pk])}"', ligne)
        self.assertIn("31/12", ligne)  # date de clôture, lecture seule

    def test_pastilles_sept_statuts(self):
        html = self.html("cfe_gestion")
        palette = re.search(r'<div class="cell-palette" id="palette-statuts".*?</div>', html, re.S).group()
        self.assertEqual(re.findall(r'data-valeur="(\w+)"', palette),
                         ["BLANC", "ORANGE", "JAUNE", "VERT_CLAIR", "VERT_FONCE", "ROUGE", "NA"])
        # BLANC, vide et None = « À faire »
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "Alpha"], statut_acompte="",
                                      statut_solde=None, statut_1447c="BLANC")
        ligne = self.ligne(self.html("cfe_gestion"), "Alpha")
        self.assertEqual(ligne.count('data-valeur="BLANC"'), 3)

    def test_marque_de_seuil_client_archive(self):
        ISDeclaration.objects.create(client_module=self.cms["IS", "Delta"], is_n_1="9000")
        cellules = re.findall(r"<td.*?</td>", self.ligne(self.html("is_gestion"), "Delta"))
        self.assertNotIn("double-clic", cellules[4])  # N-2 vide : pas d'indication de saisie
        n_1 = cellules[5]
        self.assertIn("is-seuil", n_1)
        self.assertIn('<span class="seuil" role="img" title="Au-dessus du seuil de 3 000 € : acomptes obligatoires"', n_1)
        self.assertNotIn("data-cell-seuil", n_1)

    def test_client_archive_lecture_seule(self):
        ISDeclaration.objects.create(client_module=self.cms["IS", "Delta"], acompte_1="N/A",
                                     commentaire_plus_3000="Ancien")
        html = self.html("is_gestion")
        ligne = self.ligne(html, "Delta")
        self.assertIn(ligne, self.lignes(html, 2))   # tableau des archivés (4.5b)
        self.assertNotIn("data-cell ", ligne)
        self.assertNotIn("tabindex", ligne)
        self.assertNotIn("<button", ligne)
        self.assertNotIn("<a ", ligne)
        self.assertNotIn('badge neutral">Archivé', ligne)   # le titre le dit
        self.assertIn("cell-libre", ligne)
        self.assertIn("Ancien", ligne)

    def test_montants_texte_affiches(self):
        ISDeclaration.objects.create(
            client_module=self.cms["IS", "Alpha"], acompte_1="391+413", acompte_2="N/A",
            acompte_3="1234,00 €", acompte_4="0,00 €", solde="ROLE SUPP EN 2027")
        ligne = self.ligne(self.html("is_gestion"), "Alpha")
        a1 = self.cellule(ligne, "acompte_1")
        self.assertIn('data-saisie="texte"', a1)
        self.assertIn('data-valeur="391+413"', a1)
        self.assertIn('title="Saisi : 391+413"', a1)
        self.assertIn("<span data-cell-texte>804</span>", a1)
        a2 = self.cellule(ligne, "acompte_2")
        self.assertIn("cell-libre", a2)
        self.assertIn("<span data-cell-texte>N/A</span>", a2)
        self.assertIn("<span data-cell-texte>1 234</span>", self.cellule(ligne, "acompte_3"))
        self.assertIn("<span data-cell-texte>0</span>", self.cellule(ligne, "acompte_4"))
        # Total : 804 + 1 234 + 0 (textes libres non comptés)
        self.assertIn('data-cell-dependant="total">2 038</td>', ligne)

    def test_total_vide_sans_montant_chiffre(self):
        CVAEDeclaration.objects.create(client_module=self.cms["CVAE", "Alpha"], acompte_cvae="N/A")
        self.assertIn('data-cell-dependant="total"></td>', self.ligne(self.html("cvae_gestion"), "Alpha"))
        self.assertIn('data-cell-dependant="total"></td>', self.ligne(self.html("cvae_gestion"), "beta"))

    def test_colonne_total_mise_en_evidence(self):
        for nom in ("is_gestion", "cfe_gestion", "cvae_gestion"):
            with self.subTest(nom):
                html = self.html(nom)
                # Même en-tête pour le tableau principal et celui des archivés (4.5b).
                self.assertEqual(len(re.findall(r'<th class="num col-total col-largeur"[^>]*><button type="button" class="th-tri">Total<', html)), 2)
                for ligne in self.lignes(html) + self.lignes(html, 2):
                    self.assertEqual(ligne.count('class="num col-largeur col-total"'), 1)
                    self.assertIn('class="num col-largeur col-total" style="--w: 110px" data-cell-dependant="total">', ligne)

    def test_commentaire_cfe_et_is(self):
        long = "x" * 700
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "Alpha"],
                                      commentaire_plus_3000="Ligne 1\r\nLigne 2")
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "beta"], commentaire_plus_3000=long)
        html = self.html("cfe_gestion")
        commentaire = self.cellule(self.ligne(html, "Alpha"), "commentaire")
        self.assertIn("is-texte", commentaire)
        self.assertIn("Ligne 1", commentaire)
        self.assertIn(long, self.cellule(self.ligne(html, "beta"), "commentaire"))  # jamais tronqué
        self.assertIn('data-colonne="commentaire"', self.ligne(self.html("is_gestion"), "Alpha"))

    def test_1447c_texte_et_pastille(self):
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "Alpha"],
                                      formulaire_1447c="OK 04/11/26", statut_1447c="VERT_FONCE")
        cellule = self.cellule(self.ligne(self.html("cfe_gestion"), "Alpha"), "1447c")
        self.assertIn('data-cell-texte-zone data-valeur="OK 04/11/26"', cellule)
        self.assertIn('data-cell-statut data-valeur="VERT_FONCE"', cellule)

    def test_bouton_masquer_les_cfe_acceptees(self):
        html = self.html("cfe_gestion")
        self.assertRegex(html, r'<button[^>]*data-masquer-lignes="tableau-fiscal" '
                               r'data-masquer-colonne="solde"\s+data-masquer-valeurs="VERT_FONCE NA" '
                               r'data-libelle-actif="Afficher toutes les CFE">Masquer les CFE acceptées</button>')
        self.assertIn("js/filtres.js", html)
        # IS : bouton « Masquer les déclarations traitées » (4.3d), pas celui de la CFE.
        self.assertNotIn("Masquer les CFE acceptées", self.html("is_gestion"))
        self.assertNotIn("<select", html.split("</thead>")[1])  # plus de liste « statut du solde »

    def test_annee_sans_parametre(self):
        self.assertEqual(self.client.get(reverse("cfe_gestion")).context["annee"], self.annee)
        self.assertEqual(self.client.get(reverse("cfe_gestion"), {"annee": 99999}).status_code, 404)


class PrecedentesEtSeuilTests(BaseImpots):
    def precedente(self, module, client, annee, **champs):
        cm = self.inscrire(module, client, annee)
        modele = {"IS": ISDeclaration, "CFE": CFEDeclaration, "CVAE": CVAEDeclaration}[module]
        return modele.objects.create(client_module=cm, **champs)

    def test_n_1_calcule_en_gris(self):
        self.precedente("CFE", self.alpha, self.n_1, acompte_cfe="1000", solde_cfe="391+413")
        n_1 = self.cellule(self.ligne(self.html("cfe_gestion"), "Alpha"), "n_1")
        self.assertIn("cell-calcule", n_1)
        self.assertIn('data-valeur=""', n_1)
        self.assertIn('data-cell-calcul="1 804"', n_1)
        self.assertIn('title="Calculé : total CFE 2025"', n_1)
        self.assertNotIn("is-seuil", n_1)
        self.assertRegex(n_1, r'<span class="seuil" role="img" [^>]*data-cell-seuil hidden><svg class="icon icon-seuil"')

    def test_n_1_et_n_2_de_l_is(self):
        self.precedente("IS", self.alpha, self.n_1, solde="2000")
        self.precedente("IS", self.alpha, self.n_2, acompte_1="4000", solde="N/A")
        ligne = self.ligne(self.html("is_gestion"), "Alpha")
        self.assertIn('data-cell-calcul="2 000"', self.cellule(ligne, "n_1"))
        n_2 = self.cellule(ligne, "n_2")
        self.assertIn('data-cell-calcul="4 000"', n_2)
        self.assertIn('title="Calculé : total IS 2024"', n_2)
        # N-2 comparé au seuil N_1 de l'IS (3 000) : marque visible, calcul compris
        self.assertIn("is-seuil", n_2)
        self.assertIn('data-calcul-seuil="1"', n_2)
        self.assertIn('<span class="seuil" role="img" title="Au-dessus du seuil de 3 000 € : acomptes obligatoires" '
                      'aria-label="Au-dessus du seuil de 3 000 € : acomptes obligatoires" data-cell-seuil>'
                      '<svg class="icon icon-seuil"', n_2)

    def test_valeur_saisie_prioritaire_zero_et_texte(self):
        self.precedente("CVAE", self.alpha, self.n_1, solde_cvae="9000")
        self.precedente("CVAE", self.beta, self.n_1, solde_cvae="9000")
        self.precedente("CVAE", self.eta, self.n_1, solde_cvae="9000")
        CVAEDeclaration.objects.create(client_module=self.cms["CVAE", "Alpha"], cvae_n_1="0")
        CVAEDeclaration.objects.create(client_module=self.cms["CVAE", "beta"], cvae_n_1="N/A")
        CVAEDeclaration.objects.create(client_module=self.cms["CVAE", "Éta"], cvae_n_1="  ")
        html = self.html("cvae_gestion")
        zero = self.cellule(self.ligne(html, "Alpha"), "n_1")
        self.assertIn("<span data-cell-texte>0</span>", zero)
        self.assertNotIn("cell-calcule", zero)
        self.assertNotIn("is-seuil", zero)
        texte = self.cellule(self.ligne(html, "beta"), "n_1")
        self.assertIn("cell-libre", texte)
        self.assertIn("<span data-cell-texte>N/A</span>", texte)
        # Une valeur faite d'espaces est vide : le calcul revient
        self.assertIn("cell-calcule", self.cellule(self.ligne(html, "Éta"), "n_1"))

    def test_seuil_sur_valeur_saisie(self):
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "Alpha"], cfe_n_1="3 500,00 €")
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "beta"], cfe_n_1="3000")
        html = self.html("cfe_gestion")
        dessus = self.cellule(self.ligne(html, "Alpha"), "n_1")
        self.assertIn("is-seuil", dessus)
        self.assertRegex(dessus, r'<span class="seuil" role="img" title="[^"]+" aria-label="[^"]+" data-cell-seuil>'
                                 r'<svg class="icon icon-seuil"[^>]*><path class="icon-fond"')
        # Icône devant le montant, dans la zone du montant
        self.assertRegex(dessus, r'data-cell-montant[^>]*>\s*<span class="seuil".*?</span><span data-cell-texte>3 500</span>')
        self.assertNotIn("is-seuil", self.cellule(self.ligne(html, "beta"), "n_1"))

    def test_sans_seuil_en_base_aucune_marque(self):
        SeuilFiscal.objects.filter(module="CFE").delete()
        CFEDeclaration.objects.create(client_module=self.cms["CFE", "Alpha"], cfe_n_1="99999")
        n_1 = self.cellule(self.ligne(self.html("cfe_gestion"), "Alpha"), "n_1")
        self.assertNotIn("is-seuil", n_1)
        self.assertNotIn("seuil", n_1.replace("data-calcul-seuil", ""))

    def test_seuil_lu_en_base(self):
        SeuilFiscal.objects.filter(module="CVAE").update(valeur=10000)
        CVAEDeclaration.objects.create(client_module=self.cms["CVAE", "Alpha"], cvae_n_1="5000")
        n_1 = self.cellule(self.ligne(self.html("cvae_gestion"), "Alpha"), "n_1")
        self.assertNotIn("is-seuil", n_1)
        self.assertIn("Au-dessus du seuil de 10 000 €", n_1)

    def test_autre_module_ou_autre_client_non_repris(self):
        self.precedente("CVAE", self.alpha, self.n_1, solde_cvae="9000")
        self.assertIn('data-cell-calcul=""', self.cellule(self.ligne(self.html("cfe_gestion"), "Alpha"), "n_1"))
        self.assertIn('data-cell-calcul=""', self.cellule(self.ligne(self.html("cvae_gestion"), "beta"), "n_1"))


# ----------------------------------------------------
#   CELLULE MODIFIABLE (fiscal_cellule)
# ----------------------------------------------------

class CelluleTests(BaseImpots):
    def test_colonnes_declarees(self):
        self.assertEqual(list(CELLULES_FISCAL["IS"]), [
            "acompte_1", "acompte_2", "acompte_3", "acompte_4", "solde", "n_2", "n_1", "commentaire"])
        self.assertEqual(list(CELLULES_FISCAL["CFE"]), [
            "acompte", "solde", "n_1", "mode_paiement", "degrevement", "1447c", "commentaire"])
        self.assertEqual(list(CELLULES_FISCAL["CVAE"]), ["acompte_1", "acompte_2", "solde", "n_1"])

    def test_montant_texte_enregistre_tel_quel(self):
        cm = self.cms["IS", "Alpha"]
        reponse = self.poster(cm, "acompte_1", "montant", "  391+413 ")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["valeur"], "391+413")
        self.assertEqual(donnees["affichage"], "804")
        self.assertEqual(donnees["titre"], "Saisi : 391+413")
        self.assertFalse(donnees["libre"])
        self.assertEqual(donnees["dependants"], {"total": {"valeur": "804", "affichage": "804"}})
        self.assertEqual(ISDeclaration.objects.get().acompte_1, "391+413")
        self.assertEqual(AuditLog.objects.filter(app="dossiers").latest("pk").action,
                         "IS 2026, acompte 1, montant : (vide) → 391+413")

        donnees = self.poster(cm, "acompte_2", "montant", "ROLE SUPP EN 2027").json()
        self.assertEqual(donnees["affichage"], "ROLE SUPP EN 2027")
        self.assertTrue(donnees["libre"])
        self.assertEqual(donnees["dependants"]["total"]["affichage"], "804")
        donnees = self.poster(cm, "solde", "montant", "1 234,00 €").json()
        self.assertEqual(donnees["dependants"]["total"]["affichage"], "2 038")
        self.assertEqual(ISDeclaration.objects.get().solde, "1 234,00 €")
        self.assertEqual(ISDeclaration.objects.count(), 1)

    def test_effacer_et_longueur(self):
        cm = self.cms["CVAE", "Alpha"]
        self.poster(cm, "acompte_1", "montant", "500")
        donnees = self.poster(cm, "acompte_1", "montant", "", avant="500").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"]), ("", ""))
        self.assertEqual(donnees["dependants"]["total"]["affichage"], "")
        self.assertEqual(CVAEDeclaration.objects.get().acompte_cvae, "")
        self.assert_refus(self.poster(cm, "acompte_1", "montant", "x" * 256), 400, "255 caractères maximum")

    def test_pastille(self):
        cm = self.cms["CFE", "Alpha"]
        donnees = self.poster(cm, "solde", "statut", "ROUGE", avant="BLANC").json()
        self.assertEqual((donnees["valeur"], donnees["libelle"]), ("ROUGE", "Rejeté"))
        self.assertEqual(CFEDeclaration.objects.get().statut_solde, "ROUGE")
        self.assertIn("total", donnees["dependants"])

    def test_textes(self):
        cm = self.cms["CFE", "Alpha"]
        self.assertEqual(self.poster(cm, "mode_paiement", "texte", " Prélèvement ").json()["valeur"],
                         "Prélèvement")
        self.poster(cm, "degrevement", "texte", "Demandé")
        self.poster(cm, "1447c", "texte", "OK 04/11/26")
        self.poster(cm, "1447c", "statut", "VERT_FONCE", avant="BLANC")
        self.poster(cm, "commentaire", "texte", "MISE EN PLACE PREL ECH")
        decl = CFEDeclaration.objects.get()
        self.assertEqual((decl.mode_paiement, decl.degrevement, decl.formulaire_1447c, decl.statut_1447c,
                          decl.commentaire_plus_3000),
                         ("Prélèvement", "Demandé", "OK 04/11/26", "VERT_FONCE", "MISE EN PLACE PREL ECH"))
        self.assertEqual(AuditLog.objects.filter(app="dossiers").latest("pk").action,
                         "CFE 2026, commentaire : (vide) → MISE EN PLACE PREL ECH")
        self.assert_refus(self.poster(cm, "mode_paiement", "texte", "x" * 101), 400, "100 caractères maximum")
        self.assert_refus(self.poster(cm, "commentaire", "texte", "x" * 501, avant="MISE EN PLACE PREL ECH"),
                          400, "500 caractères maximum")
        self.poster(self.cms["IS", "Alpha"], "commentaire", "texte", "CRL 2025 = 679 €")
        self.assertEqual(ISDeclaration.objects.get().commentaire_plus_3000, "CRL 2025 = 679 €")

    def test_commentaire_existant_plus_long_remplacable(self):
        long = "y" * 700
        cm = self.cms["CFE", "Alpha"]
        CFEDeclaration.objects.create(client_module=cm, commentaire_plus_3000=long)
        self.assertEqual(self.poster(cm, "commentaire", "texte", "Court", avant=long).status_code, 200)
        self.assertEqual(CFEDeclaration.objects.get().commentaire_plus_3000, "Court")

    def test_n_1_saisi_zero_texte_efface_et_seuil(self):
        cm = self.cms["IS", "Alpha"]
        donnees = self.poster(cm, "n_1", "montant", "4000").json()
        self.assertTrue(donnees["seuil"])
        self.assertNotIn("dependants", {k: v for k, v in donnees.items() if k != "dependants"})
        self.assertEqual(donnees["dependants"]["total"]["affichage"], "")  # N-1 n'est pas compté
        self.assertFalse(self.poster(cm, "n_1", "montant", "0", avant="4000").json()["seuil"])
        self.assertEqual(ISDeclaration.objects.get().is_n_1, "0")
        self.assertTrue(self.poster(cm, "n_1", "montant", "N/A", avant="0").json()["libre"])
        self.assertTrue(self.poster(cm, "n_2", "montant", "3500").json()["seuil"])  # seuil N_1 de l'IS
        self.poster(cm, "n_1", "montant", "", avant="N/A")
        self.assertEqual(ISDeclaration.objects.get().is_n_1, "")
        self.assertEqual(AuditLog.objects.filter(app="dossiers").latest("pk").action,
                         "IS 2026, IS N-1, montant : N/A → (vide)")

    def test_seuil_absent_de_la_base(self):
        SeuilFiscal.objects.all().delete()
        self.assertFalse(self.poster(self.cms["CVAE", "Alpha"], "n_1", "montant", "99999").json()["seuil"])

    def test_conflit(self):
        cm = self.cms["IS", "Alpha"]
        ISDeclaration.objects.create(client_module=cm, acompte_1="391+413")
        # La page affichait « 804 » : le conflit se contrôle sur le texte enregistré
        self.assert_refus(self.poster(cm, "acompte_1", "montant", "900", avant="804"), 409, "modifiée")
        self.assert_refus(self.poster(cm, "acompte_1", "montant", "900", avant=""), 409, "modifiée")
        self.assertEqual(self.poster(cm, "acompte_1", "montant", "900", avant="391+413").status_code, 200)

    def test_client_archive_refuse(self):
        cm = self.cms["IS", "Delta"]
        for colonne, champ in (("acompte_1", "montant"), ("n_1", "montant"), ("commentaire", "texte")):
            self.assert_refus(self.poster(cm, colonne, champ, "5"), 403, "Client archivé")
        self.assertFalse(ISDeclaration.objects.exists())

    def test_refus_divers(self):
        self.assert_refus(self.poster(self.cms["CVAE", "Alpha"], "acompte_3", "montant", "5"), 400,
                          "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["CVAE", "Alpha"], "commentaire", "texte", "5"), 400,
                          "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["CFE", "Alpha"], "mode_paiement", "statut", "NA"), 400,
                          "Requête illisible")
        self.assert_refus(self.poster(self.cms["CFE", "Alpha"], "1447c", "statut", "VIOLET"), 400,
                          "Statut inconnu")
        self.assertFalse(CFEDeclaration.objects.exists())

    def test_reserve_au_cabinet(self):
        client_user = User.objects.create_user("alpha", password="x")
        client_user.groups.add(Group.objects.create(name="Client"))
        partenaire = User.objects.create_user("partenaire", password="x")
        partenaire.groups.add(Group.objects.create(name="Partenaire"))
        for user in (client_user, partenaire):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertNotEqual(
                    self.poster(self.cms["IS", "Alpha"], "acompte_1", "montant", "5").status_code, 200)
                self.assertNotEqual(self.client.get(reverse("is_gestion")).status_code, 200)
        self.assertFalse(ISDeclaration.objects.exists())


# ----------------------------------------------------
#   INDICATEURS
# ----------------------------------------------------

class IndicateursTests(BaseImpots):
    def test_libelles_selon_la_prochaine_echeance(self):
        # Le 07/12/2026 : IS → acompte 4, CFE → solde, CVAE → solde ; année passée → solde
        for page, annee, libelle in (("is_gestion", None, "Acompte 4"), ("cfe_gestion", None, "Solde"),
                                     ("cvae_gestion", None, "Solde"), ("is_gestion", "n_1", "Solde"),
                                     ("cfe_gestion", "n_1", "Solde")):
            with self.subTest(page=page, annee=annee):
                kpis = self.kpis(self.html(page, getattr(self, annee) if annee else None))
                self.assertIn(f"Acceptées · {libelle}", kpis[1])
        future = AnneeFiscale.objects.create(annee=2027)
        self.assertIn("Acceptées · Acompte 1", self.kpis(self.html("cvae_gestion", future))[1])

    def test_comptes(self):
        ISDeclaration.objects.create(client_module=self.cms["IS", "Alpha"], statut_acompte_4="VERT_FONCE")
        ISDeclaration.objects.create(client_module=self.cms["IS", "beta"], statut_acompte_4="JAUNE")
        ISDeclaration.objects.create(client_module=self.cms["IS", "Delta"], statut_acompte_4="VERT_FONCE")
        kpis = self.kpis(self.html("is_gestion"))
        self.assertEqual(kpis[0], "Clients IS 3 Hors clients archivés")
        self.assertIn("Acceptées · Acompte 4 1", kpis[1])
        self.assertIn("En attente client · Acompte 4 1", kpis[2])
        self.assertIn("À faire · Acompte 4 1", kpis[3])

    def test_mise_a_jour_immediate(self):
        cm = self.cms["CFE", "Alpha"]
        donnees = self.poster(cm, "solde", "statut", "VERT_FONCE", avant="BLANC").json()
        self.assertEqual(donnees["indicateurs"],
                         {"clients": 3, "periode": "Solde", "acceptees": 1, "attente_client": 0, "a_faire": 2})
        # 1447C n'entre pas dans les indicateurs
        donnees = self.poster(cm, "1447c", "statut", "JAUNE", avant="BLANC").json()
        self.assertEqual(donnees["indicateurs"]["attente_client"], 0)


# ----------------------------------------------------
#   ANCIENNES ADRESSES ET LIENS
# ----------------------------------------------------

class AdressesEtLiensTests(BaseImpots):
    def test_anciennes_pages_de_gestion(self):
        for ancienne, nouvelle, chemin in (
            ("is_ancienne_adresse", "is_gestion", "/dossiers/fiscal/is/gestion/"),
            ("cfe_ancienne_adresse", "cfe_gestion", "/dossiers/cfe/gestion/"),
            ("cvae_ancienne_adresse", "cvae_gestion", "/dossiers/cvae/gestion/"),
        ):
            with self.subTest(page=ancienne):
                self.assertEqual(reverse(nouvelle), chemin)
                reponse = self.client.get(reverse(ancienne, args=[self.n_1.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"], f"{chemin}?annee={self.n_1.pk}")
                self.assertEqual(reverse(ancienne, args=[3]), f"{chemin}3/")

    def test_anciennes_pages_de_saisie(self):
        for saisie, module, nouvelle in (("is_saisie", "IS", "is_gestion"),
                                         ("cfe_saisie", "CFE", "cfe_gestion"),
                                         ("cvae_saisie", "CVAE", "cvae_gestion")):
            with self.subTest(page=saisie):
                cm = self.inscrire(module, self.alpha, self.n_1)
                reponse = self.client.get(reverse(saisie, args=[cm.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"], f"{reverse(nouvelle)}?annee={self.n_1.pk}")
                self.assertEqual(self.client.get(reverse(saisie, args=[99999])).status_code, 404)
        # Inscription d'un autre module
        self.assertEqual(self.client.get(
            reverse("is_saisie", args=[self.cms["CFE", "Alpha"].pk])).status_code, 404)
        self.assertEqual(self.client.get(
            reverse("cvae_saisie", args=[self.cms["IS", "Alpha"].pk])).status_code, 404)

    def test_un_post_sur_une_ancienne_saisie_n_ecrit_rien(self):
        avant = photo_de_la_base()
        reponse = self.client.post(reverse("is_saisie", args=[self.cms["IS", "Alpha"].pk]),
                                   {"acompte_1": "4321", "total_is": "1"})
        self.assertEqual(reponse.status_code, 301)
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(apres, avant)

    def test_modules_fiscaux_menent_a_la_gestion(self):
        for module, page in (("IS", "is_gestion"), ("CFE", "cfe_gestion"), ("CVAE", "cvae_gestion")):
            with self.subTest(module=module):
                html = self.client.get(reverse(
                    "fiscal_clients_module", args=[self.annee.pk, self.modules[module].pk])).content.decode()
                self.assertIn(f'href="{reverse(page)}?annee={self.annee.pk}"', html)
                self.assertNotIn(reverse(page.replace("gestion", "saisie"), args=[1])[:-2], html)

    def test_hub_client_meme_calcul(self):
        annee = AnneeFiscale.objects.get_or_create(annee=date.today().year)[0]
        for module, modele, champs in (
            ("IS", ISDeclaration, {"acompte_1": "391+413", "solde": "N/A", "total_is": "1"}),
            ("CFE", CFEDeclaration, {"acompte_cfe": "0,00 €", "solde_cfe": "416+416", "total_cfe": "416,00 €"}),
            ("CVAE", CVAEDeclaration, {"acompte_cvae": "1500", "total_cvae": "NaN €"}),
        ):
            cm = ClientModuleFiscal.objects.get_or_create(
                client=self.eta, module=self.modules[module], annee=annee)[0]
            modele.objects.create(client_module=cm, **champs)
        html = re.sub(r"\s+", " ", self.client.get(reverse("client_hub", args=[self.eta.pk])).content.decode())
        self.assertIn("<td>804</td> <td>832</td> <td>1 500</td>", html)
        self.assertNotIn("NaN", html)
