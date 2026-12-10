"""TVS, DES/DEB et Dividendes au nouveau thème (phase 4.3c), et cellule Date.

Même construction que l'IS (GESTIONS_FISCALES, fiscal_cellule), sans
indicateurs. TVS : détail des véhicules déplié sous le client, saisi par
cellule (sous_ligne), boutons « Ajouter un véhicule » et « Supprimer ».
"""

import json
import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.cellule import CelluleRefusee, Date, analyser_date
from dossiers.models import (
    AnneeFiscale,
    AuditLog,
    Client,
    ClientModuleFiscal,
    DESDEBDeclaration,
    DividendesDeclaration,
    ModuleFiscal,
    SeuilFiscal,
    TVSDeclaration,
    TVSVehicule,
)
from dossiers.test_tva_ca3m import figer_la_date

AUJOURDHUI = date(2026, 12, 7)


# ----------------------------------------------------
#   CELLULE DATE
# ----------------------------------------------------

class DateTests(SimpleTestCase):
    def test_formats_acceptes(self):
        for saisie, attendu in (
            ("15/03/2026", date(2026, 3, 15)),
            ("5/3/2026", date(2026, 3, 5)),
            ("05/3/2026", date(2026, 3, 5)),
            ("15/03/26", date(2026, 3, 15)),
            ("1/1/00", date(2000, 1, 1)),
            ("  29/02/2028 ", date(2028, 2, 29)),
        ):
            with self.subTest(saisie=saisie):
                self.assertEqual(analyser_date(saisie), attendu)

    def test_vide(self):
        self.assertIsNone(analyser_date(""))
        self.assertIsNone(analyser_date("   "))

    def test_formats_refuses(self):
        for saisie in ("2026-03-15", "15.03.2026", "15-03-2026", "15/03", "15/03/2026 10h",
                       "31/02/2026", "29/02/2027", "15/13/2026", "0/03/2026", "15/03/226",
                       "15/03/1850", "abc", "15 mars 2026"):
            with self.subTest(saisie=saisie):
                with self.assertRaises(CelluleRefusee) as erreur:
                    analyser_date(saisie)
                self.assertIn("Date invalide : jj/mm/aaaa", erreur.exception.message)

    def test_description(self):
        description = Date("date_achat")
        self.assertEqual(description.lire_avant("2026-03-15"), date(2026, 3, 15))
        self.assertIsNone(description.lire_avant(""))
        with self.assertRaises(CelluleRefusee):
            description.lire_avant("15/03/2026")
        self.assertEqual(description.reponse(date(2026, 3, 5)),
                         {"valeur": "2026-03-05", "affichage": "05/03/2026"})
        self.assertEqual(description.reponse(None), {"valeur": "", "affichage": ""})
        self.assertEqual(description.afficher(date(2026, 3, 5)), "05/03/2026")


# ----------------------------------------------------
#   BASE COMMUNE
# ----------------------------------------------------

def photo_sans_journal():
    """Le contenu de la base, sans le journal d'audit (le middleware y inscrit
    chaque POST) ni les comptes (dernière connexion)."""
    photo = photo_de_la_base()
    photo.pop("dossiers.AuditLog")
    photo.pop("auth.User")
    return photo


