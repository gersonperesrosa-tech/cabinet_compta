"""Cellule modifiable : partie serveur commune à toutes les pages de gestion.

Voir docs/theme.md § 6. Le navigateur (static/js/cellule.js) envoie en POST,
avec le jeton CSRF, un JSON :
    {"ligne": …, "colonne": …, "champ": …, "valeur": nouvelle, "avant": affichée}
« avant » est la valeur que la page affichait : si la base a changé depuis,
l'enregistrement est refusé (conflit, code 409) au lieu d'écraser.

Chaque page (ou famille de pages) a son point d'entrée (ex. tva_cellule pour
toute la TVA) qui vérifie ce qui lui est propre (inscription au module), puis
déclare ses colonnes : {colonne: (libellé, {champ: description})}, chaque
description étant un Montant, un MontantTexte (montant enregistré en texte),
un Statut, un Texte, une Date, un Mois ou une Case (ci-dessous). La fonction
enregistrer() fait le reste. Réponse : {"ok": true, …} ou {"ok": false, "erreur": …}.

Valeurs dépendantes : enregistrer(..., dependants=fonction(ligne)) ajoute à la
réponse {"dependants": {nom: {"valeur", "affichage"}}} ; cellule.js met à jour,
dans la même ligne du tableau, les éléments data-cell-dependant="nom"
(ex. le total CA12 après un acompte).
"""

import datetime
import json
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from django.http import JsonResponse

from dossiers.audit import audit
from dossiers.templatetags.theme import initiales

MESSAGE_CONFLIT = (
    "Cette valeur a été modifiée par quelqu'un d'autre depuis l'ouverture de la page. "
    "Rechargez la page pour voir la valeur actuelle."
)
MESSAGE_LIGNE_DISPARUE = "Cette ligne n'existe plus (supprimée entre-temps). Rechargez la page."
MESSAGE_DATE = "Date invalide : jj/mm/aaaa (ex. 15/03/2026)."
MESSAGE_ENTIERS = "Montant en euros entiers : pas de centimes (ex. 1 240)."
MESSAGE_MOIS = "Mois invalide : mm/aaaa (ex. 10/2026)."

# Plus grand montant d'un DecimalField(max_digits=10, decimal_places=2)
MONTANT_MAXIMUM = Decimal("99999999")

_ENTIER = re.compile(r"^-?\d+$")
_DECIMAL = re.compile(r"^-?\d+(?:[.,]\d{1,2})?$")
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


def analyser_montant_centimes(saisie):
    """Montant saisi à la française, centimes permis → Decimal, ou None si vide.

    Accepte « 12 345,50 », « 12345.5 », « 12 345 € », « -350 » ; refuse plus de
    deux décimales et tout le reste. La valeur est enregistrée telle quelle
    (ex. CA actuel du suivi comptable, affiché en euros entiers).
    """
    brut = saisie.replace("€", "")
    for espace in _ESPACES:
        brut = brut.replace(espace, "")
    if brut == "":
        return None
    if not _DECIMAL.match(brut):
        raise CelluleRefusee("Montant invalide : chiffres, virgule et 2 décimales au plus (ex. 12 345,50).")
    valeur = Decimal(brut.replace(",", "."))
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
#   MONTANTS ENREGISTRÉS EN TEXTE (IS, CFE, CVAE, TVS)
# ----------------------------------------------------
# Champs CharField : le texte tapé est gardé tel quel (« 391+413 »,
# « ROLE SUPP EN 2027 »). Lecture : « € » et espaces (insécables compris)
# ignorés, virgule ou point décimal.
#   nombre : « 1240 », « 1 234,00 € »     → euros entiers, compté ;
#   calcul : « 391+413 », « 416-16 »       → résultat en euros entiers, compté ;
#   libre  : tout autre texte (« N/A »)    → affiché tel quel, non compté.

