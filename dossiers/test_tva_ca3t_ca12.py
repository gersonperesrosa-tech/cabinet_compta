"""Pages de gestion TVA CA3T et CA12 (phase 4.2b), gabarit commun avec la CA3M.

Cellule modifiable par le point d'entrée commun tva_cellule, initiales des
trimestres et des échéances CA12 (migration dossiers/0031), TVA N-1 enregistrée
ou calculée, total CA12 renvoyé comme valeur dépendante, commentaire CA12,
indicateurs (dernier trimestre échu, prochaine échéance CA12), pages de
détail supprimées.
"""

import json
import re
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import NoReverseMatch, reverse

from cabinet_compta.test_actions_post import photo_de_la_base
from dossiers.models import AuditLog, Client, TVAAnnee, TVAClientAnnee, TVADeclaration, TVAModule
from dossiers.test_tva_ca3m import figer_la_date, sans_indicateurs
from dossiers.views.tva_gestion import dernier_trimestre_echu, prochaine_echeance_ca12

AUJOURDHUI = date(2026, 12, 4)


# ----------------------------------------------------
#   RÈGLES D'INDICATEUR
# ----------------------------------------------------

class ReglesIndicateurTests(TestCase):
    def test_dernier_trimestre_echu(self):
        self.assertEqual(dernier_trimestre_echu(2026, AUJOURDHUI), 3)
        self.assertEqual(dernier_trimestre_echu(2026, date(2026, 9, 30)), 2)
        self.assertEqual(dernier_trimestre_echu(2026, date(2026, 10, 1)), 3)
        self.assertEqual(dernier_trimestre_echu(2026, date(2026, 4, 1)), 1)
        self.assertIsNone(dernier_trimestre_echu(2026, date(2026, 3, 31)))
        self.assertEqual(dernier_trimestre_echu(2025, AUJOURDHUI), 4)
        self.assertIsNone(dernier_trimestre_echu(2027, AUJOURDHUI))

    def test_prochaine_echeance_ca12(self):
        cas = [
            (date(2026, 1, 10), "acompte_1"),    # janvier N
            (date(2026, 7, 31), "acompte_1"),    # juillet N : mois en cours compris
            (date(2026, 8, 1), "acompte_2"),     # août N
            (date(2026, 12, 4), "acompte_2"),    # décembre N
            (date(2027, 1, 10), "solde"),        # janvier N+1
            (date(2027, 5, 31), "solde"),        # mai N+1
            (date(2027, 6, 15), "solde"),        # juin N+1 : après l'échéance, toujours le solde
            (date(2029, 3, 1), "solde"),         # année plus ancienne
            (date(2025, 11, 20), "acompte_1"),   # année future
        ]
        for jour, attendu in cas:
            with self.subTest(jour=jour):
                self.assertEqual(prochaine_echeance_ca12(2026, jour), attendu)


# ----------------------------------------------------
#   DONNÉES COMMUNES
# ----------------------------------------------------

