"""Cellule modifiable : partie serveur commune à toutes les pages de gestion.

Voir docs/theme.md § 6. Le navigateur (static/js/cellule.js) envoie en POST,
avec le jeton CSRF, un JSON :
    {"ligne": …, "colonne": …, "champ": …, "valeur": nouvelle, "avant": affichée}
« avant » est la valeur que la page affichait : si la base a changé depuis,
l'enregistrement est refusé (conflit, code 409) au lieu d'écraser.

Chaque page a son point d'entrée (ex. tva_ca3m_cellule) qui vérifie ce qui lui
est propre (inscription au module, colonne, valeurs permises), puis appelle
enregistrer_cellule(). Réponse : {"ok": true, …} ou {"ok": false, "erreur": …}.
"""

import json
import re
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import JsonResponse

from dossiers.audit import audit
from dossiers.templatetags.theme import initiales

MESSAGE_CONFLIT = (
    "Cette valeur a été modifiée par quelqu'un d'autre depuis l'ouverture de la page. "
    "Rechargez la page pour voir la valeur actuelle."
)
MESSAGE_ENTIERS = "Montant en euros entiers : pas de centimes (ex. 1 240)."

# Plus grand montant d'un DecimalField(max_digits=10, decimal_places=2)
MONTANT_MAXIMUM = Decimal("99999999")

_ENTIER = re.compile(r"^-?\d+$")
_ESPACES = (" ", " ", " ")


class CelluleRefusee(Exception):
    """Enregistrement refusé, avec un message lisible par l'utilisateur."""

    def __init__(self, message, statut=400):
        super().__init__(message)
        self.message = message
        self.statut = statut


def reponse_refus(erreur):
    return JsonResponse({"ok": False, "erreur": erreur.message}, status=erreur.statut)


# ----------------------------------------------------
#   LECTURE DE LA REQUÊTE
# ----------------------------------------------------

def verifier_cabinet(user):
    """Réservé au personnel du cabinet (en plus de cabinet_compta/acces.py)."""
    if not (user.is_authenticated and (user.is_staff or user.is_superuser)):
        raise CelluleRefusee("Réservé au personnel du cabinet.", 403)


def verifier_client_modifiable(client):
    """Même règle que le reste du logiciel : un client archivé est en lecture seule."""
    if client.archive:
        raise CelluleRefusee("Client archivé : consultation seulement, aucune modification.", 403)


def lire_donnees(request):
    try:
        donnees = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        donnees = None
    if not isinstance(donnees, dict):
        raise CelluleRefusee("Requête illisible. Rechargez la page.")
    return donnees


def texte(donnees, cle):
    """Valeur texte d'un paramètre ("" si absent) ; un nombre entier est accepté."""
    valeur = donnees.get(cle)
    if valeur is None:
        return ""
    if isinstance(valeur, int) and not isinstance(valeur, bool):
        return str(valeur)
    if isinstance(valeur, str):
        return valeur
    raise CelluleRefusee("Requête illisible. Rechargez la page.")


def entier(donnees, cle):
    try:
        return int(texte(donnees, cle))
    except ValueError:
        raise CelluleRefusee("Requête illisible. Rechargez la page.") from None


# ----------------------------------------------------
#   MONTANTS EN EUROS ENTIERS (TVA, fiscalité)
# ----------------------------------------------------

def analyser_montant_entier(saisie):
    """Montant saisi à la française → Decimal entier, ou None si vide (effacé).

    Accepte « 1 240 », « 1240 », « 1 240 € », « -350 ». Refuse toute décimale
    (« 1 240,50 », « 1240.5 ») sans arrondir, et tout le reste.
    """
    brut = saisie.replace("€", "")
    for espace in _ESPACES:
        brut = brut.replace(espace, "")
    if brut == "":
        return None
    if "," in brut or "." in brut:
        raise CelluleRefusee(MESSAGE_ENTIERS)
    if not _ENTIER.match(brut):
        raise CelluleRefusee("Montant invalide : chiffres uniquement (ex. 1 240).")
    valeur = Decimal(brut)
    if abs(valeur) > MONTANT_MAXIMUM:
        raise CelluleRefusee("Montant trop grand.")
    return valeur