_NOMBRE = r"\d+(?:[.,]\d+)?"
_CALCUL = re.compile(rf"[+-]?{_NOMBRE}(?:[+-]{_NOMBRE})*")
_TERME = re.compile(rf"[+-]?{_NOMBRE}")
_SANS_ESPACES = re.compile(r"[\s€]")  # \s : espaces insécables compris

MESSAGE_SEUIL = "Au-dessus du seuil de {} € : acomptes obligatoires"


def arrondi_euro(valeur):
    """Euros entiers, 0,50 vers le haut (en valeur absolue)."""
    return Decimal(valeur).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def lire_montant_texte(valeur):
    """Lecture d'un montant enregistré en texte.

    Renvoie (sorte, montant) : sorte = "vide", "nombre", "calcul" ou "libre" ;
    montant = Decimal en euros entiers (nombre, calcul) ou None.
    """
    texte_saisi = (valeur or "").strip()
    if texte_saisi == "":
        return "vide", None
    brut = _SANS_ESPACES.sub("", texte_saisi)
    if not brut or not _CALCUL.fullmatch(brut):
        return "libre", None
    termes = _TERME.findall(brut)
    total = sum((Decimal(t.replace(",", ".")) for t in termes), Decimal(0))
    return ("nombre" if len(termes) == 1 else "calcul"), arrondi_euro(total)


def montant_chiffre(valeur):
    """Montant compté dans les totaux (Decimal en euros entiers), ou None."""
    return lire_montant_texte(valeur)[1]


def somme_montants_texte(valeurs):
    """Somme des montants chiffrés ; None s'il n'y en a aucun (total vide)."""
    chiffres = [m for m in map(montant_chiffre, valeurs) if m is not None]
    return sum(chiffres, Decimal(0)) if chiffres else None


def depasse_seuil(montant, seuil):
    return montant is not None and seuil is not None and montant > seuil


def apparence_montant_texte(valeur, seuil=None):
    """Affichage d'un montant texte : {"affichage", "titre", "libre", "seuil"}.

    titre : texte au survol propre à la valeur (calcul ou texte libre), vide
    sinon (la page garde alors son indication). seuil : Decimal ou None.
    """
    sorte, montant = lire_montant_texte(valeur)
    texte_saisi = (valeur or "").strip()
    if sorte == "libre":
        affichage, titre = texte_saisi, texte_saisi
    elif sorte == "calcul":
        affichage, titre = format_montant(montant), f"Saisi : {texte_saisi}"
    else:
        affichage, titre = format_montant(montant), ""
    return {"affichage": affichage, "titre": titre, "libre": sorte == "libre",
            "seuil": depasse_seuil(montant, seuil)}


def message_seuil(seuil):
    """Texte au survol de la marque « Seuil » (seuil : Decimal)."""
    return MESSAGE_SEUIL.format(format_montant(arrondi_euro(seuil)))


# ----------------------------------------------------
#   ENREGISTREMENT
# ----------------------------------------------------

