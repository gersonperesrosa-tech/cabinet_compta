"""Phase 4.5b : clients archivés dans un tableau à part, statut du suivi
comptable cliquable (docs/theme.md § 5 « Clients archivés », § 7).

- Les clients archivés quittent le tableau principal pour un second tableau,
  replié, dans la même carte (gestion/_archives.html ; clôture : seconde
  instance Tabulator). Mêmes colonnes, même gabarit de ligne. Absent sans
  archivé. Lecture seule partout, sauf en clôture.
- 1re colonne : statut du suivi comptable en lien vers le Suivi comptable
  (?client=<id>) ; vide sans saisie comptable ; sans lien pour un archivé.
"""

import json
import re

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from cloture.models import ClotureAnnee, ClotureExperimentaleLigne
from dossiers.models import (
    AnneeFiscale,
    Client,
    ClientModuleFiscal,
    ModuleFiscal,
    SuiviComptable,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
    TVSDeclaration,
    TVSVehicule,
)
from dossiers.statut_suivi import mois_courant, statuts_colonne

# (nom d'URL, id du tableau principal, module) : pages à tableau HTML
PAGES_TVA = [
    ("tva_gestion_ca3m", "tableau-ca3m", "CA3M"),
    ("tva_gestion_ca3t", "tableau-ca3t", "CA3T"),
    ("tva_gestion_ca12", "tableau-ca12", "CA12"),
]
PAGES_FISCALES = [
    ("urssaf_mensuel_gestion", "URSSAF Mensuel"),
    ("urssaf_trimestriel_gestion", "URSSAF Trimestriel"),
    ("is_gestion", "IS"),
    ("cfe_gestion", "CFE"),
    ("cvae_gestion", "CVAE"),
    ("tvs_gestion", "TVS"),
    ("desdeb_gestion", "DESDEB"),
    ("dividendes_gestion", "Dividendes"),
]
TABLEAUX_CLOTURE = ["tableau_experimental_cloture", "suivi_juridique", "suivi_ecf"]


def tbody(html, rang):
    """Contenu du rang-ième <tbody> de la page (1 = premier)."""
    parties = html.split("<tbody>")
    return parties[rang].split("</tbody>")[0] if len(parties) > rang else ""


def recherches(fragment):
    return re.findall(r'<tr data-recherche="([^"]+)"', fragment)


def thead(html, rang):
    return re.sub(r"\s+", " ", html.split("<thead>")[rang].split("</thead>")[0])


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff", password="x", is_staff=True)

        def client(nom, numero, archive=False, saisie=True):
            c = Client.objects.create(nom=nom, numero=numero, forme_juridique="SARL",
                                      module_saisie=saisie, date_cloture="31/12")
            if archive:
                c.archive = True
                c.save()
            return c

        cls.actif = client("Alpha", 1)
        cls.sans_saisie = client("Bravo", 2, saisie=False)
        cls.archive = client("Charlie", 3, archive=True)
        cls.archive_sans_saisie = client("Delta", 4, archive=True, saisie=False)
        cls.tous = [cls.actif, cls.sans_saisie, cls.archive, cls.archive_sans_saisie]
        SuiviComptable.objects.create(client=cls.actif, annee=2026, statut="termine",
                                      statut_mois=mois_courant())

        cls.annee_tva = TVAAnnee.objects.create(annee=2026)
        cls.tca = {}
        for code in ("CA3M", "CA3T", "CA12", "FR", "EXO"):
            module = TVAModule.objects.create(annee=cls.annee_tva, type=code)
            for c in cls.tous:
                cls.tca[code, c.nom] = TVAClientAnnee.objects.create(annee=cls.annee_tva, client=c, module=module)

        cls.annee_fiscale = AnneeFiscale.objects.create(annee=2026)
        cls.cms = {}
        for _url, module_nom in PAGES_FISCALES:
            module = ModuleFiscal.objects.create(nom=module_nom)
            for c in cls.tous:
                cls.cms[module_nom, c.nom] = ClientModuleFiscal.objects.create(
                    annee=cls.annee_fiscale, client=c, module=module)
        for nom in ("Alpha", "Charlie"):
            decl = TVSDeclaration.objects.create(client_module=cls.cms["TVS", nom])
            TVSVehicule.objects.create(declaration=decl, marque="Peugeot", immatriculation=f"IM-{nom}")

        cls.cloture = ClotureAnnee.objects.create(annee=2026)
        for c in cls.tous:
            cls.cloture.clients.add(c)
            for tableau in ("juridique", "ecf"):
                ClotureExperimentaleLigne.objects.create(cloture=cls.cloture, client=c, tableau=tableau)

    def setUp(self):
        self.client.force_login(self.staff)

    def html(self, nom, **params):
        reponse = self.client.get(reverse(nom), params)
        self.assertEqual(reponse.status_code, 200)
        return reponse.content.decode()


