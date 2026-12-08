"""Statuts des déclarations de TVA : codes en base, pastilles et libellés affichés.

Les codes enregistrés (TVADeclaration.TVA_STATUTS) ne changent pas. « BLANC »,
« NONE » (valeur par défaut du modèle, hors des choix) et toute valeur
inconnue s'affichent « À faire » (docs/theme.md § 3).
"""

A_FAIRE = "BLANC"

# (code en base, classe de la pastille .dot, libellé affiché), dans l'ordre
# de la palette et de la légende (docs/theme.md § 5, Pastilles de déclaration).
PASTILLES = [
    ("BLANC", "", "À faire"),
    ("ORANGE", "a-envoyer", "À envoyer client"),
    ("JAUNE", "envoye", "Envoyé client"),
    ("VERT_CLAIR", "teletransmis", "Télétransmis"),
    ("VERT_FONCE", "accepte", "Accepté"),
    ("ROUGE", "rejete", "Rejeté"),
    ("NA", "non-concerne", "Non concerné"),
]

CODES = [code for code, _, _ in PASTILLES]
_PAR_CODE = {code: (classe, libelle) for code, classe, libelle in PASTILLES}

# Comptage des indicateurs
ACCEPTE = {"VERT_FONCE"}
ATTENTE_CLIENT = {"ORANGE", "JAUNE"}
# Déclaration traitée (bouton « Masquer les déclarations traitées », 4.3d) :
# Télétransmis, Accepté, Non concerné. Ordre de la palette.
TRAITE = ("VERT_CLAIR", "VERT_FONCE", "NA")


def normaliser(code):
    """Code connu, sinon « BLANC » (NONE, vide, valeur inconnue)."""
    return code if code in _PAR_CODE else A_FAIRE


def classe(code):
    return _PAR_CODE[normaliser(code)][0]


def libelle(code):
    return _PAR_CODE[normaliser(code)][1]


# Mois des déclarations mensuelles : suffixe des champs, nom court, nom complet
MOIS = [
    ("janvier", "Janv.", "janvier"),
    ("fevrier", "Févr.", "février"),
    ("mars", "Mars", "mars"),
    ("avril", "Avr.", "avril"),
    ("mai", "Mai", "mai"),
    ("juin", "Juin", "juin"),
    ("juillet", "Juil.", "juillet"),
    ("aout", "Août", "août"),
    ("septembre", "Sept.", "septembre"),
    ("octobre", "Oct.", "octobre"),
    ("novembre", "Nov.", "novembre"),
    ("decembre", "Déc.", "décembre"),
]
CLES_MOIS = [cle for cle, _, _ in MOIS]
NOM_MOIS = {cle: nom for cle, _, nom in MOIS}