def enregistrer_cellule(*, request, modele, cles, champ, nouvelle, avant, client,
                        normaliser=lambda v: v, afficher=str, champ_initiales=None,
                        verrou=None, app="dossiers", libelle="", creer=True,
                        lire_ligne=None, ecrire_ligne=None):
    """Enregistre une cellule et renvoie {"ancienne", "nouvelle", "initiales", "change"}.

    - modele, cles : la ligne visée (modele.objects.filter(**cles)). Elle est
      créée à son premier enregistrement seulement, jamais à l'affichage.
    - normaliser : rend comparables la valeur en base, « avant » et « nouvelle »
      (ex. statut « NONE » = « BLANC »).
    - champ_initiales : reçoit les initiales de l'utilisateur (même format que
      la barre du haut : dossiers.templatetags.theme.initiales).
    - verrou : QuerySet de la ligne parente, verrouillée pendant l'écriture
      (évite deux créations simultanées de la même ligne).
    - creer=False : la ligne doit exister (ex. un véhicule de la TVS, créé par
      son propre bouton) ; supprimée entre-temps → refus 404, jamais recréée.
    - lire_ligne(ligne ou None) : valeur comparée à « avant » quand elle n'est
      pas le champ lui-même (ex. statut AFFICHÉ du suivi comptable) ;
      ecrire_ligne(ligne, nouvelle) : écrit la valeur et renvoie la liste des
      champs modifiés (ex. statut + statut_mois). Par défaut : le champ seul.
    Conflit : CelluleRefusee 409, rien n'est écrit. Toute modification est
    inscrite dans le journal d'audit, avec l'ancienne et la nouvelle valeur.
    """
    initiales_user = initiales(request.user)[:3]
    with transaction.atomic():
        if verrou is not None:
            list(verrou.select_for_update())
        ligne = modele.objects.select_for_update().filter(**cles).order_by("pk").first()
        if ligne is None and not creer:
            raise CelluleRefusee(MESSAGE_LIGNE_DISPARUE, 404)
        if lire_ligne is not None:
            actuelle = lire_ligne(ligne)
        else:
            actuelle = getattr(ligne, champ) if ligne is not None else None

        if normaliser(actuelle) != normaliser(avant):
            raise CelluleRefusee(MESSAGE_CONFLIT, 409)

        if normaliser(actuelle) == normaliser(nouvelle):
            return {
                "ancienne": actuelle, "nouvelle": actuelle, "change": False, "ligne": ligne,
                "initiales": getattr(ligne, champ_initiales, "") if champ_initiales and ligne else "",
            }

        if ligne is None:
            ligne = modele(**cles)
        if ecrire_ligne is not None:
            modifies = list(ecrire_ligne(ligne, nouvelle))
        else:
            modifies = [champ]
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
    return {"ancienne": actuelle, "nouvelle": nouvelle, "change": True, "ligne": ligne,
            "initiales": initiales_user if champ_initiales else ""}


# ----------------------------------------------------
#   DESCRIPTIONS DE CHAMP (types de cellule)
# ----------------------------------------------------
# Chaque description sait : lire la saisie (lire), lire la valeur « avant »
# renvoyée par la page (lire_avant), comparer (normaliser), afficher pour
# l'audit (afficher) et préparer la réponse JSON (reponse).
#   nom        : mot ajouté au libellé de l'audit (« montant », « statut »),
#                None pour n'afficher que le libellé de la colonne.
#   initiales  : champ qui reçoit les initiales de l'utilisateur, ou None.

class Montant:
    """Montant en euros entiers (TVA, fiscalité).

    zero_vide : un 0 enregistré vaut « pas de valeur » (affiché vide, égal à
    vide pour le contrôle de conflit). Ex. TVA N-1 de la CA12, où l'ancienne
    saisie enregistrait 0 pour une case vide.
    vide_en_base : valeur enregistrée quand la saisie est vide, pour un champ
    qui ne peut pas être vide en base (ex. montant des Dividendes : 0, avec
    zero_vide). None par défaut (champ vidé).
    centimes : la saisie accepte les centimes (« 12 345,50 »), enregistrés tels
    quels ; l'affichage est en euros entiers (0,50 vers le haut). Ex. CA actuel
    du suivi comptable. Sans cette option (TVA, fiscalité), les centimes sont
    refusés.
    """

    def __init__(self, champ, *, initiales=None, nom="montant", zero_vide=False, vide_en_base=None,
                 centimes=False):
        self.champ, self.initiales, self.nom = champ, initiales, nom
        self.zero_vide = zero_vide
        self.vide_en_base = vide_en_base
        self.centimes = centimes

    def _vide_si_zero(self, valeur):
        if self.zero_vide and valeur is not None and Decimal(valeur) == 0:
            return None
        return valeur

    def lire(self, saisie):
        valeur = analyser_montant_centimes(saisie) if self.centimes else analyser_montant_entier(saisie)
        return self.vide_en_base if valeur is None else valeur

    def lire_avant(self, avant):
        return lire_montant_affiche(avant)

    def normaliser(self, valeur):
        return comparer_montant(self._vide_si_zero(valeur))

    def afficher(self, valeur):
        return format_montant(valeur)

    def affichage(self, valeur):
        """Texte affiché dans la page (euros entiers avec l'option centimes)."""
        if self.centimes and valeur is not None:
            return format_montant(arrondi_euro(valeur))
        return format_montant(valeur)

    def reponse(self, valeur):
        valeur = self._vide_si_zero(valeur)
        return {"valeur": montant_brut(valeur), "affichage": self.affichage(valeur)}