class BaseTVA(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            "marie", password="x", is_staff=True, first_name="Marie", last_name="Durand")
        cls.annee = TVAAnnee.objects.create(annee=2026)
        cls.annee_prec = TVAAnnee.objects.create(annee=2025)
        cls.ca3t = TVAModule.objects.create(annee=cls.annee, type="CA3T")
        cls.ca12 = TVAModule.objects.create(annee=cls.annee, type="CA12")

        def inscrire(nom, module, echeance=None, numero=None, archive=False):
            client = Client.objects.create(nom=nom, forme_juridique="SARL", numero=numero,
                                           jour_echeance_tva=echeance, archive=archive)
            return TVAClientAnnee.objects.create(client=client, annee=cls.annee, module=module)

        cls.t_alpha = inscrire("Alpha T", cls.ca3t, echeance=19, numero=201)
        cls.t_beta = inscrire("beta T", cls.ca3t, echeance=15, numero=202)
        cls.t_gamma = inscrire("Gamma T", cls.ca3t, numero=203)
        cls.t_delta = inscrire("Delta T", cls.ca3t, echeance=10, numero=204, archive=True)
        cls.a_alpha = inscrire("Alpha A", cls.ca12, echeance=19, numero=301)
        cls.a_beta = inscrire("beta A", cls.ca12, echeance=15, numero=302)
        cls.a_gamma = inscrire("Gamma A", cls.ca12, numero=303)
        cls.a_delta = inscrire("Delta A", cls.ca12, echeance=10, numero=304, archive=True)

    def setUp(self):
        figer_la_date(self, AUJOURDHUI)
        self.client.force_login(self.staff)

    def ouvrir(self, nom, params=None):
        """Ouvre la page et vérifie qu'elle n'écrit rien (journal d'audit excepté)."""
        avant = photo_de_la_base()
        reponse = self.client.get(reverse(nom), params or {})
        apres = photo_de_la_base()
        for photo in (avant, apres):
            photo.pop("dossiers.AuditLog")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(apres, avant)
        return reponse

    def ligne(self, html, nom, tableau=1):
        """Ligne d'un client dans le tableau principal (1) ou des archivés (2, 4.5b)."""
        (ligne,) = [li for li in re.findall(r"<tr.*?</tr>", html.split("</thead>")[tableau], re.S)
                    if f'data-recherche="{nom} ' in li]
        return re.sub(r"\s+", " ", ligne)

    def entetes(self, html):
        thead = re.search(r"<thead>.*?</thead>", html, re.S).group()
        return [re.sub(r"<.*?>", "", th).strip() for th in re.findall(r"<th.*?</th>", thead, re.S)]

    def poster(self, tca, colonne, champ, valeur, avant=""):
        return self.client.post(reverse("tva_cellule"), json.dumps(
            {"ligne": tca.pk, "colonne": colonne, "champ": champ, "valeur": valeur, "avant": avant}),
            content_type="application/json")

    def assert_refus(self, reponse, code, message):
        self.assertEqual(reponse.status_code, code)
        self.assertFalse(reponse.json()["ok"])
        self.assertIn(message, reponse.json()["erreur"])

    def derniere_action(self):
        return AuditLog.objects.filter(app="dossiers").latest("pk").action


# ----------------------------------------------------
#   CA3T : PAGE
# ----------------------------------------------------