# ----------------------------------------------------
#   A. TABLEAU DES CLIENTS ARCHIVÉS
# ----------------------------------------------------

class TableauArchivesTests(Base):
    def verifier_page(self, html, principal):
        archives = principal + "-archives"
        # Principal : les actifs seulement ; archivés : dans le second tableau.
        tableau_principal = html.split(f'id="{principal}"')[1].split('<details class="archives">')[0]
        self.assertEqual(recherches(tableau_principal), ["Alpha 1", "Bravo 2"])
        self.assertEqual(recherches(html.split('<details class="archives">')[1]), ["Charlie 3", "Delta 4"])
        self.assertEqual(html.count('<details class="archives">'), 1)
        self.assertNotIn("<details class=\"archives\" open", html)          # replié à chaque ouverture
        self.assertIn(f'<table class="table" id="{archives}" aria-label="Clients archivés">', html)
        self.assertIn(f'data-archives-compte="{archives}" data-total="2">2</span>', html)
        self.assertIn("Clients archivés (", html)
        # Un seul champ filtre les deux tableaux.
        self.assertIn(f'data-filtre-lignes="{principal} {archives}"', html)
        self.assertIn(f'data-filtre-vide="{archives}" hidden', html)
        # Mêmes colonnes (même gabarit), défilement vers la période en cours
        # seulement dans le tableau principal.
        entete_principal = thead(html.split(f'id="{principal}"')[1], 1)
        entete_archives = thead(html.split(f'id="{archives}"')[1], 1)
        self.assertEqual(entete_principal.replace(" data-defiler", ""), entete_archives)
        self.assertNotIn("data-defiler", entete_archives)
        # Lignes grisées, sans badge, nom non cliquable, lecture seule.
        bloc = html.split('<details class="archives">')[1].split("</details>")[0]
        for ligne in re.findall(r'<tr data-recherche=.*?</tr>', bloc, re.S):
            self.assertIn('class="is-archived"', ligne)
            self.assertNotIn("Archivé</span>", ligne)
            self.assertNotIn("<a ", ligne)
            self.assertNotIn("data-cell ", ligne)
            self.assertNotIn("tabindex", ligne)
        # Les boutons « Masquer… » et les cartes restent sur le principal.
        for attribut in ("data-masquer-lignes", "data-filtre-carte"):
            self.assertNotIn(f'{attribut}="{archives}"', html)

    def test_pages_tva(self):
        for nom, principal, _code in PAGES_TVA:
            with self.subTest(page=nom):
                self.verifier_page(self.html(nom), principal)

    def test_pages_fiscales(self):
        for nom, _module in PAGES_FISCALES:
            with self.subTest(page=nom):
                self.verifier_page(self.html(nom), "tableau-fiscal")

    def test_absent_sans_archive(self):
        Client.objects.filter(archive=True).update(archive=False)
        for nom in [p[0] for p in PAGES_TVA] + [p[0] for p in PAGES_FISCALES] + ["tva_gestion_fr_exo"]:
            with self.subTest(page=nom):
                html = self.html(nom)
                self.assertNotIn('class="archives"', html)
                self.assertNotIn("-archives", html)

    def test_principal_vide_mais_des_archives(self):
        Client.objects.filter(archive=False).delete()
        html = self.html("tva_gestion_ca3m")
        self.assertIn("Aucun client actif inscrit", html)
        self.assertEqual(recherches(html.split('<details class="archives">')[1]), ["Charlie 3", "Delta 4"])

    def test_ordre_par_defaut_identique(self):
        # TVA : échéance puis nom, dans chaque tableau.
        Client.objects.filter(pk=self.archive_sans_saisie.pk).update(jour_echeance_tva=5)
        Client.objects.filter(pk=self.archive.pk).update(jour_echeance_tva=20)
        html = self.html("tva_gestion_ca3m")
        self.assertEqual(recherches(html.split('<details class="archives">')[1]), ["Delta 4", "Charlie 3"])
        # Échéance affichée (plus de badge à sa place).
        self.assertIn('data-tri="20"', html.split('<details class="archives">')[1])

    def test_indicateurs_inchanges(self):
        TVADeclaration.objects.create(tva_client_annee=self.tca["CA3M", "Charlie"], statut_novembre="VERT_FONCE")
        avec = self.client.get(reverse("tva_gestion_ca3m")).context["indicateurs"]
        Client.objects.filter(archive=True).delete()
        sans = self.client.get(reverse("tva_gestion_ca3m")).context["indicateurs"]
        self.assertEqual(avec, sans)
        self.assertEqual(avec["clients"], 2)

    def test_indicateurs_fiscaux_inchanges(self):
        avec = self.client.get(reverse("is_gestion")).context["indicateurs"]
        Client.objects.filter(archive=True).delete()
        self.assertEqual(self.client.get(reverse("is_gestion")).context["indicateurs"], avec)

    def test_lecture_seule_refus_serveur_inchange(self):
        tva = self.client.post(reverse("tva_cellule"), json.dumps(
            {"ligne": self.tca["CA3M", "Charlie"].pk, "colonne": "janvier", "champ": "montant",
             "valeur": "10", "avant": ""}), content_type="application/json")
        self.assertIn(tva.status_code, (403, 409, 400))
        self.assertFalse(tva.json()["ok"])
        fiscal = self.client.post(reverse("fiscal_cellule"), json.dumps(
            {"ligne": self.cms["IS", "Charlie"].pk, "colonne": "acompte_1", "champ": "montant",
             "valeur": "10", "avant": ""}), content_type="application/json")
        self.assertFalse(fiscal.json()["ok"])
        self.assertFalse(TVADeclaration.objects.exists())

    def test_tvs_detail_des_archives_en_lecture_seule(self):
        html = self.html("tvs_gestion")
        bloc = html.split('<details class="archives">')[1].split("</details>")[0]
        cm = self.cms["TVS", "Charlie"]
        self.assertIn(f'data-deplier="detail-{cm.pk}"', bloc)
        self.assertIn(f'id="detail-{cm.pk}"', bloc)
        self.assertIn("IM-Charlie", bloc)
        self.assertNotIn("Ajouter un véhicule", bloc)
        self.assertNotIn("tvs_vehicule", bloc)
        self.assertNotIn("Supprimer", bloc)
        # Le client actif garde son détail modifiable dans le principal.
        self.assertIn("Ajouter un véhicule", html.split('<details class="archives">')[0])

    def test_franchise_et_exoneres(self):
        html = self.html("tva_gestion_fr_exo")
        self.assertEqual(html.count('<details class="archives">'), 2)
        self.assertIn('data-filtre-lignes="tableau-fr tableau-fr-archives tableau-exo tableau-exo-archives"', html)
        self.assertIn("Franchise · 2 clients</h2>", html)   # actifs seulement
        self.assertIn("Exonérés · 2 clients</h2>", html)
        for carte in html.split('<section class="card">')[1:]:
            self.assertEqual(recherches(tbody(carte, 1)), ["Alpha 1", "Bravo 2"])
            self.assertEqual(recherches(carte.split('<details class="archives">')[1]), ["Charlie 3", "Delta 4"])

    def test_ouverture_sans_ecriture(self):
        avant = photo_de_la_base()
        for nom in [p[0] for p in PAGES_TVA] + [p[0] for p in PAGES_FISCALES] + ["tva_gestion_fr_exo"]:
            self.html(nom)
        for nom in TABLEAUX_CLOTURE:
            self.html(nom, annee=2026)
        self.html("liste_suivi_comptable", client=self.actif.pk)
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog", None)
        self.assertEqual(apres, avant)

    def test_filtres_js_masquer_sans_regle_archives(self):
        with open("dossiers/static/js/filtres.js", encoding="utf-8") as f:
            js = f.read()
        self.assertNotIn('classList.contains("is-archived")', js)
        self.assertIn("data-archives-compte", js)
        self.assertIn('" sur "', js)