class Statut:
    """Pastille : un code parmi une liste permise (ex. dossiers/tva_statuts.py).

    normaliser(code) rend comparables les anciens codes (ex. NONE = BLANC),
    classe(code) et libelle(code) servent à l'affichage.
    """

    def __init__(self, champ, *, codes, normaliser, classe, libelle, initiales=None, nom="statut"):
        self.champ, self.initiales, self.nom = champ, initiales, nom
        self.codes = list(codes)
        self._normaliser, self._classe, self._libelle = normaliser, classe, libelle

    def lire(self, saisie):
        if saisie not in self.codes:
            raise CelluleRefusee("Statut inconnu. Rechargez la page.")
        return saisie

    def lire_avant(self, avant):
        return avant

    def normaliser(self, valeur):
        return self._normaliser(valeur)

    def afficher(self, valeur):
        return self._libelle(valeur)

    def reponse(self, valeur):
        code = self._normaliser(valeur)
        return {"valeur": code, "classe": self._classe(code), "libelle": self._libelle(code)}


class Texte:
    """Texte court sur une ligne.

    - longueur_max : nombre de caractères permis (message_longueur si dépassé) ;
    - majuscules : la saisie est mise en majuscules avant les contrôles ;
    - permis : expression régulière que toute la valeur doit respecter
      (message_permis sinon), ex. r"[A-Z]*" ;
    - vide_permis : une saisie vide efface (valeur "").
    Les espaces de début et de fin sont retirés. Pas d'initiales par défaut.
    """

    def __init__(self, champ, *, longueur_max, majuscules=False, permis=None,
                 message_permis="Caractères non permis.", message_longueur=None,
                 vide_permis=True, initiales=None, nom=None):
        self.champ, self.initiales, self.nom = champ, initiales, nom
        self.longueur_max = longueur_max
        self.majuscules = majuscules
        self.permis = re.compile(permis) if permis else None
        self.message_permis = message_permis
        self.message_longueur = message_longueur or f"{longueur_max} caractères maximum."
        self.vide_permis = vide_permis

    def lire(self, saisie):
        valeur = saisie.strip()
        if self.majuscules:
            valeur = valeur.upper()
        if valeur == "":
            if not self.vide_permis:
                raise CelluleRefusee("Ce champ ne peut pas être vide.")
            return ""
        if self.permis is not None and not self.permis.fullmatch(valeur):
            raise CelluleRefusee(self.message_permis)
        if len(valeur) > self.longueur_max:
            raise CelluleRefusee(self.message_longueur)
        return valeur

    def lire_avant(self, avant):
        return avant

    def normaliser(self, valeur):
        # Retours à la ligne Windows (ancien formulaire) = ceux de la page.
        return (valeur or "").replace("\r\n", "\n").replace("\r", "\n")

    def afficher(self, valeur):
        return valeur or ""

    def reponse(self, valeur):
        return {"valeur": valeur or "", "affichage": valeur or ""}