class PageCA3TTests(BaseTVA):
    def test_page(self):
        html = self.ouvrir("tva_gestion_ca3t").content.decode()
        self.assertIn('<h1 class="page-title">TVA trimestrielle (CA3T)</h1>', html)
        self.assertEqual(self.entetes(html),
                         ["Statut du suivi comptable", "Resp.", "N°", "Client", "Échéance",
                          "T1", "T2", "T3", "T4"])
        self.assertNotIn("Total", html)
        # Une cellule montant + pastille + initiales par trimestre.
        ligne = self.ligne(html, "Alpha T")
        self.assertEqual(ligne.count("data-cell-statut"), 4)
        self.assertEqual(ligne.count("data-cell-initiales"), 4)
        self.assertIn('data-colonne="responsable"', ligne)
        self.assertRegex(html, r'<form method="post" action="%s">\s*<input type="hidden" '
                               r'name="csrfmiddlewaretoken"' % reverse("tva_valider_ca3t", args=[self.annee.pk]))

    def test_tri_echeance_puis_nom(self):
        html = self.ouvrir("tva_gestion_ca3t").content.decode()
        ordre = re.findall(r'data-recherche="([^"]+?) \d*"', html)
        # Delta T (archivé) : dans le tableau des archivés, après le principal (4.5b).
        self.assertEqual(ordre, ["beta T", "Alpha T", "Gamma T", "Delta T"])
        self.assertNotIn("Alpha A", html)

    def test_trimestre_en_cours(self):
        html = self.ouvrir("tva_gestion_ca3t").content.decode()
        self.assertRegex(html, r'<th class="num is-current" title="4e trimestre[^"]*"[^>]*><button type="button" class="th-tri">T4<')
        self.assertEqual(self.ligne(html, "Alpha T").count("is-current"), 1)
        html = self.ouvrir("tva_gestion_ca3t", {"annee": self.annee_prec.pk}).content.decode()
        self.assertNotIn("is-current", html.split("<tbody>")[0].split("<thead>")[1])

    def test_indicateurs_dernier_trimestre_echu(self):
        TVADeclaration.objects.create(tva_client_annee=self.t_alpha, statut_t3="VERT_FONCE",
                                      statut_t4="ORANGE")
        TVADeclaration.objects.create(tva_client_annee=self.t_beta, statut_t3="JAUNE")
        TVADeclaration.objects.create(tva_client_annee=self.t_delta, statut_t3="BLANC")  # archivé
        reponse = self.ouvrir("tva_gestion_ca3t")
        self.assertEqual(reponse.context["indicateurs"], {
            "clients": 3, "periode": "T3", "acceptees": 1, "attente_client": 1, "a_faire": 1})
        self.assertContains(reponse, "Acceptées · T3")
        self.assertContains(reponse, "Dernier trimestre échu")

    def test_aucun_trimestre_echu(self):
        figer_la_date(self, date(2026, 2, 10))
        reponse = self.ouvrir("tva_gestion_ca3t")
        self.assertEqual(reponse.context["indicateurs"], {"clients": 3})
        self.assertContains(reponse, "Aucun trimestre échu")
        # Année passée : T4.
        reponse = self.ouvrir("tva_gestion_ca3t", {"annee": self.annee_prec.pk})
        self.assertEqual(reponse.context["indicateurs"]["periode"], "T4")

    def test_client_archive_lecture_seule_et_nom(self):
        TVADeclaration.objects.create(tva_client_annee=self.t_delta, ca3t_t1=50, user_t1="JB")
        html = self.ouvrir("tva_gestion_ca3t").content.decode()
        ligne = self.ligne(html, "Delta T", tableau=2)
        self.assertIn('class="is-archived"', ligne)
        self.assertNotIn("Archivé</span>", ligne)
        self.assertIn('data-tri="10"', ligne)  # échéance affichée à la place du badge
        self.assertNotIn("data-cell", ligne)
        self.assertNotIn("<a ", ligne)
        self.assertIn(">50</span>", ligne)
        self.assertIn(f'<a href="{reverse("fiche_client", args=[self.t_alpha.client_id])}">Alpha T</a>',
                      html)


# ----------------------------------------------------
#   CA3T : CELLULES
# ----------------------------------------------------

class CelluleCA3TTests(BaseTVA):
    def test_montant_et_initiales(self):
        reponse = self.poster(self.t_alpha, "t2", "montant", "1 240")
        self.assertEqual(sans_indicateurs(reponse), {"ok": True, "valeur": "1240", "affichage": "1 240",
                                          "initiales": "MD"})
        decl = TVADeclaration.objects.get(tva_client_annee=self.t_alpha)
        self.assertEqual((decl.ca3t_t2, decl.user_t2, decl.user_t1), (Decimal("1240"), "MD", None))
        self.assertEqual(self.derniere_action(), "TVA CA3T 2026, T2, montant : (vide) → 1 240")

    def test_statut_et_initiales(self):
        reponse = self.poster(self.t_alpha, "t4", "statut", "VERT_FONCE", avant="BLANC")
        self.assertEqual(reponse.json()["initiales"], "MD")
        decl = TVADeclaration.objects.get(tva_client_annee=self.t_alpha)
        self.assertEqual((decl.statut_t4, decl.user_t4), ("VERT_FONCE", "MD"))
        self.assertEqual(self.derniere_action(), "TVA CA3T 2026, T4, statut : À faire → Accepté")

    def test_responsable(self):
        reponse = self.poster(self.t_alpha, "responsable", "texte", "jb")
        self.assertEqual(reponse.json()["valeur"], "JB")
        self.assert_refus(self.poster(self.t_alpha, "responsable", "texte", "ABC", avant="JB"),
                          400, "2 lettres maximum")
        self.assertEqual(self.derniere_action(), "TVA CA3T 2026, responsable : (vide) → JB")

    def test_conflit(self):
        TVADeclaration.objects.create(tva_client_annee=self.t_alpha, ca3t_t1=10)
        self.assert_refus(self.poster(self.t_alpha, "t1", "montant", "20", avant=""), 409,
                          "modifiée par quelqu'un d'autre")

    def test_pas_de_valeur_dependante(self):
        self.assertNotIn("dependants", self.poster(self.t_alpha, "t1", "montant", "5").json())

    def test_colonnes_d_un_autre_regime_refusees(self):
        for colonne in ("acompte_1", "solde", "n_1", "commentaire", "janvier"):
            with self.subTest(colonne=colonne):
                self.assert_refus(self.poster(self.t_alpha, colonne, "montant", "5"), 400,
                                  "Colonne inconnue")
        self.assertFalse(TVADeclaration.objects.exists())

    def test_client_archive(self):
        self.assert_refus(self.poster(self.t_delta, "t1", "montant", "5"), 403, "Client archivé")
        self.assertFalse(TVADeclaration.objects.exists())