class BaseDeclarations(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        cls.annee = AnneeFiscale.objects.create(annee=2026)
        cls.n_1 = AnneeFiscale.objects.create(annee=2025)
        cls.modules = {nom: ModuleFiscal.objects.create(nom=nom) for nom in ("TVS", "DESDEB", "Dividendes", "IS")}
        cls.alpha = Client.objects.create(nom="Alpha", forme_juridique="SARL", numero=101)
        cls.beta = Client.objects.create(nom="beta", forme_juridique="SARL", numero=102)
        cls.eta = Client.objects.create(nom="Éta", forme_juridique="SARL", numero=105)
        cls.delta = Client.objects.create(nom="Delta", forme_juridique="SARL", numero=104, archive=True)
        cls.cms = {}
        for nom in ("TVS", "DESDEB", "Dividendes"):
            for client in (cls.alpha, cls.beta, cls.eta, cls.delta):
                cls.cms[nom, client.nom] = cls.inscrire(nom, client)

    @classmethod
    def inscrire(cls, module, client, annee=None):
        return ClientModuleFiscal.objects.create(
            client=client, module=cls.modules[module], annee=annee or cls.annee)

    def setUp(self):
        figer_la_date(self, AUJOURDHUI)
        patch = mock.patch("dossiers.views.fiscal_gestion.timezone.localdate", return_value=AUJOURDHUI)
        patch.start()
        self.addCleanup(patch.stop)
        self.client.force_login(self.staff)

    def ouvrir(self, nom, annee=None, **parametres):
        """Ouvre la page et vérifie qu'elle n'écrit rien (journal d'audit excepté)."""
        avant = photo_de_la_base()
        reponse = self.client.get(reverse(nom), {"annee": (annee or self.annee).pk, **parametres})
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(apres, avant)
        return reponse

    def html(self, nom, annee=None, **parametres):
        return re.sub(r"\s+", " ", self.ouvrir(nom, annee, **parametres).content.decode())

    def ligne(self, html, nom):
        """La ligne du client (sans son détail déplié)."""
        (ligne,) = re.findall(rf'<tr data-recherche="{nom} .*?</tr>', html)
        return ligne

    def detail(self, html, cm):
        return re.search(rf'<tr class="ligne-detail" id="detail-{cm.pk}".*?</table>.*?</tr>', html).group()

    def cellule(self, ligne, colonne):
        return re.search(rf'<td[^>]*data-colonne="{colonne}".*?</td>', ligne).group()

    def entetes(self, html):
        thead = re.search(r"<thead>.*?</thead>", html).group()
        return [re.sub(r"<.*?>", "", th).strip() for th in re.findall(r"<th.*?</th>", thead)]

    def poster(self, cm, colonne, champ, valeur, avant="", **autres):
        return self.client.post(reverse("fiscal_cellule"), json.dumps(
            {"ligne": cm.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant, **autres}),
            content_type="application/json")

    def assert_refus(self, reponse, code, message):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        self.assertIn(message, reponse.json()["erreur"])


SANS_NOM = ["Statut du suivi comptable", "N°", "Client"]
PAGES = (("tvs_gestion", TVSDeclaration), ("desdeb_gestion", DESDEBDeclaration),
         ("dividendes_gestion", DividendesDeclaration))


# ----------------------------------------------------
#   COMMUN AUX TROIS PAGES
# ----------------------------------------------------

class PagesTests(BaseDeclarations):
    def test_colonnes(self):
        self.assertEqual(self.entetes(self.html("tvs_gestion")), SANS_NOM + [
            "TVS N‑1", "Véhicules", "Formulaire", "Total TVS"])
        self.assertEqual(self.entetes(self.html("desdeb_gestion")), SANS_NOM + [
            "Responsable", "Retour client", "Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.",
            "Août", "Sept.", "Oct.", "Nov.", "Déc."])
        self.assertEqual(self.entetes(self.html("dividendes_gestion")), SANS_NOM + [
            "Nom", "Montant", "Date de paiement", "Année", "2777D", "2561", "Commentaire"])

    def test_theme_aucune_ligne_creee_pas_d_indicateurs(self):
        for nom, modele in PAGES:
            with self.subTest(page=nom):
                reponse = self.ouvrir(nom)
                self.assertTemplateUsed(reponse, "layout/app.html")
                self.assertFalse(modele.objects.exists())
                html = reponse.content.decode()
                for absent in ('class="kpi', "data-indicateur", "data-cell-initiales", "Valider",
                               "Échéance", "bootstrap"):
                    self.assertNotIn(absent, html)
        self.assertFalse(TVSVehicule.objects.exists())

    def test_tri_sans_accents_statut_et_nom(self):
        for nom, _ in PAGES:
            with self.subTest(page=nom):
                html = self.html(nom)
                # Delta (archivé) : tableau des archivés, sous le principal (4.5b).
                self.assertEqual(re.findall(r'data-recherche="(\w+) ', html), ["Alpha", "beta", "Éta", "Delta"])
                ligne = self.ligne(html, "Alpha")
                self.assertRegex(ligne, r'^<tr[^>]*> <td class="col-fixe center"[^>]*><span class="status')
                self.assertIn(f'href="{reverse("fiche_client", args=[self.alpha.pk])}"', ligne)

    def test_pastilles_sept_statuts_blanc_a_faire(self):
        DividendesDeclaration.objects.create(client_module=self.cms["Dividendes", "Alpha"],
                                             statut_2777d="ROUGE", statut_2561=None)
        for nom, _ in PAGES:
            with self.subTest(page=nom):
                html = self.html(nom)
                palette = re.search(r'<div class="cell-palette" id="palette-statuts".*?</div>', html).group()
                self.assertEqual(re.findall(r'data-valeur="(\w+)"', palette),
                                 ["BLANC", "ORANGE", "JAUNE", "VERT_CLAIR", "VERT_FONCE", "ROUGE", "NA"])
                self.assertIn("Rejeté", html)  # légende
        ligne = self.ligne(self.html("dividendes_gestion"), "Alpha")
        self.assertIn('title="Rejeté"', self.cellule(ligne, "2777d"))
        self.assertIn('title="À faire"', self.cellule(ligne, "2561"))

    def test_client_archive_lecture_seule(self):
        for nom, _ in PAGES:
            with self.subTest(page=nom):
                html = self.html(nom)
                ligne = self.ligne(html, "Delta")
                self.assertIn('class="is-archived"', ligne)
                self.assertNotIn("Archivé</span>", ligne)   # le titre du tableau le dit (4.5b)
                self.assertIn(ligne, html.split('<details class="archives">')[1])
                self.assertNotIn("data-cell ", ligne)
                self.assertNotIn("<a href", ligne)

    def test_reserve_au_cabinet(self):
        client_user = User.objects.create_user("alpha", password="x")
        client_user.groups.add(Group.objects.create(name="Client"))
        partenaire = User.objects.create_user("partenaire", password="x")
        partenaire.groups.add(Group.objects.create(name="Partenaire"))
        cm = self.cms["TVS", "Alpha"]
        vehicule = TVSVehicule.objects.create(declaration=TVSDeclaration.objects.create(client_module=cm))
        avant = photo_sans_journal()
        for user in (client_user, partenaire):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                for nom, _ in PAGES:
                    self.assertNotEqual(self.client.get(reverse(nom)).status_code, 200)
                self.assertNotEqual(self.poster(cm, "total", "montant", "5").status_code, 200)
                self.assertNotEqual(self.poster(cm, "marque", "texte", "X", sous_ligne=vehicule.pk).status_code,
                                    200)
                self.client.post(reverse("tvs_vehicule_ajouter", args=[cm.pk]))
                self.client.post(reverse("tvs_vehicule_supprimer", args=[vehicule.pk]))
        self.assertEqual(photo_sans_journal(), avant)

    def test_conflit(self):
        cm = self.cms["DESDEB", "Alpha"]
        DESDEBDeclaration.objects.create(client_module=cm, ref_mars="R1", statut_mars="JAUNE")
        self.assert_refus(self.poster(cm, "mars", "texte", "R2", avant=""), 409, "modifiée")
        self.assert_refus(self.poster(cm, "mars", "statut", "VERT_FONCE", avant="BLANC"), 409, "modifiée")
        self.assertEqual(self.poster(cm, "mars", "texte", "R2", avant="R1").status_code, 200)
        cm = self.cms["Dividendes", "Alpha"]
        DividendesDeclaration.objects.create(client_module=cm, date_2561=date(2026, 5, 1))
        self.assert_refus(self.poster(cm, "2561", "date", "02/05/2026", avant=""), 409, "modifiée")
        self.assertEqual(self.poster(cm, "2561", "date", "02/05/2026", avant="2026-05-01").status_code, 200)

    def test_client_archive_refuse(self):
        for module, colonne, champ in (("TVS", "total", "montant"), ("DESDEB", "mars", "texte"),
                                       ("Dividendes", "date_paiement", "date")):
            with self.subTest(module=module):
                self.assert_refus(self.poster(self.cms[module, "Delta"], colonne, champ, "01/01/2026"), 403,
                                  "Client archivé")
        for _, modele in PAGES:
            self.assertFalse(modele.objects.exists())

    def test_refus_divers(self):
        self.assert_refus(self.poster(self.cms["TVS", "Alpha"], "janvier", "montant", "5"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["TVS", "Alpha"], "soumis", "texte", "5"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["DESDEB", "Alpha"], "mars", "montant", "5"), 400,
                          "Requête illisible")
        self.assert_refus(self.poster(self.cms["DESDEB", "Alpha"], "mars", "statut", "VIOLET"), 400,
                          "Statut inconnu")
        self.assert_refus(self.poster(self.cms["Dividendes", "Alpha"], "statut", "statut", "JAUNE"), 400,
                          "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["Dividendes", "Alpha"], "date_paiement", "date", "31/02/2026"),
                          400, "Date invalide")
        # Une colonne de véhicule sans sous_ligne, ou une sous_ligne hors TVS
        self.assert_refus(self.poster(self.cms["TVS", "Alpha"], "marque", "texte", "X"), 400, "Colonne inconnue")
        self.assert_refus(self.poster(self.cms["DESDEB", "Alpha"], "marque", "texte", "X", sous_ligne=1), 400,
                          "Requête illisible")
        for _, modele in PAGES:
            self.assertFalse(modele.objects.exists())

    def test_pas_d_indicateurs_dans_la_reponse(self):
        reponse = self.poster(self.cms["DESDEB", "Alpha"], "mars", "statut", "VERT_FONCE", avant="BLANC")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("indicateurs", reponse.json())


# ----------------------------------------------------
#   TVS
# ----------------------------------------------------

class TVSTests(BaseDeclarations):
    def test_n_1_calcule_puis_saisi_sans_seuil(self):
        SeuilFiscal.objects.create(module="TVS", code="N_1", valeur=10)
        precedent = self.inscrire("TVS", self.alpha, self.n_1)
        TVSDeclaration.objects.create(client_module=precedent, total_tvs="1 234,00 €")
        cellule = self.cellule(self.ligne(self.html("tvs_gestion"), "Alpha"), "n_1")
        self.assertIn("cell-calcule", cellule)
        self.assertIn('title="Calculé : total TVS 2025"', cellule)
        self.assertIn(">1 234<", cellule)
        self.assertIn('data-valeur=""', cellule)
        self.assertNotIn("is-seuil", cellule)
        self.assertNotIn("data-cell-seuil", cellule)
        self.assertFalse(TVSDeclaration.objects.filter(client_module=self.cms["TVS", "Alpha"]).exists())

        cm = self.cms["TVS", "Alpha"]
        donnees = self.poster(cm, "n_1", "montant", "N/A").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"], donnees["libre"], donnees["seuil"]),
                         ("N/A", "N/A", True, False))
        cellule = self.cellule(self.ligne(self.html("tvs_gestion"), "Alpha"), "n_1")
        self.assertNotIn("cell-calcule", cellule)
        self.assertIn('data-valeur="N/A"', cellule)
        # Effacer fait revenir le calcul
        self.poster(cm, "n_1", "montant", "", avant="N/A")
        self.assertEqual(TVSDeclaration.objects.get(client_module=cm).tvs_n_1, "")
        self.assertIn("cell-calcule", self.cellule(self.ligne(self.html("tvs_gestion"), "Alpha"), "n_1"))

    def test_total_saisi_et_pastille(self):
        cm = self.cms["TVS", "Alpha"]
        donnees = self.poster(cm, "total", "montant", "391+413").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"], donnees["titre"]),
                         ("391+413", "804", "Saisi : 391+413"))
        self.poster(cm, "total", "statut", "VERT_FONCE", avant="BLANC")
        declaration = TVSDeclaration.objects.get(client_module=cm)
        self.assertEqual((declaration.total_tvs, declaration.statut_tvs), ("391+413", "VERT_FONCE"))
        html = self.html("tvs_gestion")
        self.assertIn('<th class="num col-total col-largeur"', html)
        cellule = self.cellule(self.ligne(html, "Alpha"), "total")
        self.assertIn("col-total", cellule)
        self.assertIn(">804<", cellule)
        self.assertIn('class="dot cell-dot accepte"', cellule)
        self.assertEqual(AuditLog.objects.filter(action__startswith="TVS 2026, Total TVS").count(), 2)

    def test_champs_plus_affiches(self):
        cm = self.cms["TVS", "Alpha"]
        declaration = TVSDeclaration.objects.create(client_module=cm, soumis_tvs_n=True,
                                                    commentaire_global="Global")
        TVSVehicule.objects.create(declaration=declaration, statut_tvs="ROUGE")
        html = self.html("tvs_gestion")
        for absent in ("Soumis", "Global", "Rejeté</"):
            self.assertNotIn(absent, html.split("</thead>", 1)[1].split('<div class="card-foot">')[0])

    def test_resume_des_vehicules_et_detail(self):
        cm = self.cms["TVS", "Alpha"]
        declaration = TVSDeclaration.objects.create(client_module=cm)
        TVSVehicule.objects.create(declaration=declaration, immatriculation="AB-123-CD", marque="Peugeot",
                                   date_achat=date(2024, 3, 5), montant_tvs="1200",
                                   commentaire="Un commentaire " * 10)
        TVSVehicule.objects.create(declaration=declaration)
        html = self.html("tvs_gestion")
        cellule = re.search(r'<td[^>]*> <span class="cell-resume">.*?</td>', self.ligne(html, "Alpha")).group()
        self.assertIn("2 véhicules · AB-123-CD, sans immatriculation", cellule)
        self.assertIn('title="2 véhicules : AB-123-CD, sans immatriculation"', cellule)
        self.assertIn(f'data-deplier="detail-{cm.pk}"', cellule)
        self.assertIn('aria-expanded="false"', cellule)
        detail = self.detail(html, cm)
        self.assertIn(" hidden>", detail.split(">")[0] + ">")
        self.assertEqual(self.entetes(detail), [
            "Marque", "Modèle", "Immatriculation", "Date d&#x27;achat", "Date de cession", "Puissance fiscale",
            "Montant", "Commentaire", "Supprimer"])
        self.assertIn('data-saisie="date" data-valeur="2024-03-05"', detail)
        self.assertIn(">05/03/2024<", detail)
        self.assertEqual(detail.count("data-sous-ligne="), 16)
        self.assertIn('title="Un commentaire Un commentaire', detail)
        self.assertIn("Ajouter un véhicule", detail)
        self.assertIn("data-confirmer=", detail)
        # Ouvert après un ajout ou une suppression (?detail=)
        html = self.html("tvs_gestion", detail=cm.pk)
        self.assertNotIn(" hidden>", self.detail(html, cm).split(">")[0] + ">")
        self.assertIn('aria-expanded="true"', self.ligne(html, "Alpha"))
        # Client sans véhicule : « Aucun véhicule » et le bouton pour en ajouter
        self.assertIn("Aucun véhicule", self.ligne(html, "beta"))

    def test_ajouter_un_vehicule(self):
        cm = self.cms["TVS", "Alpha"]
        reponse = self.client.post(reverse("tvs_vehicule_ajouter", args=[cm.pk]))
        self.assertRedirects(reponse, f'{reverse("tvs_gestion")}?annee={self.annee.pk}&detail={cm.pk}#detail-{cm.pk}',
                             fetch_redirect_response=False)
        declaration = TVSDeclaration.objects.get(client_module=cm)
        self.client.post(reverse("tvs_vehicule_ajouter", args=[cm.pk]))
        self.assertEqual(TVSDeclaration.objects.count(), 1)
        self.assertEqual(declaration.vehicules.count(), 2)
        self.assertEqual(AuditLog.objects.filter(action="TVS 2026, véhicule ajouté", client=self.alpha).count(), 2)
        # Pas une inscription TVS → 404
        self.assertEqual(self.client.post(
            reverse("tvs_vehicule_ajouter", args=[self.cms["DESDEB", "Alpha"].pk])).status_code, 404)

    def test_supprimer_un_vehicule(self):
        cm = self.cms["TVS", "Alpha"]
        declaration = TVSDeclaration.objects.create(client_module=cm, total_tvs="500")
        garde = TVSVehicule.objects.create(declaration=declaration, immatriculation="GA-000-RD")
        supprime = TVSVehicule.objects.create(declaration=declaration, immatriculation="SU-111-PP",
                                              montant_tvs="300")
        reponse = self.client.post(reverse("tvs_vehicule_supprimer", args=[supprime.pk]))
        self.assertRedirects(reponse, f'{reverse("tvs_gestion")}?annee={self.annee.pk}&detail={cm.pk}#detail-{cm.pk}',
                             fetch_redirect_response=False)
        self.assertEqual(list(TVSVehicule.objects.all()), [garde])
        self.assertEqual(TVSDeclaration.objects.get().total_tvs, "500")
        log = AuditLog.objects.get(action="TVS 2026, véhicule SU-111-PP supprimé")
        self.assertEqual(log.metadata["donnees"]["montant_tvs"], "300")
        self.assertEqual(self.client.post(reverse("tvs_vehicule_supprimer", args=[supprime.pk])).status_code, 404)

    def test_cellules_vehicule_sans_suppression_recreation(self):
        cm = self.cms["TVS", "Alpha"]
        declaration = TVSDeclaration.objects.create(client_module=cm)
        v1 = TVSVehicule.objects.create(declaration=declaration, marque="Renault", immatriculation="AA-111-AA")
        v2 = TVSVehicule.objects.create(declaration=declaration, marque="Peugeot", immatriculation="BB-222-BB",
                                        montant_tvs="100")
        photo_v1 = TVSVehicule.objects.filter(pk=v1.pk).values().get()

        donnees = self.poster(cm, "immatriculation", "texte", "CC-333-CC", avant="BB-222-BB",
                              sous_ligne=v2.pk).json()
        self.assertTrue(donnees["ok"])
        self.assertEqual(donnees["dependants"]["vehicules"]["affichage"], "2 véhicules · AA-111-AA, CC-333-CC")
        donnees = self.poster(cm, "date_achat", "date", "5/3/26", sous_ligne=v2.pk).json()
        self.assertEqual((donnees["valeur"], donnees["affichage"]), ("2026-03-05", "05/03/2026"))
        self.poster(cm, "date_cession", "date", "31/12/2026", sous_ligne=v2.pk)
        donnees = self.poster(cm, "montant", "montant", "1 200 €", avant="100", sous_ligne=v2.pk).json()
        self.assertEqual(donnees["affichage"], "1 200")
        self.poster(cm, "marque", "texte", "Citroën", avant="Peugeot", sous_ligne=v2.pk)
        self.poster(cm, "modele", "texte", "C3", sous_ligne=v2.pk)
        self.poster(cm, "puissance", "texte", "5 CV", sous_ligne=v2.pk)
        self.poster(cm, "commentaire", "texte", "Vendu en fin d'année", sous_ligne=v2.pk)

        v2.refresh_from_db()
        self.assertEqual(
            (v2.marque, v2.modele, v2.immatriculation, v2.date_achat, v2.date_cession,
             v2.puissance_fiscale, v2.montant_tvs, v2.commentaire),
            ("Citroën", "C3", "CC-333-CC", date(2026, 3, 5), date(2026, 12, 31), "5 CV", "1 200 €",
             "Vendu en fin d'année"))
        # Mêmes véhicules (mêmes id), l'autre véhicule n'a pas bougé
        self.assertEqual(sorted(TVSVehicule.objects.values_list("pk", flat=True)), sorted([v1.pk, v2.pk]))
        self.assertEqual(TVSVehicule.objects.filter(pk=v1.pk).values().get(), photo_v1)
        self.assertTrue(AuditLog.objects.filter(
            action="TVS 2026, véhicule CC-333-CC, date d'achat : (vide) → 05/03/2026").exists())
        # Effacer une date
        self.poster(cm, "date_achat", "date", "", avant="2026-03-05", sous_ligne=v2.pk)
        v2.refresh_from_db()
        self.assertIsNone(v2.date_achat)

    def test_refus_vehicule(self):
        cm = self.cms["TVS", "Alpha"]
        autre = TVSVehicule.objects.create(
            declaration=TVSDeclaration.objects.create(client_module=self.cms["TVS", "beta"]))
        # Véhicule d'un autre client
        self.assert_refus(self.poster(cm, "marque", "texte", "X", sous_ligne=autre.pk), 404, "n'existe plus")
        # Véhicule supprimé entre-temps : jamais recréé
        v = TVSVehicule.objects.create(declaration=TVSDeclaration.objects.create(client_module=cm))
        pk = v.pk
        v.delete()
        self.assert_refus(self.poster(cm, "marque", "texte", "X", sous_ligne=pk), 404, "n'existe plus")
        self.assertFalse(TVSVehicule.objects.filter(pk=pk).exists())
        v = TVSVehicule.objects.create(declaration=TVSDeclaration.objects.get(client_module=cm))
        self.assert_refus(self.poster(cm, "date_achat", "date", "2026-03-05", sous_ligne=v.pk), 400,
                          "Date invalide")
        self.assert_refus(self.poster(cm, "immatriculation", "texte", "X" * 51, sous_ligne=v.pk), 400,
                          "50 caractères maximum")
        self.assert_refus(self.poster(cm, "statut", "statut", "ROUGE", sous_ligne=v.pk), 400, "Colonne inconnue")
        self.assert_refus(self.poster(cm, "marque", "texte", "X", sous_ligne="abc"), 400, "Requête illisible")

    def test_client_archive(self):
        cm = self.cms["TVS", "Delta"]
        vehicule = TVSVehicule.objects.create(
            declaration=TVSDeclaration.objects.create(client_module=cm), marque="Renault",
            date_achat=date(2025, 1, 2))
        avant = photo_sans_journal()
        self.assert_refus(self.poster(cm, "marque", "texte", "X", sous_ligne=vehicule.pk), 403, "Client archivé")
        reponse = self.client.post(reverse("tvs_vehicule_ajouter", args=[cm.pk]), follow=True)
        self.assertContains(reponse, "Client archivé")
        self.client.post(reverse("tvs_vehicule_supprimer", args=[vehicule.pk]))
        self.assertEqual(photo_sans_journal(), avant)
        # Détail en lecture seule : ni cellule modifiable, ni bouton
        html = self.html("tvs_gestion", detail=cm.pk)
        detail = self.detail(html, cm)
        self.assertIn("Renault", detail)
        self.assertIn("02/01/2025", detail)
        for absent in ("data-cell ", "<form", "Ajouter", "Supprimer"):
            self.assertNotIn(absent, detail)
        self.assertIn("data-deplier", self.ligne(html, "Delta"))


