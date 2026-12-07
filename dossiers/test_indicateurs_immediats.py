"""Indicateurs mis à jour aussitôt après un enregistrement de cellule (phase 4.3a).

tva_cellule et fiscal_cellule renvoient les indicateurs de la page (même
année, même régime ou module, même période), calculés par la même règle que
l'affichage (indicateurs_periodes). cellule.js met à jour les éléments
data-indicateur de la page.
"""

import json
import re
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from dossiers.models import (
    AnneeFiscale,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
    URSSAFMensuelle,
    URSSAFTrimestrielle,
)
from dossiers.test_tva_ca3m import figer_la_date

# Le 07/12/2026 : novembre (CA3M, URSSAF mensuel) et T3 (CA3T, URSSAF
# trimestriel) sont les dernières périodes échues ; acompte 2 est la
# prochaine échéance CA12.
AUJOURDHUI = date(2026, 12, 7)

# page, point d'entrée, colonne des indicateurs, autre colonne, période affichée
PAGES = {
    "CA3M": ("tva_gestion_ca3m", "tva_cellule", "novembre", "mars", "Novembre"),
    "CA3T": ("tva_gestion_ca3t", "tva_cellule", "t3", "t4", "T3"),
    "CA12": ("tva_gestion_ca12", "tva_cellule", "acompte_2", "acompte_1", "Acompte 2"),
    "URSSAF Mensuel": ("urssaf_mensuel_gestion", "fiscal_cellule", "novembre", "mars", "Novembre"),
    "URSSAF Trimestriel": ("urssaf_trimestriel_gestion", "fiscal_cellule", "t3", "t4", "T3"),
}


class IndicateursImmediatsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        tva_annee = TVAAnnee.objects.create(annee=2026)
        annee = AnneeFiscale.objects.create(annee=2026)
        cls.annee = annee
        cls.lignes = {}  # page → [inscription du 1er client, du 2e, de l'archivé]
        for code in ("CA3M", "CA3T", "CA12"):
            module = TVAModule.objects.create(annee=tva_annee, type=code)
            cls.lignes[code] = [
                TVAClientAnnee.objects.create(
                    client=Client.objects.create(nom=f"{nom} {code}", forme_juridique="SARL",
                                                 archive=archive),
                    annee=tva_annee, module=module)
                for nom, archive in (("Alpha", False), ("Beta", False), ("Archivé", True))
            ]
        for nom_module in ("URSSAF Mensuel", "URSSAF Trimestriel"):
            module = ModuleFiscal.objects.create(nom=nom_module)
            cls.lignes[nom_module] = [
                ClientModuleFiscal.objects.create(
                    client=Client.objects.create(nom=f"{nom} {nom_module}", forme_juridique="SARL",
                                                 archive=archive),
                    annee=annee, module=module)
                for nom, archive in (("Alpha", False), ("Beta", False), ("Archivé", True))
            ]
        # Un statut « Accepté » existant chez Beta (période des indicateurs)
        TVADeclaration.objects.create(tva_client_annee=cls.lignes["CA3M"][1], statut_novembre="VERT_FONCE")
        TVADeclaration.objects.create(tva_client_annee=cls.lignes["CA3T"][1], statut_t3="VERT_FONCE")
        TVADeclaration.objects.create(tva_client_annee=cls.lignes["CA12"][1], statut_acompte_2="VERT_FONCE")
        URSSAFMensuelle.objects.create(client_module=cls.lignes["URSSAF Mensuel"][1],
                                       statut_urssaf_novembre="VERT_FONCE")
        URSSAFTrimestrielle.objects.create(client_module=cls.lignes["URSSAF Trimestriel"][1],
                                           statut_urssaf_3tri="VERT_FONCE")

    def setUp(self):
        figer_la_date(self, AUJOURDHUI)
        self.client.force_login(self.staff)

    def page(self, nom):
        gestion = PAGES[nom][0]
        params = {"annee": self.annee.pk} if nom.startswith("URSSAF") else {}
        return self.client.get(reverse(gestion), params)

    def poster(self, nom, ligne, colonne, champ, valeur, avant):
        return self.client.post(reverse(PAGES[nom][1]), json.dumps(
            {"ligne": ligne.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant}),
            content_type="application/json")

    def test_pastille_sur_la_periode_des_indicateurs(self):
        for nom, (_, _, colonne, _, periode) in PAGES.items():
            with self.subTest(page=nom):
                alpha = self.lignes[nom][0]
                depart = {"clients": 2, "periode": periode, "acceptees": 1,
                          "attente_client": 0, "a_faire": 1}
                self.assertEqual(self.page(nom).context["indicateurs"], depart)

                # Orange : « En attente client » +1, « À faire » -1
                reponse = self.poster(nom, alpha, colonne, "statut", "ORANGE", "BLANC")
                self.assertEqual(reponse.status_code, 200)
                attendu = dict(depart, attente_client=1, a_faire=0)
                self.assertEqual(reponse.json()["indicateurs"], attendu)
                self.assertEqual(self.page(nom).context["indicateurs"], attendu)

                # Accepté : « Acceptées » +1, « En attente client » -1
                reponse = self.poster(nom, alpha, colonne, "statut", "VERT_FONCE", "ORANGE")
                attendu = dict(depart, acceptees=2, a_faire=0)
                self.assertEqual(reponse.json()["indicateurs"], attendu)
                self.assertEqual(self.page(nom).context["indicateurs"], attendu)

    def test_autre_periode_ou_montant_ne_changent_rien(self):
        for nom, (_, _, colonne, autre, _) in PAGES.items():
            with self.subTest(page=nom):
                alpha = self.lignes[nom][0]
                depart = self.page(nom).context["indicateurs"]
                reponse = self.poster(nom, alpha, autre, "statut", "VERT_FONCE", "BLANC")
                self.assertEqual(reponse.json()["indicateurs"], depart)
                reponse = self.poster(nom, alpha, colonne, "montant", "1240", "")
                self.assertEqual(reponse.json()["indicateurs"], depart)
                self.assertEqual(self.page(nom).context["indicateurs"], depart)

    def test_aucun_indicateur_en_cas_d_erreur_ou_de_conflit(self):
        for nom, (_, _, colonne, _, _) in PAGES.items():
            with self.subTest(page=nom):
                alpha, beta, archive = self.lignes[nom]
                refus = [
                    self.poster(nom, beta, colonne, "statut", "ORANGE", "BLANC"),   # conflit
                    self.poster(nom, alpha, colonne, "montant", "12,50", ""),       # centimes
                    self.poster(nom, archive, colonne, "statut", "ORANGE", "BLANC"),  # archivé
                ]
                self.assertEqual([r.status_code for r in refus], [409, 400, 403])
                for reponse in refus:
                    self.assertNotIn("indicateurs", reponse.json())

    def test_les_valeurs_portent_data_indicateur(self):
        for nom in PAGES:
            with self.subTest(page=nom):
                html = self.page(nom).content.decode()
                for cle, valeur in (("clients", 2), ("acceptees", 1), ("attente_client", 0),
                                    ("a_faire", 1)):
                    self.assertRegex(html, rf'<span class="kpi-value num" data-indicateur="{cle}">{valeur}</span>')

    def test_sans_periode_les_tirets_ne_sont_pas_mis_a_jour(self):
        figer_la_date(self, date(2026, 1, 15))  # aucun mois échu
        html = self.page("URSSAF Mensuel").content.decode()
        self.assertEqual(re.findall(r'data-indicateur="(\w+)"', html), ["clients"])
        reponse = self.poster("URSSAF Mensuel", self.lignes["URSSAF Mensuel"][0], "novembre",
                              "statut", "ORANGE", "BLANC")
        self.assertEqual(reponse.json()["indicateurs"], {"clients": 2})