# ----------------------------------------------------
#   CA12 : PAGE
# ----------------------------------------------------

class PageCA12Tests(BaseTVA):
    def precedente(self, tca, regime="CA12", **montants):
        """Déclaration du même client l'année précédente, dans le régime donné."""
        module, _ = TVAModule.objects.get_or_create(annee=self.annee_prec, type=regime)
        tca_prec = TVAClientAnnee.objects.create(client=tca.client, annee=self.annee_prec,
                                                 module=module)
        return TVADeclaration.objects.create(tva_client_annee=tca_prec, **montants)

    def test_colonnes(self):
        html = self.ouvrir("tva_gestion_ca12").content.decode()
        self.assertIn('<h1 class="page-title">TVA annuelle (CA12)</h1>', html)
        self.assertEqual(self.entetes(html),
                         ["Statut du suivi comptable", "Resp.", "N°", "Client", "Échéance",
                          "TVA N‑1", "Acompte 1", "Acompte 2", "Solde en N+1", "Total TVA année",
                          "Commentaire"])
        self.assertNotIn("1000", html)
        for largeur in (110, 124, 260):
            self.assertIn(f'col-largeur" style="--w: {largeur}px"', html)
        ligne = self.ligne(html, "Alpha A")
        self.assertEqual(ligne.count("data-cell-statut"), 3)
        self.assertEqual(ligne.count("data-cell-initiales"), 3)

    def test_n_1_enregistre(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_n_1=4000)
        self.precedente(self.a_alpha, tva_solde=777)
        ligne = self.ligne(self.ouvrir("tva_gestion_ca12").content.decode(), "Alpha A")
        self.assertIn('data-valeur="4000" data-cell-calcul="777"', ligne)
        self.assertIn("<span data-cell-texte>4 000</span>", ligne)
        self.assertNotIn("cell-calcule", ligne)

    def test_n_1_calcule_sur_la_ca12_precedente(self):
        self.precedente(self.a_alpha, tva_acompte_1=300, tva_acompte_2=400, tva_solde=150,
                        tva_n_1=99999)
        ligne = self.ligne(self.ouvrir("tva_gestion_ca12").content.decode(), "Alpha A")
        self.assertIn('class="cell-montant num cell-calcule" data-cell-montant data-valeur=""', ligne)
        self.assertIn('data-cell-calcul="850"', ligne)
        self.assertIn("<span data-cell-texte>850</span>", ligne)
        self.assertIn('title="Calculé : total CA12 2025"', ligne)
        # Ouvrir la page n'enregistre pas le calcul (self.ouvrir vérifie la base).
        self.assertFalse(TVADeclaration.objects.filter(tva_client_annee=self.a_alpha).exists())

    def test_n_1_zero_enregistre_vaut_vide(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_n_1=0)
        self.precedente(self.a_alpha, tva_solde=777)
        ligne = self.ligne(self.ouvrir("tva_gestion_ca12").content.decode(), "Alpha A")
        self.assertIn('data-valeur="" data-cell-calcul="777"', ligne)
        self.assertIn("cell-calcule", ligne)

    def test_n_1_vide_sans_ca12_l_annee_precedente(self):
        self.precedente(self.a_alpha, regime="CA3T", tva_acompte_1=300, ca3t_t1=300)
        self.precedente(self.a_beta, regime="CA3M", tva_janvier=500)
        html = self.ouvrir("tva_gestion_ca12").content.decode()
        for nom in ("Alpha A", "beta A", "Gamma A"):
            ligne = self.ligne(html, nom)
            self.assertIn('data-valeur="" data-cell-calcul=""', ligne)
            self.assertNotIn("cell-calcule", ligne)
            self.assertNotIn("Calculé", ligne)

    def test_total(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_acompte_1=800,
                                      tva_acompte_2=1200, tva_solde=-50)
        TVADeclaration.objects.create(tva_client_annee=self.a_beta)
        html = self.ouvrir("tva_gestion_ca12").content.decode()
        self.assertIn('data-cell-dependant="total">1 950</td>', self.ligne(html, "Alpha A"))
        self.assertIn('data-cell-dependant="total"></td>', self.ligne(html, "beta A"))
        self.assertIn('data-cell-dependant="total"></td>', self.ligne(html, "Gamma A"))
        # Colonne Total mise en évidence : en-tête et cellules
        self.assertIn('<th class="num col-total col-largeur" style="--w: 110px" title="Acompte 1 + acompte 2 + solde"'
                      ' data-tri-type="nombre"><button type="button" class="th-tri">Total TVA année<', html)
        self.assertIn('<td data-tri="1950" class="num col-largeur col-total" style="--w: 110px" data-cell-dependant="total">1 950</td>',
                      self.ligne(html, "Alpha A"))

    def test_commentaire_long_affiche_en_entier(self):
        ancien = "Régularisation " + "x" * 640
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, commentaire_tva_plus_1000=ancien)
        ligne = self.ligne(self.ouvrir("tva_gestion_ca12").content.decode(), "Alpha A")
        self.assertIn(f'data-valeur="{ancien}"', ligne)
        self.assertIn(f'title="{ancien}"', ligne)
        self.assertIn('data-colonne="commentaire"', ligne)

    def test_indicateurs_prochaine_echeance(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, statut_acompte_2="VERT_FONCE",
                                      statut_acompte_1="ORANGE")
        TVADeclaration.objects.create(tva_client_annee=self.a_beta, statut_acompte_2="ORANGE")
        TVADeclaration.objects.create(tva_client_annee=self.a_delta, statut_acompte_2="BLANC")
        reponse = self.ouvrir("tva_gestion_ca12")
        self.assertEqual(reponse.context["indicateurs"], {
            "clients": 3, "periode": "Acompte 2", "acceptees": 1, "attente_client": 1, "a_faire": 1})
        self.assertContains(reponse, "À faire · Acompte 2")
        self.assertContains(reponse, "Prochaine échéance")

        figer_la_date(self, date(2026, 7, 15))
        self.assertEqual(self.ouvrir("tva_gestion_ca12").context["indicateurs"]["periode"], "Acompte 1")
        figer_la_date(self, date(2027, 1, 10))
        reponse = self.ouvrir("tva_gestion_ca12", {"annee": self.annee.pk})
        self.assertEqual(reponse.context["indicateurs"]["periode"], "Solde")
        self.assertEqual(reponse.context["indicateurs"]["a_faire"], 3)

    def test_pas_de_colonne_mise_en_avant(self):
        html = self.ouvrir("tva_gestion_ca12").content.decode()
        self.assertNotIn("is-current", html.split("</table>")[0].split("<table")[1])

    def test_client_archive_lecture_seule(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_delta, commentaire_tva_plus_1000="Note")
        self.precedente(self.a_delta, tva_solde=10)
        ligne = self.ligne(self.ouvrir("tva_gestion_ca12").content.decode(), "Delta A", tableau=2)
        self.assertNotIn("data-cell", ligne.replace("data-cell-dependant", ""))
        self.assertNotIn("<a ", ligne)
        self.assertIn('title="Note">Note</td>', ligne)
        self.assertIn('cell-calcule" title="Calculé : total CA12 2025">10</span>', ligne)