class MontantTexte:
    """Montant enregistré en texte (champ CharField : IS, CFE, CVAE, TVS).

    Le texte tapé est enregistré tel quel (espaces de début et de fin retirés),
    longueur_max caractères ; vide permis (""). Le conflit se contrôle sur le
    texte enregistré. Affichage : apparence_montant_texte (nombre ou calcul en
    euros entiers, texte libre tel quel).
    seuil : fonction sans argument → Decimal ou None (seuil lu en base au
    moment de la réponse) ; la réponse dit alors si la valeur le dépasse.
    """

    def __init__(self, champ, *, initiales=None, nom="montant", longueur_max=255, seuil=None):
        self.champ, self.initiales, self.nom = champ, initiales, nom
        self.longueur_max = longueur_max
        self.seuil = seuil

    def lire(self, saisie):
        valeur = saisie.strip()
        if len(valeur) > self.longueur_max:
            raise CelluleRefusee(f"{self.longueur_max} caractères maximum.")
        return valeur

    def lire_avant(self, avant):
        return avant

    def normaliser(self, valeur):
        return valeur or ""

    def afficher(self, valeur):
        return valeur or ""

    def reponse(self, valeur):
        seuil = self.seuil() if self.seuil else None
        return {"valeur": valeur or "", **apparence_montant_texte(valeur, seuil)}


_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$")


def analyser_date(saisie):
    """Date saisie à la française → datetime.date, ou None si vide (effacée).

    Accepte « 15/03/2026 », « 5/3/2026 » et « 15/03/26 » (→ 2026). Refuse
    tout le reste, et les dates qui n'existent pas (31/02/2026).
    """
    brut = saisie.strip()
    if brut == "":
        return None
    trouve = _DATE.match(brut)
    if not trouve:
        raise CelluleRefusee(MESSAGE_DATE)
    jour, mois, annee = (int(x) for x in trouve.groups())
    if len(trouve.group(3)) == 2:
        annee += 2000
    if not 1900 <= annee <= 2999:
        raise CelluleRefusee(MESSAGE_DATE)
    try:
        return datetime.date(annee, mois, jour)
    except ValueError:
        raise CelluleRefusee(MESSAGE_DATE) from None


def date_brute(valeur):
    """Format machine pour data-valeur : "" ou "2026-03-15"."""
    return valeur.isoformat() if valeur else ""


def format_date(valeur):
    """Affichage : « 15/03/2026 », "" sans date."""
    return valeur.strftime("%d/%m/%Y") if valeur else ""


class Date:
    """Date (DateField) : saisie jj/mm/aaaa (analyser_date), vide permis.

    La page renvoie « avant » au format machine (date_brute, AAAA-MM-JJ).
    """

    def __init__(self, champ, *, initiales=None, nom=None):
        self.champ, self.initiales, self.nom = champ, initiales, nom

    def lire(self, saisie):
        return analyser_date(saisie)

    def lire_avant(self, avant):
        if avant == "":
            return None
        try:
            return datetime.date.fromisoformat(avant)
        except ValueError:
            raise CelluleRefusee("Requête illisible. Rechargez la page.") from None

    def normaliser(self, valeur):
        return valeur or None

    def afficher(self, valeur):
        return format_date(valeur)

    def reponse(self, valeur):
        return {"valeur": date_brute(valeur), "affichage": format_date(valeur)}


_MOIS = re.compile(r"^(\d{1,2})[/.-](\d{2}|\d{4})$")
_MOIS_COLLE = re.compile(r"^(\d{2})(\d{4})$")


def analyser_mois(saisie):
    """Mois saisi → texte « MM/AAAA », ou "" si vide (effacé).

    Accepte « 10/2026 », « 10/26 », « 1/2026 », « 102026 », « 10-2026 »,
    « 10.2026 », « 10-26 », « 10.26 ». Refuse un mois impossible (13/2026)
    et tout le reste.
    """
    brut = saisie.strip()
    if brut == "":
        return ""
    trouve = _MOIS.match(brut) or _MOIS_COLLE.match(brut)
    if not trouve:
        raise CelluleRefusee(MESSAGE_MOIS)
    mois, annee = int(trouve.group(1)), int(trouve.group(2))
    if len(trouve.group(2)) == 2:
        annee += 2000
    if not 1 <= mois <= 12 or not 1900 <= annee <= 2999:
        raise CelluleRefusee(MESSAGE_MOIS)
    return f"{mois:02d}/{annee}"


