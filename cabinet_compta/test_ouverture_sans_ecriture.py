"""Ouvrir une page ne crée ni ne modifie rien : la ligne est créée à « Enregistrer »."""

import json
import re

from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from cabinet_compta.tests import BaseAcces
from cloture.models import ClotureAnnee
from dossiers.models import (
    AnneeFiscale,
    CFEDeclaration,
    Client,
    ClientModuleFiscal,
    CVAEDeclaration,
    DESDEBDeclaration,
    DividendesDeclaration,
    DPDeclaration,
    ISDeclaration,
    ModuleFiscal,
    SuiviComptable,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
    TVSDeclaration,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
)
from paie.models import VariablePaie

# URSSAF (4.3a), IS, CFE, CVAE (4.3b), TVS, DES/DEB, Dividendes (4.3c) : plus de
# page de saisie ; la saisie se fait dans le tableau (fiscal_cellule).
# IS, CFE, CVAE : dossiers/test_impots.py ; TVS, DES/DEB, Dividendes :
# dossiers/test_tvs_desdeb_dividendes.py.
# module, modèle, page de gestion, nombre de pastilles, cellule enregistrée, texte attendu
MODULES_URSSAF = (
    ("URSSAF Mensuel", URSSAFMensuelle, "urssaf_mensuel_gestion", 12, {"colonne": "mars"}, "4 321"),
    ("URSSAF Trimestriel", URSSAFTrimestrielle, "urssaf_trimestriel_gestion", 4,
     {"colonne": "t2"}, "4 321"),
    ("IS", ISDeclaration, "is_gestion", 5, {"colonne": "acompte_1"}, "4 321"),
    ("CFE", CFEDeclaration, "cfe_gestion", 3, {"colonne": "acompte"}, "4 321"),
    ("CVAE", CVAEDeclaration, "cvae_gestion", 3, {"colonne": "acompte_1"}, "4 321"),
    ("TVS", TVSDeclaration, "tvs_gestion", 1, {"colonne": "total"}, "4 321"),
    ("DESDEB", DESDEBDeclaration, "desdeb_gestion", 12,
     {"colonne": "mars", "champ": "texte", "valeur": "REF-9"}, "REF-9"),
    ("Dividendes", DividendesDeclaration, "dividendes_gestion", 2, {"colonne": "montant"}, "4 321"),
)
# Gestion TVA : plus aucune page de détail (CA3M depuis la 4.2a, CA3T et CA12
# depuis la 4.2b) ; la saisie se fait dans le tableau (tva_cellule).
# régime, page de gestion, nombre de pastilles, cellule enregistrée, texte attendu
REGIMES_TVA = (
    ("CA3M", "tva_gestion_ca3m", 12, {"colonne": "mars"}, "4 321"),
    ("CA3T", "tva_gestion_ca3t", 4, {"colonne": "t2"}, "4 321"),
    ("CA12", "tva_gestion_ca12", 3, {"colonne": "acompte_1"}, "4 321"),
)


class BaseOuverture(BaseAcces):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Client.objects.update(numero=77)
        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.annee_prec = AnneeFiscale.objects.create(annee=2025)
        cls.tva_annee = TVAAnnee.objects.create(annee=2026)
        cls.cms = {}
        for nom, *_ in MODULES_URSSAF:
            module = ModuleFiscal.objects.create(nom=nom)
            cls.cms[nom] = ClientModuleFiscal.objects.create(
                client=cls.fiche_a, module=module, annee=cls.annee)
        cls.tcas = {}
        for regime in ("CA3M", "CA3T", "CA12", "FR", "EXO"):
            module = TVAModule.objects.create(annee=cls.tva_annee, type=regime)
            cls.tcas[regime] = TVAClientAnnee.objects.create(
                client=cls.fiche_a, annee=cls.tva_annee, module=module)

    def setUp(self):
        self.client.force_login(self.staff)

    def ouvrir(self, url, user=None):
        """Ouvre la page et vérifie que rien n'a changé, journal d'audit excepté."""
        self.client.force_login(user or self.staff)
        avant = photo_de_la_base()
        reponse = self.client.get(url)
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(apres, avant)
        return reponse

    def ligne_du_client(self, reponse, nom="Alpha"):
        """Les cellules de la ligne du client, autant que de colonnes dans l'en-tête."""
        contenu = reponse.content.decode()
        entete = re.search(r"<thead.*?</thead>", contenu, re.S).group()
        # Le détail déplié (TVS) et son petit tableau ne sont pas la ligne du client.
        corps = re.sub(r'<tr class="ligne-detail".*?</table>', "", contenu.split("</thead>", 1)[1], flags=re.S)
        (ligne,) = [
            li for li in re.findall(r"<tr.*?(?=<tr|</tbody>)", corps, re.S)
            if nom in li
        ]
        cellules = re.findall(r"<td.*?</td>", ligne, re.S)
        self.assertEqual(len(cellules), len(re.findall(r"<th[ >]", entete)))
        self.assertNotIn("None", ligne)
        return cellules