# ----------------------------------------------------
#   CA12 : CELLULES
# ----------------------------------------------------

class CelluleCA12Tests(BaseTVA):
    def declaration(self):
        return TVADeclaration.objects.get(tva_client_annee=self.a_alpha)

    def test_acomptes_et_solde_avec_initiales_et_total(self):
        reponse = self.poster(self.a_alpha, "acompte_1", "montant", "800")
        self.assertEqual(sans_indicateurs(reponse), {
            "ok": True, "valeur": "800", "affichage": "800", "initiales": "MD",
            "dependants": {"total": {"valeur": "800", "affichage": "800"}}})
        self.poster(self.a_alpha, "acompte_2", "montant", "1 200")
        reponse = self.poster(self.a_alpha, "solde", "montant", "-50")
        self.assertEqual(reponse.json()["dependants"], {"total": {"valeur": "1950", "affichage": "1 950"}})
        decl = self.declaration()
        self.assertEqual((decl.user_acompte_1, decl.user_acompte_2, decl.user_solde), ("MD",) * 3)
        self.assertEqual(self.derniere_action(), "TVA CA12 2026, solde, montant : (vide) → -50")

        # Effacer : le total suit.
        reponse = self.poster(self.a_alpha, "acompte_2", "montant", "", avant="1200")
        self.assertEqual(reponse.json()["dependants"]["total"]["affichage"], "750")

    def test_statut_avec_initiales_et_total(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_acompte_1=5)
        reponse = self.poster(self.a_alpha, "acompte_2", "statut", "VERT_FONCE", avant="BLANC")
        self.assertEqual(reponse.json()["initiales"], "MD")
        self.assertEqual(reponse.json()["dependants"]["total"]["affichage"], "5")
        self.assertEqual(self.declaration().user_acompte_2, "MD")
        self.assertEqual(self.derniere_action(), "TVA CA12 2026, acompte 2, statut : À faire → Accepté")

    def test_n_1_montant_seul(self):
        reponse = self.poster(self.a_alpha, "n_1", "montant", "4 000")
        self.assertEqual(reponse.json()["initiales"], "")
        self.assertEqual(self.declaration().tva_n_1, Decimal("4000"))
        self.assertEqual(self.derniere_action(), "TVA CA12 2026, TVA N-1, montant : (vide) → 4 000")
        # Ni pastille ni initiales pour la TVA N-1.
        self.assert_refus(self.poster(self.a_alpha, "n_1", "statut", "VERT_FONCE", avant="BLANC"),
                          400, "Requête illisible")
        # Effacer revient au calcul (valeur vide).
        reponse = self.poster(self.a_alpha, "n_1", "montant", "", avant="4000")
        self.assertEqual(reponse.json()["valeur"], "")
        self.assertIsNone(self.declaration().tva_n_1)

    def test_n_1_conflit_sur_la_valeur_enregistree(self):
        # La page affichait le calcul (850) ; la base contient 5000 : refus.
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_n_1=5000)
        self.assert_refus(self.poster(self.a_alpha, "n_1", "montant", "900", avant=""), 409,
                          "modifiée par quelqu'un d'autre")
        self.assert_refus(self.poster(self.a_alpha, "n_1", "montant", "900", avant="850"), 409,
                          "modifiée par quelqu'un d'autre")
        self.assertEqual(self.declaration().tva_n_1, Decimal("5000"))

    def test_n_1_zero_enregistre_egal_a_vide(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_n_1=0)
        reponse = self.poster(self.a_alpha, "n_1", "montant", "900", avant="")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.declaration().tva_n_1, Decimal("900"))
        # Saisir 0 sur une case vide : rien ne change, la réponse reste vide.
        TVADeclaration.objects.filter(tva_client_annee=self.a_alpha).update(tva_n_1=None)
        reponse = self.poster(self.a_alpha, "n_1", "montant", "0", avant="")
        self.assertEqual(reponse.json()["valeur"], "")

    def test_commentaire(self):
        reponse = self.poster(self.a_alpha, "commentaire", "texte", "  relancer le client  ")
        self.assertEqual(reponse.json()["valeur"], "relancer le client")
        self.assertEqual(reponse.json()["initiales"], "")
        self.assertEqual(self.declaration().commentaire_tva_plus_1000, "relancer le client")
        self.assertEqual(self.derniere_action(),
                         "TVA CA12 2026, commentaire : (vide) → relancer le client")
        self.assertEqual(self.poster(self.a_alpha, "commentaire", "texte", "",
                                     avant="relancer le client").json()["valeur"], "")

    def test_commentaire_500_caracteres(self):
        self.assert_refus(self.poster(self.a_alpha, "commentaire", "texte", "a" * 501), 400,
                          "500 caractères maximum")
        self.assertFalse(TVADeclaration.objects.exists())
        self.assertEqual(self.poster(self.a_alpha, "commentaire", "texte", "a" * 500).status_code, 200)

    def test_ancien_commentaire_long_remplace(self):
        ancien = "y" * 650
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, commentaire_tva_plus_1000=ancien)
        self.assert_refus(self.poster(self.a_alpha, "commentaire", "texte", ancien + "z", avant=ancien),
                          400, "500 caractères maximum")
        reponse = self.poster(self.a_alpha, "commentaire", "texte", "Court", avant=ancien)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.declaration().commentaire_tva_plus_1000, "Court")

    def test_responsable(self):
        self.assertEqual(self.poster(self.a_alpha, "responsable", "texte", "md").json()["valeur"], "MD")

    def test_colonnes_d_un_autre_regime_refusees(self):
        for colonne in ("t1", "t4", "janvier", "decembre"):
            with self.subTest(colonne=colonne):
                self.assert_refus(self.poster(self.a_alpha, colonne, "montant", "5"), 400,
                                  "Colonne inconnue")
        self.assertFalse(TVADeclaration.objects.exists())

    def test_client_archive(self):
        for colonne, champ in (("acompte_1", "montant"), ("n_1", "montant"), ("commentaire", "texte")):
            with self.subTest(colonne=colonne):
                self.assert_refus(self.poster(self.a_delta, colonne, champ, "5"), 403, "Client archivé")
        self.assertFalse(TVADeclaration.objects.exists())

    def test_seule_la_cellule_modifiee_est_ecrite(self):
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, tva_acompte_1=1, tva_n_1=2,
                                      commentaire_tva_plus_1000="A")
        TVADeclaration.objects.filter(tva_client_annee=self.a_alpha).update(tva_solde=3)
        self.poster(self.a_alpha, "acompte_2", "montant", "9")
        decl = self.declaration()
        self.assertEqual((decl.tva_acompte_1, decl.tva_n_1, decl.tva_solde, decl.commentaire_tva_plus_1000,
                          decl.tva_acompte_2), (1, 2, 3, "A", 9))


