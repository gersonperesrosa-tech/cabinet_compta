"""Statut du suivi comptable dans les templates (règle : dossiers/statut_suivi.py)."""

from django import template

from dossiers import statut_suivi as regle

register = template.Library()


@register.filter
def statut_suivi(suivi):
    """Statut affiché d'une ligne SuiviComptable (ou None) : a_faire, en_cours, termine."""
    return regle.statut_affiche(suivi)


@register.filter
def libelle_statut_suivi(statut):
    """« À faire », « En cours » ou « Terminé »."""
    return regle.LIBELLES.get(statut, regle.LIBELLES[regle.A_FAIRE])


@register.filter
def classe_statut_suivi(statut):
    """Classe d'état de l'icône .suivi-doc (document du suivi comptable) : is-todo, is-doing, is-done."""
    return regle.CLASSES_ICONE.get(statut, regle.CLASSES_ICONE[regle.A_FAIRE])
