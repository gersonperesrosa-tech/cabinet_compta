"""Suivi comptable, page unique modifiable (phase 4.4) : page, cellules,
statut et CA lus sur le dernier suivi, anciennes adresses."""

import json
import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from dossiers.cellule import CelluleRefusee, analyser_mois
from dossiers.gestion_periodes import TRI_DATE, TRI_MOIS, valeur_tri
from dossiers.models import (
    AnneeFiscale,
    AuditLog,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    SuiviComptable,
    TVAAnnee,
    TVAClientAnnee,
    TVAModule,
)

AUJOURDHUI = date(2026, 12, 15)
CE_MOIS = date(2026, 12, 1)
MOIS_DERNIER = date(2026, 11, 1)


def aujourd_hui(jour=AUJOURDHUI):
    """Fige la date du jour (statut mensuel, année d'un nouveau suivi)."""
    return mock.patch("django.utils.timezone.localdate", return_value=jour)


class BaseSuivi(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True,
                                             first_name="Marie", last_name="Durand")
        cls.alpha = Client.objects.create(nom="alpha", numero=12, forme_juridique="SARL",
                                          module_saisie=True, periodicite="REGULIER",
                                          date_cloture="31/12", jour_echeance_tva=19)
        cls.ebene = Client.objects.create(nom="Ébénisterie", numero=3, forme_juridique="SAS",
                                          module_saisie=True)
        cls.zoe = Client.objects.create(nom="Zoé", numero=7, forme_juridique="EI",
                                        module_saisie=True)
        cls.sans_module = Client.objects.create(nom="Sans module", forme_juridique="SCI")
        cls.archive = Client.objects.create(nom="Archivé", forme_juridique="SCI",
                                            module_saisie=True, archive=True)

    def setUp(self):
        self.client.force_login(self.staff)
        patch = aujourd_hui()
        patch.start()
        self.addCleanup(patch.stop)

    def ouvrir(self):
        return self.client.get(reverse("liste_suivi_comptable"))

    def poster(self, client, colonne, champ, valeur, avant=""):
        return self.client.post(reverse("suivi_cellule"), json.dumps(
            {"ligne": client.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant}),
            content_type="application/json")

    def assert_refus(self, reponse, code, message):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        self.assertIn(message, reponse.json()["erreur"])

    def derniere_action(self):
        return AuditLog.objects.filter(app="dossiers").latest("pk").action

    def ligne(self, html, client):
        lignes = re.findall(r"<tr data-recherche=.*?</tr>", html, re.S)
        return next(l for l in lignes if f'data-ligne="{client.pk}"' in l)


# ----------------------------------------------------
#   PAGE
# ----------------------------------------------------