class URSSAFTests(BaseOuverture):
    def gestion(self, nom_url):
        return f"{reverse(nom_url)}?annee={self.annee.pk}"

    def test_client_sans_declaration_affiche_dans_la_gestion(self):
        for nom, modele, gestion, pastilles, _, _ in MODULES_URSSAF:
            with self.subTest(module=nom):
                ligne = "".join(self.ligne_du_client(self.ouvrir(self.gestion(gestion))))
                self.assertEqual(ligne.count('data-valeur="BLANC"'), pastilles)
                self.assertFalse(modele.objects.exists())

    def test_enregistrer_une_cellule_puis_ouvrir(self):
        for nom, modele, gestion, _, cellule, attendu in MODULES_URSSAF:
            with self.subTest(module=nom):
                cm = self.cms[nom]
                self.ouvrir(self.gestion(gestion))
                self.assertFalse(modele.objects.exists())

                reponse = self.client.post(
                    reverse("fiscal_cellule"),
                    data=json.dumps({"ligne": cm.pk, "champ": "montant", "valeur": "4321",
                                     "avant": "", **cellule}),
                    content_type="application/json")
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(modele.objects.get().client_module, cm)
                ligne = "".join(self.ligne_du_client(self.ouvrir(self.gestion(gestion))))
                self.assertIn(attendu, ligne)
                self.assertEqual(modele.objects.count(), 1)


class TVATests(BaseOuverture):
    def test_client_sans_declaration_affiche_dans_la_gestion(self):
        # Nouveau thème : une pastille « À faire » par période (docs/theme.md § 5).
        for regime, gestion, pastilles, _, _ in REGIMES_TVA:
            with self.subTest(regime=regime):
                ligne = "".join(self.ligne_du_client(self.ouvrir(reverse(gestion))))
                self.assertEqual(ligne.count('data-valeur="BLANC"'), pastilles)
        self.assertContains(self.ouvrir(reverse("tva_gestion_fr_exo")), "Alpha")
        self.assertFalse(TVADeclaration.objects.exists())

    def test_enregistrer_une_cellule_puis_ouvrir(self):
        for regime, gestion, _, cellule, attendu in REGIMES_TVA:
            with self.subTest(regime=regime):
                tca = self.tcas[regime]
                self.ouvrir(reverse(gestion))
                self.assertFalse(tca.declarations.exists())

                reponse = self.client.post(
                    reverse("tva_cellule"),
                    data=json.dumps({"ligne": tca.pk, "champ": "montant", "valeur": "4321",
                                     "avant": "", **cellule}),
                    content_type="application/json")
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(tca.declarations.count(), 1)
                ligne = "".join(self.ligne_du_client(self.ouvrir(reverse(gestion))))
                self.assertIn(attendu, ligne)
                self.assertEqual(tca.declarations.count(), 1)

    def test_ca12_n_1_calcule_jamais_enregistre_a_l_ouverture(self):
        annee_prec = TVAAnnee.objects.create(annee=2025)
        module = TVAModule.objects.create(annee=annee_prec, type="CA12")
        tca = TVAClientAnnee.objects.create(client=self.fiche_a, annee=annee_prec, module=module)
        TVADeclaration.objects.create(tva_client_annee=tca, tva_solde=777)
        TVADeclaration.objects.create(tva_client_annee=self.tcas["CA12"], tva_acompte_1=5)
        ligne = "".join(self.ligne_du_client(self.ouvrir(reverse("tva_gestion_ca12"))))
        self.assertIn('data-cell-calcul="777"', ligne)
        self.assertIsNone(self.tcas["CA12"].declarations.get().tva_n_1)

    def test_historique(self):
        # Un seul régime par client : la page prend le premier trouvé
        for regime in ("CA3M", "CA3T", "CA12", "FR", "EXO"):
            with self.subTest(regime=regime):
                TVAClientAnnee.objects.filter(client=self.fiche_b).delete()
                TVAClientAnnee.objects.create(
                    client=self.fiche_b, annee=self.tva_annee, module=self.tcas[regime].module)
                self.ouvrir(reverse(
                    "tva_historique_client", args=[self.fiche_b.pk, self.tva_annee.pk]))