def lire_montant_affiche(valeur):
    """Valeur « avant » renvoyée par la page (format machine : "", "1240", "1240.50")."""
    if valeur == "":
        return None
    try:
        return Decimal(valeur)
    except InvalidOperation:
        raise CelluleRefusee("Requête illisible. Rechargez la page.") from None


def montant_brut(valeur):
    """Format machine pour l'attribut data-valeur : "" , "1240" ou "1240.50"."""
    if valeur is None:
        return ""
    valeur = Decimal(valeur)
    return str(int(valeur)) if valeur == valeur.to_integral_value() else f"{valeur:.2f}"


def format_montant(valeur):
    """Affichage français : « 1 240 » (et « 1 240,50 » pour un ancien montant à centimes)."""
    if valeur is None:
        return ""
    valeur = Decimal(valeur)
    if valeur == valeur.to_integral_value():
        return f"{int(valeur):,}".replace(",", " ")
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


def comparer_montant(valeur):
    return None if valeur is None else Decimal(valeur)


# ----------------------------------------------------
#   ENREGISTREMENT
# ----------------------------------------------------

def enregistrer_cellule(*, request, modele, cles, champ, nouvelle, avant, client,
                        normaliser=lambda v: v, afficher=str, champ_initiales=None,
                        verrou=None, app="dossiers", libelle=""):
    """Enregistre une cellule et renvoie {"ancienne", "nouvelle", "initiales", "change"}.

    - modele, cles : la ligne visée (modele.objects.filter(**cles)). Elle est
      créée à son premier enregistrement seulement, jamais à l'affichage.
    - normaliser : rend comparables la valeur en base, « avant » et « nouvelle »
      (ex. statut « NONE » = « BLANC »).
    - champ_initiales : reçoit les initiales de l'utilisateur (même format que
      la barre du haut : dossiers.templatetags.theme.initiales).
    - verrou : QuerySet de la ligne parente, verrouillée pendant l'écriture
      (évite deux créations simultanées de la même ligne).
    Conflit : CelluleRefusee 409, rien n'est écrit. Toute modification est
    inscrite dans le journal d'audit, avec l'ancienne et la nouvelle valeur.
    """
    initiales_user = initiales(request.user)[:3]
    with transaction.atomic():
        if verrou is not None:
            list(verrou.select_for_update())
        ligne = modele.objects.select_for_update().filter(**cles).order_by("pk").first()
        actuelle = getattr(ligne, champ) if ligne is not None else None

        if normaliser(actuelle) != normaliser(avant):
            raise CelluleRefusee(MESSAGE_CONFLIT, 409)

        if normaliser(actuelle) == normaliser(nouvelle):
            return {
                "ancienne": actuelle, "nouvelle": actuelle, "change": False,
                "initiales": getattr(ligne, champ_initiales, "") if champ_initiales and ligne else "",
            }

        modifies = [champ]
        if ligne is None:
            ligne = modele(**cles)
        setattr(ligne, champ, nouvelle)
        if champ_initiales:
            setattr(ligne, champ_initiales, initiales_user)
            modifies.append(champ_initiales)
        if ligne.pk is None:
            ligne.save()
        else:
            modifies += [f.name for f in modele._meta.concrete_fields if getattr(f, "auto_now", False)]
            ligne.save(update_fields=modifies)

        audit(
            client, request.user,
            f"{libelle} : {afficher(actuelle) or '(vide)'} → {afficher(nouvelle) or '(vide)'}"[:255],
            metadata={
                "modele": modele._meta.label,
                "id": ligne.pk,
                "champ": champ,
                "ancienne": None if actuelle is None else str(actuelle),
                "nouvelle": None if nouvelle is None else str(nouvelle),
            },
            app=app,
        )
    return {"ancienne": actuelle, "nouvelle": nouvelle, "change": True,
            "initiales": initiales_user if champ_initiales else ""}