class PageTests(BaseSuivi):
    def test_nouveau_theme_et_clients_affiches(self):
        reponse = self.ouvrir()
        self.assertTemplateUsed(reponse, "layout/app.html")
        noms = [l["client"].nom for l in reponse.context["lignes"]]
        # Tri par nom sans accents ni majuscules ; ni archivé ni sans module.
        self.assertEqual(noms, ["alpha", "Ébénisterie", "Zoé"])
        self.assertNotContains(reponse, "Sans module")
        self.assertNotContains(reponse, "Archivé</")

    def test_colonnes_dans_l_ordre(self):
        html = self.ouvrir().content.decode()
        entetes = re.search(r"<thead>(.*?)</thead>", html, re.S).group(1)
        libelles = [re.sub(r"<[^>]+>", "", t).strip() for t in re.findall(r"<th[^>]*>(.*?)</th>", entetes, re.S)]
        self.assertEqual(libelles, [
            "Statut du suivi comptable", "N°", "Client", "Périodicité", "Forme jur.", "Clôture",
            "Régime TVA", "Éch. TVA", "MAJ compta", "Dernier mois", "Saisi par", "Vérif.",
            "CA actuel", "Commentaire", "Notes"])
        self.assertNotIn("badge", self.ligne(html, self.alpha))

    def test_valeurs_du_dernier_suivi(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2025, dernier_mois_traite="12/2025",
                                      saisi_par="Ancien", ca_actuel=Decimal("1"))
        SuiviComptable.objects.create(
            client=self.alpha, annee=2026, date_maj_compta=date(2026, 12, 3),
            dernier_mois_traite="11/2026", saisi_par="Jean", verifie=True,
            ca_actuel=Decimal("12345.50"), commentaire="À relancer",
            statut="en_cours", statut_mois=CE_MOIS)
        ligne = self.ligne(self.ouvrir().content.decode(), self.alpha)
        for attendu in ("03/12/2026", ">11/2026<", ">Jean<", "checked", "12 346",
                        'data-valeur="12345.50"', "À relancer", "is-doing", "Régulier",
                        ">19<", ">31/12<", f'href="{reverse("fiche_client", args=[self.alpha.pk])}"',
                        f'href="{reverse("client_notes", args=[self.alpha.pk])}"',
                        'title="Notes privées du client"'):
            self.assertIn(attendu, ligne)
        self.assertNotIn("Ancien", ligne)
        self.assertNotIn("REGULIER", ligne)

    def test_client_sans_suivi_ligne_vide(self):
        ligne = self.ligne(self.ouvrir().content.decode(), self.zoe)
        self.assertIn("is-todo", ligne)
        self.assertNotIn("checked", ligne)
        self.assertIn('data-cell-case data-cell-nav data-valeur=""', ligne)

    def test_mauvaise_valeur_ancienne_affichee_telle_quelle(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2026, dernier_mois_traite="062026")
        self.assertIn(">062026<", self.ligne(self.ouvrir().content.decode(), self.alpha))

    def test_regime_tva_du_dernier_inscrit(self):
        for annee, code in ((2025, "CA3M"), (2026, "CA12")):
            tva = TVAAnnee.objects.create(annee=annee)
            TVAClientAnnee.objects.create(client=self.alpha, annee=tva,
                                          module=TVAModule.objects.create(annee=tva, type=code))
        html = self.ouvrir().content.decode()
        self.assertIn(">Annuel<", self.ligne(html, self.alpha))
        self.assertIn(">—<", self.ligne(html, self.zoe))

    def test_nombre_de_requetes_fixe(self):
        def compter():
            with CaptureQueriesContext(connection) as requetes:
                self.assertEqual(self.ouvrir().status_code, 200)
            return len(requetes)
        avant = compter()
        for i in range(5):
            c = Client.objects.create(nom=f"N{i}", forme_juridique="SARL", module_saisie=True)
            SuiviComptable.objects.create(client=c, annee=2026)
            tva = TVAAnnee.objects.get_or_create(annee=2026)[0]
            TVAClientAnnee.objects.create(client=c, annee=tva,
                                          module=TVAModule.objects.get_or_create(annee=tva, type="CA3M")[0])
        self.assertEqual(compter(), avant)

    def test_ouvrir_n_ecrit_rien(self):
        self.ouvrir()
        self.assertFalse(SuiviComptable.objects.exists())

    def test_cartes_filtres(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2026, statut="termine", statut_mois=CE_MOIS)
        SuiviComptable.objects.create(client=self.ebene, annee=2026, statut="en_cours", statut_mois=CE_MOIS)
        SuiviComptable.objects.create(client=self.zoe, annee=2026, statut="termine", statut_mois=MOIS_DERNIER)
        reponse = self.ouvrir()
        self.assertEqual(reponse.context["indicateurs"],
                         {"tous": 3, "termine": 1, "en_cours": 1, "a_faire": 1})
        html = reponse.content.decode()
        self.assertEqual(html.count('data-filtre-carte="tableau-suivi"'), 4)
        self.assertRegex(html, r'data-filtre-valeur="" aria-pressed="true"')
        for cle, nombre in (("tous", 3), ("termine", 1), ("en_cours", 1), ("a_faire", 1)):
            self.assertIn(f'data-indicateur="{cle}">{nombre}<', html)
        self.assertIn('data-filtre-compte="tableau-suivi">3<', html)

    def test_tri(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2026, dernier_mois_traite="10/2026",
                                      date_maj_compta=date(2026, 3, 5), ca_actuel=Decimal("1240.50"))
        ligne = self.ligne(self.ouvrir().content.decode(), self.alpha)
        for tri in ('data-tri="2026-10"', 'data-tri="2026-03-05"', 'data-tri="1241"', 'data-tri="12-31"'):
            self.assertIn(tri, ligne)
        html = self.ouvrir().content.decode()
        entetes = re.search(r"<thead>(.*?)</thead>", html, re.S).group(1)
        self.assertEqual(entetes.count("data-tri-type"), 12)  # ni Statut, ni Vérif., ni Notes
        self.assertEqual(valeur_tri("10/2026", TRI_MOIS), "2026-10")
        self.assertEqual(valeur_tri("062026", TRI_MOIS), "062026")
        # « 11/26 » n'est pas pris pour une date de clôture (jour 11, mois 26).
        self.assertEqual(valeur_tri("11/26", TRI_MOIS), "11/26")
        self.assertEqual(valeur_tri("31/12", TRI_DATE), "12-31")