class DPTests(BaseOuverture):
    def test_tous_les_clients_dans_la_gestion(self):
        reponse = self.ouvrir(reverse("dp_gestion"))
        for nom in ("Alpha", "Beta"):
            cellules = self.ligne_du_client(reponse, nom)
            self.assertIn("#e9ecef", "".join(cellules))  # pastille blanche

    def test_ouvrir_la_saisie_puis_enregistrer(self):
        url = reverse("dp_saisie", args=[self.fiche_a.pk])
        self.ouvrir(url)
        self.client.post(url, {"status": "vert", "bail": "BAIL-9"})
        self.assertEqual(DPDeclaration.objects.get().client, self.fiche_a)
        self.assertIn("BAIL-9", "".join(self.ligne_du_client(self.ouvrir(reverse("dp_gestion")))))


class SuiviComptableTests(BaseOuverture):
    """Page unique modifiable (4.4) : la ligne est créée au premier
    enregistrement d'une cellule (suivi_cellule), jamais à l'ouverture."""

    def test_ouvrir_ne_cree_rien(self):
        Client.objects.filter(pk=self.fiche_a.pk).update(module_saisie=True)
        self.assertContains(self.ouvrir(reverse("liste_suivi_comptable")), self.fiche_a.nom)
        self.assertFalse(SuiviComptable.objects.exists())

    def test_enregistrer(self):
        Client.objects.filter(pk=self.fiche_a.pk).update(module_saisie=True)

        def poster(valeur, avant):
            return self.client.post(reverse("suivi_cellule"), json.dumps(
                {"ligne": self.fiche_a.pk, "colonne": "saisi_par", "champ": "texte",
                 "valeur": valeur, "avant": avant}), content_type="application/json")

        self.assertEqual(poster("Mars-9", "").status_code, 200)
        self.assertEqual(SuiviComptable.objects.get().saisi_par, "Mars-9")
        self.assertContains(self.ouvrir(reverse("liste_suivi_comptable")), "Mars-9")
        poster("Avril-9", "Mars-9")
        self.assertEqual(SuiviComptable.objects.get().saisi_par, "Avril-9")

    def test_valeur_invalide_ne_cree_rien(self):
        Client.objects.filter(pk=self.fiche_a.pk).update(module_saisie=True)
        reponse = self.client.post(reverse("suivi_cellule"), json.dumps(
            {"ligne": self.fiche_a.pk, "colonne": "maj", "champ": "date",
             "valeur": "pas une date", "avant": ""}), content_type="application/json")
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(SuiviComptable.objects.exists())


class VariablesPaieTests(BaseOuverture):
    def test_cabinet(self):
        url = reverse("paie:cabinet_saisie_variables_salarie",
                      args=[self.mois_a.pk, self.salarie_a.pk])
        self.ouvrir(url)
        self.client.post(url, {"primes": "PRIME-9"})
        self.assertEqual(VariablePaie.objects.get().primes, "PRIME-9")
        self.assertContains(self.ouvrir(url), "PRIME-9")

    def test_ouvrir_un_mois_valide_ne_le_devalide_pas(self):
        self.mois_a.client_valide = True
        self.mois_a.save()
        self.ouvrir(reverse("paie:cabinet_saisie_variables_salarie",
                            args=[self.mois_a.pk, self.salarie_a.pk]))
        self.mois_a.refresh_from_db()
        self.assertTrue(self.mois_a.client_valide)

    def test_client(self):
        url = reverse("paie:client_variables_salarie", args=[self.mois_a.pk, self.salarie_a.pk])
        self.ouvrir(url, self.user_a)
        self.client.post(url, {"primes": "PRIME-9"})
        self.assertEqual(VariablePaie.objects.get().primes, "PRIME-9")
        self.assertContains(self.ouvrir(url, self.user_a), "PRIME-9")


class TableauExperimentalTests(BaseOuverture):
    def test_ouvrir(self):
        cloture = ClotureAnnee.objects.create(annee=2026)
        cloture.clients.add(self.fiche_a, self.fiche_b)
        reponse = self.ouvrir(reverse("tableau_experimental_cloture"))
        self.assertEqual([r["client"] for r in reponse.context["donnees"]["lignes"]], ["Alpha", "Beta"])

    def test_ouvrir_juridique_et_ecf(self):
        cloture = ClotureAnnee.objects.create(annee=2026)
        cloture.clients.add(self.fiche_a, self.fiche_b)
        for nom in ("suivi_juridique", "suivi_ecf"):
            with self.subTest(page=nom):
                reponse = self.ouvrir(reverse(nom))
                self.assertEqual(reponse.context["donnees"]["lignes"], [])

    def test_ouvrir_les_pages_des_annees(self):
        cloture = ClotureAnnee.objects.create(annee=2026)
        cloture.clients.add(self.fiche_a, self.fiche_b)
        for url in (reverse("cloture_home"), reverse("cloture_detail", args=[cloture.pk]),
                    reverse("cloture_add_clients", args=[cloture.pk])):
            with self.subTest(url=url):
                self.ouvrir(url)