# ----------------------------------------------------
#   A.9 CLÔTURE (TABULATOR)
# ----------------------------------------------------

class ClotureArchivesTests(Base):
    def donnees(self, nom):
        return self.client.get(reverse(nom), {"annee": 2026}).context["donnees"]

    def test_archives_a_part_et_cartes_sur_le_principal(self):
        for nom in TABLEAUX_CLOTURE:
            with self.subTest(page=nom):
                reponse = self.client.get(reverse(nom), {"annee": 2026})
                donnees = reponse.context["donnees"]
                self.assertEqual([l["client"] for l in donnees["lignes"]], ["Alpha", "Bravo"])
                self.assertEqual([l["client"] for l in donnees["archives"]], ["Charlie", "Delta"])
                self.assertTrue(all(l["archive"] and l["url"] == "" for l in donnees["archives"]))
                nombres = {c["cle"]: c["nombre"] for c in reponse.context["cartes"]}
                self.assertEqual(nombres["tous"], 2)
                html = reponse.content.decode()
                self.assertIn('<details class="archives" id="archives-cloture">', html)
                self.assertIn('id="tableau-cloture-archives"', html)
                self.assertIn('<span id="compte-archives">2</span>', html)
                self.assertNotIn('data-filtre-carte="tableau-cloture-archives"', html)

    def test_absent_sans_archive(self):
        Client.objects.filter(archive=True).update(archive=False)
        html = self.html("suivi_juridique", annee=2026)
        self.assertNotIn("archives-cloture", html)
        self.assertEqual(self.donnees("suivi_juridique")["archives"], [])

    def test_saisie_permise_pour_un_archive(self):
        reponse = self.client.post(reverse("sauvegarder_cellule_experimentale"), json.dumps({
            "tableau": "juridique", "cloture_id": self.cloture.pk, "client_id": self.archive.pk,
            "column": self.donnees("suivi_juridique")["colonnes"][0]["cle"], "text": "ok",
            "color": "yellow", "version": self.donnees("suivi_juridique")["archives"][0]["version"]}),
            content_type="application/json")
        self.assertEqual(reponse.status_code, 200)

    def test_script_deux_instances_meme_code(self):
        with open("dossiers/static/js/suivi_cloture.js", encoding="utf-8") as f:
            js = f.read()
        self.assertEqual(js.count("new Tabulator("), 1)       # une seule construction
        self.assertIn("function creerTableau(", js)
        self.assertIn("redraw(true)", js)                     # redessiné à l'ouverture
        self.assertIn("tableActif", js)                       # palette : tableau actif
        self.assertIn('" sur "', js)
        self.assertNotIn('"Archivé"', js)                      # plus de badge