# ----------------------------------------------------
#   CELLULES
# ----------------------------------------------------

class CelluleTests(BaseSuivi):
    def suivi(self, **champs):
        return SuiviComptable.objects.create(client=self.alpha, annee=2026, **champs)

    def test_premier_enregistrement_cree_la_ligne_de_l_annee_en_cours(self):
        reponse = self.poster(self.zoe, "saisi_par", "texte", "Jean")
        self.assertTrue(reponse.json()["ok"])
        suivi = SuiviComptable.objects.get()
        self.assertEqual((suivi.client, suivi.annee, suivi.saisi_par), (self.zoe, 2026, "Jean"))
        self.assertEqual(self.derniere_action(), "Suivi comptable 2026, saisi par : (vide) → Jean")

    def test_rien_n_est_cree_si_la_valeur_ne_change_pas(self):
        for colonne, champ, valeur, avant in (
            ("statut", "statut", "a_faire", "a_faire"),
            ("saisi_par", "texte", "", ""),
            ("verifie", "case", "", ""),
            ("dernier_mois", "mois", "", ""),
        ):
            with self.subTest(colonne=colonne):
                self.assertTrue(self.poster(self.zoe, colonne, champ, valeur, avant).json()["ok"])
        self.assertFalse(SuiviComptable.objects.exists())

    def test_modifie_le_dernier_suivi(self):
        ancien = self.suivi()
        ancien.annee = 2025
        ancien.save()
        dernier = self.suivi(saisi_par="A")
        self.poster(self.alpha, "saisi_par", "texte", "B", "A")
        dernier.refresh_from_db()
        ancien.refresh_from_db()
        self.assertEqual((dernier.saisi_par, ancien.saisi_par), ("B", None))
        # Un suivi 2025 seul : c'est lui qui est modifié, pas une ligne 2026 créée.
        dernier.delete()
        self.poster(self.alpha, "saisi_par", "texte", "C", "")
        self.assertEqual(list(SuiviComptable.objects.values_list("annee", "saisi_par")), [(2025, "C")])

    def test_statut(self):
        suivi = self.suivi(statut="termine", statut_mois=MOIS_DERNIER)
        reponse = self.poster(self.alpha, "statut", "statut", "en_cours", "a_faire").json()
        self.assertEqual((reponse["valeur"], reponse["classe"], reponse["libelle"]),
                         ("en_cours", "is-doing", "En cours"))
        self.assertEqual(reponse["indicateurs"], {"tous": 3, "termine": 0, "en_cours": 1, "a_faire": 2})
        suivi.refresh_from_db()
        self.assertEqual((suivi.statut, suivi.statut_mois), ("en_cours", CE_MOIS))
        self.assertEqual(self.derniere_action(), "Suivi comptable 2026, statut : À faire → En cours")
        # Terminé le mois dernier, reposé ce mois-ci.
        suivi.statut, suivi.statut_mois = "termine", MOIS_DERNIER
        suivi.save()
        self.assertTrue(self.poster(self.alpha, "statut", "statut", "termine", "a_faire").json()["ok"])
        suivi.refresh_from_db()
        self.assertEqual((suivi.statut, suivi.statut_mois), ("termine", CE_MOIS))

    def test_statut_conflit_sur_le_statut_affiche(self):
        self.suivi(statut="termine", statut_mois=CE_MOIS)
        self.assert_refus(self.poster(self.alpha, "statut", "statut", "en_cours", "a_faire"),
                          409, "modifiée par quelqu'un d'autre")
        self.assert_refus(self.poster(self.alpha, "statut", "statut", "fini", "termine"),
                          400, "Statut inconnu")

    def test_date(self):
        suivi = self.suivi()
        reponse = self.poster(self.alpha, "maj", "date", "5/3/26").json()
        self.assertEqual((reponse["valeur"], reponse["affichage"]), ("2026-03-05", "05/03/2026"))
        self.assert_refus(self.poster(self.alpha, "maj", "date", "31/02/2026", "2026-03-05"),
                          400, "Date invalide")
        suivi.refresh_from_db()
        self.assertEqual(suivi.date_maj_compta, date(2026, 3, 5))

    def test_mois(self):
        for saisie in ("10/2026", "10/26", "102026", "10-2026", "10.2026", "10-26", "10.26"):
            with self.subTest(saisie=saisie):
                self.assertEqual(analyser_mois(saisie), "10/2026")
        self.assertEqual(analyser_mois("1/2026"), "01/2026")
        self.assertEqual(analyser_mois(" "), "")
        for saisie in ("13/2026", "0/2026", "octobre", "1/2/2026", "12026", "10/202"):
            with self.subTest(saisie=saisie), self.assertRaises(CelluleRefusee):
                analyser_mois(saisie)
        suivi = self.suivi(dernier_mois_traite="062026")
        # Conflit contrôlé sur le texte enregistré, tel quel.
        reponse = self.poster(self.alpha, "dernier_mois", "mois", "6/26", "062026").json()
        self.assertEqual((reponse["valeur"], reponse["affichage"]), ("06/2026", "06/2026"))
        suivi.refresh_from_db()
        self.assertEqual(suivi.dernier_mois_traite, "06/2026")
        self.assert_refus(self.poster(self.alpha, "dernier_mois", "mois", "13/2026", "06/2026"),
                          400, "Mois invalide")
        self.assertTrue(self.poster(self.alpha, "dernier_mois", "mois", "", "06/2026").json()["ok"])
        suivi.refresh_from_db()
        self.assertEqual(suivi.dernier_mois_traite, "")

    def test_saisi_par_jamais_rempli_automatiquement(self):
        suivi = self.suivi(saisi_par="Jean")
        self.poster(self.alpha, "saisi_par", "texte", "", "Jean")
        self.poster(self.alpha, "ca", "montant", "100")
        suivi.refresh_from_db()
        self.assertEqual(suivi.saisi_par, "")
        self.assert_refus(self.poster(self.alpha, "saisi_par", "texte", "x" * 101), 400, "100 caractères")

    def test_case(self):
        suivi = self.suivi()
        reponse = self.poster(self.alpha, "verifie", "case", "1", "").json()
        self.assertEqual(reponse["valeur"], "1")
        suivi.refresh_from_db()
        self.assertTrue(suivi.verifie)
        self.assertEqual(self.derniere_action(), "Suivi comptable 2026, vérification : décochée → cochée")
        self.assert_refus(self.poster(self.alpha, "verifie", "case", "1", ""), 409, "quelqu'un d'autre")
        self.assert_refus(self.poster(self.alpha, "verifie", "case", "oui", "1"), 400, "illisible")
        self.assertEqual(self.poster(self.alpha, "verifie", "case", "", "1").json()["valeur"], "")
        suivi.refresh_from_db()
        self.assertFalse(suivi.verifie)

    def test_ca_centimes_acceptes_affichage_en_euros_entiers(self):
        suivi = self.suivi()
        reponse = self.poster(self.alpha, "ca", "montant", "12 345,50").json()
        self.assertEqual((reponse["valeur"], reponse["affichage"]), ("12345.50", "12 346"))
        suivi.refresh_from_db()
        self.assertEqual(suivi.ca_actuel, Decimal("12345.50"))
        self.assertEqual(self.derniere_action(), "Suivi comptable 2026, CA actuel : (vide) → 12 345,50")
        self.assert_refus(self.poster(self.alpha, "ca", "montant", "1,234", "12345.50"), 400, "Montant invalide")
        self.assertTrue(self.poster(self.alpha, "ca", "montant", "", "12345.50").json()["ok"])
        suivi.refresh_from_db()
        self.assertIsNone(suivi.ca_actuel)

    def test_regle_des_montants_tva_inchangee(self):
        from dossiers.cellule import Montant
        with self.assertRaises(CelluleRefusee):
            Montant("x").lire("1 240,50")

    def test_commentaire(self):
        suivi = self.suivi(commentaire="ligne 1\r\nligne 2")
        # Ancien commentaire sur plusieurs lignes (retours Windows) : pas de faux conflit.
        self.assertTrue(self.poster(self.alpha, "commentaire", "texte", "Nouveau",
                                    "ligne 1\nligne 2").json()["ok"])
        self.assert_refus(self.poster(self.alpha, "commentaire", "texte", "x" * 501, "Nouveau"),
                          400, "500 caractères")
        suivi.refresh_from_db()
        self.assertEqual(suivi.commentaire, "Nouveau")

    def test_refus(self):
        self.assert_refus(self.poster(self.archive, "saisi_par", "texte", "X"), 403, "Client archivé")
        self.assert_refus(self.poster(self.sans_module, "saisi_par", "texte", "X"), 400, "saisie comptable")
        self.assert_refus(self.poster(self.alpha, "inconnue", "texte", "X"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.alpha, "saisi_par", "montant", "1"), 400, "illisible")
        reponse = self.client.post(reverse("suivi_cellule"), json.dumps({"ligne": 999999}),
                                   content_type="application/json")
        self.assert_refus(reponse, 404, "introuvable")
        self.assertFalse(SuiviComptable.objects.exists())

    def test_hors_cabinet_refuse(self):
        client_user = User.objects.create_user("cli", password="x")
        client_user.groups.add(Group.objects.get_or_create(name="Client")[0])
        self.client.force_login(client_user)
        reponse = self.poster(self.alpha, "saisi_par", "texte", "X")
        self.assertNotEqual(reponse.status_code, 200)
        self.assertFalse(SuiviComptable.objects.exists())

    def test_get_refuse(self):
        self.assertEqual(self.client.get(reverse("suivi_cellule")).status_code, 405)


