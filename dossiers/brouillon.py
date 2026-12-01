"""Ouvrir une page ne crée rien en base : la ligne n'est créée qu'à « Enregistrer »."""

from django.db.models import CharField, TextField


def ligne_ou_brouillon(request, modele, **cles):
    """Page de saisie : la ligne enregistrée, sinon un brouillon qui n'est pas en base.

    En POST, la ligne est créée si elle n'existe pas.
    """
    if request.method == "POST":
        return modele.objects.get_or_create(**cles)[0]
    return modele.objects.filter(**cles).first() or modele(**cles)


def declaration_vide(modele, **cles):
    """Page de gestion : ligne vide, statuts « blanc », pour un client sans déclaration.

    N'est jamais enregistrée.
    """
    ligne = modele(**cles)
    for champ in modele._meta.concrete_fields:
        if not isinstance(champ, (CharField, TextField)):
            continue
        if champ.name.startswith("statut"):
            setattr(ligne, champ.name, "BLANC")
        elif getattr(ligne, champ.name) is None:
            setattr(ligne, champ.name, "")
    return ligne