# ----------------------------------------------------
#   DES/DEB
# ----------------------------------------------------

class DESDEBTests(BaseDeclarations):
    def test_reference_et_pastille(self):
        cm = self.cms["DESDEB", "Alpha"]
        donnees = self.poster(cm, "mars", "texte", "  DEB-2026-03 ").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"]), ("DEB-2026-03", "DEB-2026-03"))
        self.poster(cm, "mars", "statut", "ROUGE", avant="BLANC")
        declaration = DESDEBDeclaration.objects.get(client_module=cm)
        self.assertEqual((declaration.ref_mars, declaration.statut_mars), ("DEB-2026-03", "ROUGE"))
        self.assertIsNone(declaration.ref_avril)
        cellule = self.cellule(self.ligne(self.html("desdeb_gestion"), "Alpha"), "mars")
        self.assertIn(">DEB-2026-03<", cellule)
        self.assertIn('class="dot cell-dot rejete"', cellule)
        self.assertTrue(AuditLog.objects.filter(
            action="DESDEB 2026, mars, référence : (vide) → DEB-2026-03").exists())
        self.assert_refus(self.poster(cm, "avril", "texte", "x" * 256), 400, "255 caractères maximum")

    def test_responsable_et_retour_client_texte_libre(self):
        cm = self.cms["DESDEB", "Alpha"]
        self.assertTrue(self.poster(cm, "responsable", "texte", "Jean-Baptiste Martin").json()["ok"])
        self.assertTrue(self.poster(cm, "retour_client", "texte", "Reçu le 12/03, manque mars").json()["ok"])
        declaration = DESDEBDeclaration.objects.get(client_module=cm)
        self.assertEqual((declaration.responsable, declaration.retour_client),
                         ("Jean-Baptiste Martin", "Reçu le 12/03, manque mars"))
        ligne = self.ligne(self.html("desdeb_gestion"), "Alpha")
        self.assertIn(">Jean-Baptiste Martin<", self.cellule(ligne, "responsable"))
        self.assert_refus(self.poster(cm, "responsable", "texte", "x" * 256), 400, "255 caractères maximum")

    def test_mois_en_cours_mis_en_avant(self):
        html = self.html("desdeb_gestion")
        self.assertRegex(html, r'<th class=" ?is-current col-largeur" style="--w: 130px" title="Décembre"[^>]*>'
                               r'<button type="button" class="th-tri">Déc.<')
        self.assertIn("is-current", self.cellule(self.ligne(html, "Alpha"), "decembre"))
        self.assertNotIn("is-current", self.cellule(self.ligne(html, "Alpha"), "novembre"))
        self.assertNotIn("is-current", self.html("desdeb_gestion", self.n_1))