# ----------------------------------------------------
#   VALIDER LES TÉLÉTRANSMISSIONS, PAGES SUPPRIMÉES, LIENS
# ----------------------------------------------------

class ValiderTests(BaseTVA):
    def test_ca3t_et_ca12(self):
        TVADeclaration.objects.create(tva_client_annee=self.t_alpha, statut_t1="VERT_CLAIR",
                                      statut_t4="VERT_CLAIR", statut_t2="ORANGE")
        TVADeclaration.objects.create(tva_client_annee=self.a_alpha, statut_acompte_1="VERT_CLAIR",
                                      statut_solde="VERT_CLAIR", statut_acompte_2="JAUNE")
        reponse = self.client.post(reverse("tva_valider_ca3t", args=[self.annee.pk]))
        self.assertRedirects(reponse, reverse("tva_gestion_ca3t"), fetch_redirect_response=False)
        decl = TVADeclaration.objects.get(tva_client_annee=self.t_alpha)
        self.assertEqual((decl.statut_t1, decl.statut_t2, decl.statut_t4),
                         ("VERT_FONCE", "ORANGE", "VERT_FONCE"))
        # La CA12 n'a pas bougé.
        self.assertEqual(TVADeclaration.objects.get(tva_client_annee=self.a_alpha).statut_acompte_1,
                         "VERT_CLAIR")
        self.client.post(reverse("tva_valider_ca12", args=[self.annee.pk]))
        decl = TVADeclaration.objects.get(tva_client_annee=self.a_alpha)
        self.assertEqual((decl.statut_acompte_1, decl.statut_acompte_2, decl.statut_solde),
                         ("VERT_FONCE", "JAUNE", "VERT_FONCE"))


