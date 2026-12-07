from django import template

register = template.Library()

@register.filter
def strip_zeros(value):
    if value in (None, ""):
        return ""
    try:
        f = float(value)
        return ('%f' % f).rstrip('0').rstrip('.')
    except:
        return value

@register.filter
def format_tva(value):
    """
    Formate les montants TVA :
    - supprime .00
    - supprime les zéros inutiles
    - ajoute des espaces pour les milliers
    """
    if value in (None, ""):
        return ""

    try:
        # Convertit en float
        f = float(value)

        # Supprime les zéros inutiles
        cleaned = ('%f' % f).rstrip('0').rstrip('.')

        # Séparation des milliers avec espace
        if '.' in cleaned:
            entier, decimal = cleaned.split('.')
            entier = f"{int(entier):,}".replace(",", " ")
            return f"{entier}.{decimal}"
        else:
            return f"{int(cleaned):,}".replace(",", " ")

    except:
        return value