# ----------------------------------------------------
#   DIVIDENDES
# ----------------------------------------------------

class DividendesTests(BaseDeclarations):
    def test_montant_zero_vide(self):
        cm = self.cms["Dividendes", "Alpha"]
        DividendesDeclaration.objects.create(client_module=cm, nom="Associé A")
        cellule = self.cellule(self.ligne(self.html("dividendes_gestion"), "Alpha"), "montant")
        self.assertIn('data-valeur=""', cellule)
        self.assertNotIn(">0<", cellule)
        # Effacer un 0 ne change rien
        self.assertEqual(self.poster(cm, "montant", "montant", "", avant="").json()["valeur"], "")
        self.assertFalse(AuditLog.objects.filter(action__contains="montant").exists())
        donnees = self.poster(cm, "montant", "montant", "15 000 €").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"]), ("15000", "15 000"))
        # Effacer : 0 en base (le champ n'est jamais vide), affiché vide
        donnees = self.poster(cm, "montant", "montant", "", avant="15000").json()
        self.assertEqual((donnees["valeur"], donnees["affichage"]), ("", ""))
        self.assertEqual(DividendesDeclaration.objects.get().montant, Decimal(0))
        self.assert_refus(self.poster(cm, "montant", "montant", "1 500,50"), 400, "euros entiers")
        # Effacer sans déclaration : rien n'est créé
        self.poster(self.cms["Dividendes", "beta"], "montant", "montant", "")
        self.assertEqual(DividendesDeclaration.objects.count(), 1)

    def test_ancien_montant_a_centimes(self):
        DividendesDeclaration.objects.create(client_module=self.cms["Dividendes", "Alpha"],
                                             montant=Decimal("1500.50"))
        cellule = self.cellule(self.ligne(self.html("dividendes_gestion"), "Alpha"), "montant")
        self.assertIn('data-valeur="1500.50"', cellule)
        self.assertIn(">1 500,50<", cellule)

    def test_dates_pastilles_textes(self):
        cm = self.cms["Dividendes", "Alpha"]
        self.poster(cm, "nom", "texte", "Associé A")
        self.poster(cm, "date_paiement", "date", "15/06/2026")
        self.poster(cm, "annee", "texte", "2025")
        self.poster(cm, "2777d", "date", "15/07/26")
        self.poster(cm, "2777d", "statut", "VERT_FONCE", avant="BLANC")
        self.poster(cm, "2561", "statut", "NA", avant="BLANC")
        self.poster(cm, "commentaire", "texte", "Versé en deux fois")
        d = DividendesDeclaration.objects.get()
        self.assertEqual(
            (d.nom, d.date_paiement, d.annee_versement, d.date_2777d, d.statut_2777d, d.statut_2561,
             d.date_2561, d.commentaires),
            ("Associé A", date(2026, 6, 15), "2025", date(2026, 7, 15), "VERT_FONCE", "NA", None,
             "Versé en deux fois"))
        ligne = self.ligne(self.html("dividendes_gestion"), "Alpha")
        self.assertIn(">15/06/2026<", self.cellule(ligne, "date_paiement"))
        cellule = self.cellule(ligne, "2777d")
        self.assertIn(">15/07/2026<", cellule)
        self.assertIn('class="dot cell-dot accepte"', cellule)
        self.assertIn('data-saisie="date" data-valeur="2026-07-15"', cellule)
        self.assertTrue(AuditLog.objects.filter(action="Dividendes 2026, 2777D, date : (vide) → 15/07/2026").exists())
        self.assert_refus(self.poster(cm, "annee", "texte", "2025-2026 x"), 400, "10 caractères maximum")

    def test_commentaire(self):
        cm = self.cms["Dividendes", "Alpha"]
        long = "Ancien commentaire. " * 40
        DividendesDeclaration.objects.create(client_module=cm, commentaires=long)
        cellule = self.cellule(self.ligne(self.html("dividendes_gestion"), "Alpha"), "commentaire")
        self.assertIn(f'title="{long.strip()}', cellule.replace("  ", " "))
        self.assert_refus(self.poster(cm, "commentaire", "texte", "x" * 501, avant=long), 400,
                          "500 caractères maximum")
        self.assertTrue(self.poster(cm, "commentaire", "texte", "Court", avant=long).json()["ok"])

    def test_statut_dividendes_ni_affiche_ni_ecrit(self):
        cm = self.cms["Dividendes", "Alpha"]
        DividendesDeclaration.objects.create(client_module=cm, statut_dividendes="JAUNE")
        self.assertNotIn("Envoyé client</", self.ligne(self.html("dividendes_gestion"), "Alpha"))
        self.poster(cm, "nom", "texte", "Associé A")
        self.poster(cm, "2561", "statut", "ORANGE", avant="BLANC")
        self.assertEqual(DividendesDeclaration.objects.get().statut_dividendes, "JAUNE")


