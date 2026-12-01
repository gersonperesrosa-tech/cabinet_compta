from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from dossiers.models import AuditLog

AVANT = ("dossiers", "0026_tvadeclaration_responsable_declaration")
APRES = ("dossiers", "0027_masquer_mots_de_passe_audit")


def migrer(cible):
    MigrationExecutor(connection).migrate([cible])


def creer_ligne(metadata):
    return AuditLog.objects.create(app="x", action="POST sur login", metadata=metadata)


def lire(ligne):
    """Toutes les colonnes de la ligne."""
    return AuditLog.objects.filter(pk=ligne.pk).values().get()


class MasquageAncienJournalTests(TransactionTestCase):
    def setUp(self):
        migrer(AVANT)
        self.addCleanup(migrer, APRES)

    def test_mot_de_passe_en_clair_masque(self):
        ligne = creer_ligne({
            "path": "/login/",
            "method": "POST",
            "POST": {
                "username": ["quelquun"],
                "password": ["Secret-1"],
                "new_password1": ["Secret-2"],
                "Mot_De_Passe": ["Secret-3"],
                "csrfmiddlewaretoken": ["Jeton"],
            },
        })
        avant = lire(ligne)

        migrer(APRES)

        apres = lire(ligne)
        self.assertEqual(apres["metadata"], {
            "path": "/login/",
            "method": "POST",
            "POST": {
                "username": ["quelquun"],
                "password": ["***"],
                "new_password1": ["***"],
                "Mot_De_Passe": ["***"],
                "csrfmiddlewaretoken": ["***"],
            },
        })
        # Les autres colonnes (dont la date) ne bougent pas
        del avant["metadata"], apres["metadata"]
        self.assertEqual(apres, avant)

    def test_les_autres_lignes_sont_identiques(self):
        lignes = [
            creer_ligne({"path": "/x/", "method": "POST", "POST": {"nom": ["Alpha", "Beta"]}}),
            creer_ligne({"salarie": 3, "password": "hors du POST"}),
            creer_ligne({"POST": "pas un dictionnaire"}),
            creer_ligne(["une", "liste"]),
            creer_ligne({}),
            creer_ligne(None),
        ]
        avant = [lire(ligne) for ligne in lignes]

        migrer(APRES)

        self.assertEqual([lire(ligne) for ligne in lignes], avant)

    def test_retour_arriere_sans_effet(self):
        ligne = creer_ligne({"POST": {"password": ["Secret-1"]}})
        migrer(APRES)
        migrer(AVANT)
        self.assertEqual(lire(ligne)["metadata"], {"POST": {"password": ["***"]}})
