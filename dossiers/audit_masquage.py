"""Masquage des champs sensibles du journal d'audit.

Source unique pour le code applicatif (`AuditMiddleware`, « État des données »).
La migration `0027_masquer_mots_de_passe_audit` en garde sa propre copie figée.
"""

# Champs jamais écrits en clair dans le journal d'audit
CHAMPS_MASQUES = ("password", "mot_de_passe", "csrfmiddlewaretoken")


def masquer_champs(champs):
    """Copie de {nom du champ: valeurs}, champs sensibles remplacés par ["***"]."""
    return {
        champ: ["***"] if any(mot in champ.lower() for mot in CHAMPS_MASQUES) else valeurs
        for champ, valeurs in champs.items()
    }