# ----------------------------------------------------
#   B. STATUT DU SUIVI COMPTABLE CLIQUABLE
# ----------------------------------------------------

class StatutCliquableTests(Base):
    def premiere_cellule(self, html, recherche):
        ligne = re.search(rf'<tr data-recherche="{recherche}".*?</tr>', html, re.S).group()
        return re.search(r"<td[^>]*>(.*?)</td>", ligne, re.S).group(1)

    def verifier(self, html):
        lien = f'href="{reverse("liste_suivi_comptable")}?client={self.actif.pk}"'
        actif = self.premiere_cellule(html, "Alpha 1")
        self.assertIn('<a class="status-lien"', actif)
        self.assertIn(lien, actif)
        self.assertIn('title="Suivi comptable : Terminé — ouvrir"', actif)
        self.assertIn('class="suivi-doc is-done" aria-hidden="true"', actif)
        # Sans saisie comptable : cellule vide, message au survol, pas de lien.
        for recherche in ("Bravo 2", "Delta 4"):   # Delta : archivé ET sans saisie
            cellule = self.premiere_cellule(html, recherche)
            self.assertIn('class="status-absent"', cellule)
            self.assertIn('title="Pas de suivi comptable"', cellule)
            self.assertNotIn("<a ", cellule)
            self.assertNotIn("suivi-doc", cellule)
        # Archivé avec saisie : icône sans lien.
        archive = self.premiere_cellule(html, "Charlie 3")
        self.assertIn('class="suivi-doc is-todo"', archive)
        self.assertIn('title="Suivi comptable : À faire"', archive)
        self.assertNotIn("<a ", archive)

    def test_toutes_les_pages(self):
        pages = [p[0] for p in PAGES_TVA] + [p[0] for p in PAGES_FISCALES] + ["tva_gestion_fr_exo"]
        for nom in pages:
            with self.subTest(page=nom):
                self.verifier(self.html(nom))

    def test_sans_suivi_enregistre_reste_a_faire_cliquable(self):
        SuiviComptable.objects.all().delete()
        actif = self.premiere_cellule(self.html("is_gestion"), "Alpha 1")
        self.assertIn('title="Suivi comptable : À faire — ouvrir"', actif)
        self.assertIn('class="suivi-doc is-todo"', actif)

    def test_colonne_statut_non_triable(self):
        html = self.html("tva_gestion_ca3m")
        self.assertRegex(html, r'<th class="col-fixe center" style="--w: 44px; --left: 0px"><span class="sr-only">')

    def test_regle_unique_une_requete(self):
        clients = list(Client.objects.all())
        with CaptureQueriesContext(connection) as requetes:
            statuts = statuts_colonne(clients)
        self.assertEqual(len(requetes), 1)
        self.assertEqual(statuts, {self.actif.pk: "termine", self.sans_saisie.pk: None,
                                   self.archive.pk: "a_faire", self.archive_sans_saisie.pk: None})

    def test_cartes_du_suivi_comptable_sans_lien(self):
        html = self.html("liste_suivi_comptable")
        cartes = html.split('class="grid-4"')[1].split("</div>")[0] if 'class="grid-4"' in html else html
        self.assertNotIn("status-lien", cartes)


class SuiviComptableClientTests(Base):
    def signalees(self, html):
        return re.findall(r'<tr data-recherche="([^"]+)" data-signaler>', html)

    def test_ligne_du_client_signalee(self):
        html = self.html("liste_suivi_comptable", client=self.actif.pk)
        self.assertEqual(self.signalees(html), ["Alpha 1"])
        self.assertEqual(html.count("data-signaler"), 1)
        # Carte « Tous » active à l'ouverture.
        self.assertRegex(html, r'data-filtre-valeur=""\s+aria-pressed="true"')

    def test_client_inconnu_absent_ou_invalide(self):
        for valeur in ("999999", "abc", "", str(self.archive.pk), str(self.sans_saisie.pk)):
            with self.subTest(client=valeur):
                html = self.html("liste_suivi_comptable", client=valeur)
                self.assertEqual(self.signalees(html), [])
        self.assertEqual(self.signalees(self.html("liste_suivi_comptable")), [])

    def test_filtres_js_signale_et_vide_le_filtre(self):
        with open("dossiers/static/js/filtres.js", encoding="utf-8") as f:
            js = f.read()
        self.assertIn('tr[data-signaler]', js)
        self.assertIn('champ.value = ""', js)
        self.assertIn("ligne-signalee", js)