# ----------------------------------------------------
#   STATUT ET CA LUS SUR LE DERNIER SUIVI
# ----------------------------------------------------

class DernierSuiviTests(BaseSuivi):
    def test_pages_tva_et_fiscales(self):
        # Suivi 2025 continué en décembre 2026 : statut affiché sur les pages 2026.
        SuiviComptable.objects.create(client=self.alpha, annee=2025, statut="termine", statut_mois=CE_MOIS)
        tva = TVAAnnee.objects.create(annee=2026)
        TVAClientAnnee.objects.create(client=self.alpha, annee=tva,
                                      module=TVAModule.objects.create(annee=tva, type="CA3M"))
        html = self.client.get(reverse("tva_gestion_ca3m")).content.decode()
        self.assertIn('class="suivi-doc is-done"', html)
        annee = AnneeFiscale.objects.create(annee=2026)
        ClientModuleFiscal.objects.create(client=self.alpha, annee=annee,
                                          module=ModuleFiscal.objects.create(nom="IS"))
        html = self.client.get(f"{reverse('is_gestion')}?annee={annee.pk}").content.decode()
        self.assertIn('class="suivi-doc is-done"', html)

    def test_hub_client(self):
        SuiviComptable.objects.create(client=self.alpha, annee=2025, dernier_mois_traite="12/2025")
        html = self.client.get(reverse("client_hub", args=[self.alpha.pk])).content.decode()
        self.assertIn("12/2025", html)
        self.assertIn(f'href="{reverse("liste_suivi_comptable")}"', html)

    def test_franchise_ca_du_dernier_suivi(self):
        tva = TVAAnnee.objects.create(annee=2026)
        TVAClientAnnee.objects.create(client=self.alpha, annee=tva,
                                      module=TVAModule.objects.create(annee=tva, type="FR"))
        SuiviComptable.objects.create(client=self.alpha, annee=2025, ca_actuel=Decimal("999"))
        reponse = self.client.get(reverse("tva_gestion_fr_exo"))
        self.assertEqual(reponse.context["listes"][0]["lignes"][0]["ca"], "999")

    def test_tableau_de_bord(self):
        Client.objects.filter(pk__in=[self.alpha.pk, self.zoe.pk]).update(periodicite="MENSUEL")
        SuiviComptable.objects.create(client=self.alpha, annee=2025, statut="termine", statut_mois=CE_MOIS)
        SuiviComptable.objects.create(client=self.zoe, annee=2026, statut="en_cours", statut_mois=CE_MOIS)
        contexte = self.client.get(reverse("user_space")).context
        self.assertEqual((contexte["kpi_terminees"], contexte["kpi_en_cours"]), (1, 1))


# ----------------------------------------------------
#   ANCIENNES ADRESSES ET LIENS
# ----------------------------------------------------

class AnciennesAdressesTests(BaseSuivi):
    def test_301_vers_la_page(self):
        for chemin in (f"/dossiers/suivi-comptable/{self.alpha.pk}/2026/",
                       f"/dossiers/client/{self.alpha.pk}/suivi-comptable/2026/"):
            with self.subTest(chemin=chemin):
                reponse = self.client.get(chemin)
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"], reverse("liste_suivi_comptable"))
        self.assertFalse(SuiviComptable.objects.exists())

    def test_fiche_client_mene_a_la_page(self):
        html = self.client.get(reverse("fiche_client", args=[self.alpha.pk])).content.decode()
        self.assertIn(f'href="{reverse("liste_suivi_comptable")}"', html)