# ----------------------------------------------------
#   ANCIENNES ADRESSES ET LIENS
# ----------------------------------------------------

class AdressesEtLiensTests(BaseDeclarations):
    def test_nouvelles_adresses(self):
        self.assertEqual(reverse("tvs_gestion"), "/dossiers/tvs/gestion/")
        self.assertEqual(reverse("desdeb_gestion"), "/dossiers/desdeb/gestion/")
        self.assertEqual(reverse("dividendes_gestion"), "/dossiers/dividendes/gestion/")

    def test_anciennes_pages_de_gestion(self):
        for ancienne, nouvelle, chemin in (
            ("tvs_ancienne_adresse", "tvs_gestion", "/dossiers/tvs/gestion/"),
            ("desdeb_ancienne_adresse", "desdeb_gestion", "/dossiers/desdebs/gestion/"),
            ("dividendes_ancienne_adresse", "dividendes_gestion", "/dossiers/dividendes/gestion/"),
        ):
            with self.subTest(page=ancienne):
                self.assertEqual(reverse(ancienne, args=[3]), f"{chemin}3/")
                reponse = self.client.get(reverse(ancienne, args=[self.n_1.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"], f"{reverse(nouvelle)}?annee={self.n_1.pk}")

    def test_anciennes_pages_de_saisie(self):
        for saisie, module, nouvelle, chemin in (
            ("tvs_saisie", "TVS", "tvs_gestion", "/dossiers/tvs/saisie/"),
            ("desdeb_saisie", "DESDEB", "desdeb_gestion", "/dossiers/desdebs/saisie/"),
            ("dividendes_saisie", "Dividendes", "dividendes_gestion", "/dossiers/dividendes/saisie/"),
        ):
            with self.subTest(page=saisie):
                self.assertEqual(reverse(saisie, args=[3]), f"{chemin}3/")
                cm = self.inscrire(module, self.alpha, self.n_1)
                reponse = self.client.get(reverse(saisie, args=[cm.pk]))
                self.assertEqual(reponse.status_code, 301)
                self.assertEqual(reponse["Location"], f"{reverse(nouvelle)}?annee={self.n_1.pk}")
                self.assertEqual(self.client.get(reverse(saisie, args=[99999])).status_code, 404)
                # Client archivé : redirigé aussi (la page de gestion est en lecture seule)
                self.assertEqual(self.client.get(
                    reverse(saisie, args=[self.cms[module, "Delta"].pk])).status_code, 301)
        # Inscription d'un autre module
        self.assertEqual(self.client.get(
            reverse("tvs_saisie", args=[self.cms["DESDEB", "Alpha"].pk])).status_code, 404)
        self.assertEqual(self.client.get(
            reverse("dividendes_saisie", args=[self.cms["TVS", "Alpha"].pk])).status_code, 404)

    def test_un_post_sur_une_ancienne_saisie_n_ecrit_rien(self):
        cm = self.cms["TVS", "Alpha"]
        declaration = TVSDeclaration.objects.create(client_module=cm)
        TVSVehicule.objects.create(declaration=declaration, immatriculation="AB-123-CD")
        avant = photo_sans_journal()
        reponse = self.client.post(reverse("tvs_saisie", args=[cm.pk]),
                                   {"total_tvs": "1", "vehicules_count": "0"})
        self.assertEqual(reponse.status_code, 301)
        self.assertEqual(photo_sans_journal(), avant)

    def test_modules_fiscaux_menent_a_la_gestion(self):
        for module, page in (("TVS", "tvs_gestion"), ("DESDEB", "desdeb_gestion"),
                             ("Dividendes", "dividendes_gestion")):
            with self.subTest(module=module):
                html = self.client.get(reverse(
                    "fiscal_clients_module", args=[self.annee.pk, self.modules[module].pk])).content.decode()
                self.assertIn(f'href="{reverse(page)}?annee={self.annee.pk}"', html)
                self.assertNotIn(reverse(page.replace("gestion", "saisie"), args=[1])[:-2], html)

    def test_menu(self):
        html = self.client.get(reverse("is_gestion")).content.decode()
        for page in ("tvs_gestion", "desdeb_gestion", "dividendes_gestion"):
            self.assertIn(f'href="{reverse(page)}"', html)
        html = self.html("tvs_gestion")
        self.assertRegex(html, rf'<a class="nav-link nav-sub is-active" href="{reverse("tvs_gestion")}"')

    def test_hub_client(self):
        annee = AnneeFiscale.objects.get_or_create(annee=date.today().year)[0]
        cms = {module: ClientModuleFiscal.objects.get_or_create(
            client=self.eta, module=self.modules[module], annee=annee)[0]
            for module in ("TVS", "DESDEB", "Dividendes")}
        TVSDeclaration.objects.create(client_module=cms["TVS"], total_tvs="1 234")
        DividendesDeclaration.objects.create(client_module=cms["Dividendes"], montant=Decimal("5000"))
        DESDEBDeclaration.objects.create(client_module=cms["DESDEB"], responsable="Jean",
                                         ref_mars="DEB-03", statut_mars="VERT_FONCE")
        reponse = self.client.get(reverse("client_hub", args=[self.eta.pk]))
        self.assertEqual(reponse.status_code, 200)
        html = re.sub(r"\s+", " ", reponse.content.decode())
        self.assertIn("<td>1 234</td>", html)
        self.assertIn("5000", html)
        self.assertIn("<td>Jean</td>", html)
        self.assertIn("DEB-03", html)
        self.assertIn("Accepté", html)