class PagesDeDetailSupprimeesTests(BaseTVA):
    def test_routes_disparues(self):
        for nom in ("tva_saisie_ca3t", "tva_saisie_ca12"):
            with self.subTest(nom=nom), self.assertRaises(NoReverseMatch):
                reverse(nom, args=[self.t_alpha.pk])
        for regime, tca in (("ca3t", self.t_alpha), ("ca12", self.a_alpha)):
            with self.subTest(regime=regime):
                self.assertEqual(self.client.get(f"/dossiers/tva/module/client/{tca.pk}/{regime}/")
                                 .status_code, 404)

    def test_plus_aucun_lien_vers_une_page_de_detail(self):
        for nom in ("tva_gestion_ca3t", "tva_gestion_ca12"):
            self.assertNotIn("tva/module/client", self.ouvrir(nom).content.decode())


class LiensVersLaGestionTests(TestCase):
    """Hub client et Modules TVA : lien vers la page de gestion, ?annee= = id de TVAAnnee."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("marie", password="x", is_staff=True)
        annee = date.today().year   # le hub client prend l'année du jour
        for a in (annee - 3, annee - 2, annee - 1):
            TVAAnnee.objects.create(annee=a)
        cls.annee = TVAAnnee.objects.create(annee=annee)
        cls.inscriptions = {}
        for regime in ("CA3T", "CA12"):
            module = TVAModule.objects.create(annee=cls.annee, type=regime)
            client = Client.objects.create(nom=f"Client {regime}", forme_juridique="SARL")
            cls.inscriptions[regime] = TVAClientAnnee.objects.create(
                client=client, annee=cls.annee, module=module)

    def setUp(self):
        self.client.force_login(self.staff)
        self.assertNotEqual(self.annee.pk, self.annee.annee)

    def lien(self, regime):
        return f'href="{reverse(f"tva_gestion_{regime.lower()}")}?annee={self.annee.pk}"'

    def test_hub_client(self):
        for regime, tca in self.inscriptions.items():
            with self.subTest(regime=regime):
                reponse = self.client.get(reverse("client_hub", args=[tca.client_id]))
                self.assertEqual(reponse.status_code, 200)
                html = reponse.content.decode()
                self.assertIn(self.lien(regime), html)
                self.assertIn(f"TVA ({regime})", html)
                self.assertNotIn("tva/module/client", html)

    def test_modules_tva(self):
        for regime, tca in self.inscriptions.items():
            with self.subTest(regime=regime):
                html = self.client.get(reverse("tva_clients_module", args=[tca.module_id])).content.decode()
                self.assertIn(self.lien(regime), html)
                self.assertIn(f"Voir la gestion {regime}", html)
                self.assertNotIn(f"/tva/module/client/{tca.pk}/{regime.lower()}/", html)

    def test_le_lien_ouvre_la_bonne_annee(self):
        for regime in self.inscriptions:
            with self.subTest(regime=regime):
                reponse = self.client.get(f'{reverse(f"tva_gestion_{regime.lower()}")}?annee={self.annee.pk}')
                self.assertEqual(reponse.context["annee"], self.annee)
                self.assertContains(reponse, f"Client {regime}")