class Mois:
    """Mois (CharField) : saisie analyser_mois, enregistré « MM/AAAA », vide permis.

    Le conflit se contrôle sur le texte enregistré : une ancienne valeur écrite
    autrement (« 062026 », « 11/26 ») est affichée et comparée telle quelle.
    """

    def __init__(self, champ, *, initiales=None, nom=None):
        self.champ, self.initiales, self.nom = champ, initiales, nom

    def lire(self, saisie):
        return analyser_mois(saisie)

    def lire_avant(self, avant):
        return avant

    def normaliser(self, valeur):
        return valeur or ""

    def afficher(self, valeur):
        return valeur or ""

    def reponse(self, valeur):
        return {"valeur": valeur or "", "affichage": valeur or ""}


class Case:
    """Case à cocher (BooleanField) : « 1 » = cochée, « » = décochée.

    La page envoie la nouvelle valeur et celle qu'elle affichait (« avant »).
    """

    VRAI, FAUX = "1", ""

    def __init__(self, champ, *, initiales=None, nom=None):
        self.champ, self.initiales, self.nom = champ, initiales, nom

    def lire(self, saisie):
        if saisie not in (self.VRAI, self.FAUX):
            raise CelluleRefusee("Requête illisible. Rechargez la page.")
        return saisie == self.VRAI

    def lire_avant(self, avant):
        return self.lire(avant)

    def normaliser(self, valeur):
        return bool(valeur)

    def afficher(self, valeur):
        return "cochée" if valeur else "décochée"

    def reponse(self, valeur):
        return {"valeur": self.VRAI if valeur else self.FAUX}


def description_declaree(colonnes, colonne, champ):
    """(libellé de la colonne, description) d'après la déclaration d'une page.

    colonnes = {colonne: (libellé, {champ: description})}. Toute colonne ou
    tout champ non déclaré est refusé.
    """
    if colonne not in colonnes:
        raise CelluleRefusee("Colonne inconnue. Rechargez la page.")
    libelle, champs = colonnes[colonne]
    if champ not in champs:
        raise CelluleRefusee("Requête illisible. Rechargez la page.")
    return libelle, champs[champ]


def enregistrer(*, request, donnees, description, modele, cles, client, verrou=None,
                app="dossiers", libelle="", dependants=None, creer=True):
    """Lit valeur et « avant » selon la description, enregistre, renvoie la réponse JSON (dict).

    dependants : fonction(ligne enregistrée, ou None) → {nom: {"valeur", "affichage"}},
    valeurs calculées de la même ligne à mettre à jour dans la page.
    """
    resultat = enregistrer_cellule(
        request=request,
        modele=modele,
        cles=cles,
        champ=description.champ,
        nouvelle=description.lire(texte(donnees, "valeur")),
        avant=description.lire_avant(texte(donnees, "avant")),
        client=client,
        normaliser=description.normaliser,
        afficher=description.afficher,
        champ_initiales=description.initiales,
        verrou=verrou,
        app=app,
        libelle=", ".join(p for p in (libelle, description.nom) if p),
        creer=creer,
        lire_ligne=getattr(description, "lire_ligne", None),
        ecrire_ligne=getattr(description, "ecrire_ligne", None),
    )
    reponse = {"ok": True, "initiales": resultat["initiales"] or "",
               **description.reponse(resultat["nouvelle"])}
    if dependants is not None:
        reponse["dependants"] = dependants(resultat["ligne"])
    return reponse
