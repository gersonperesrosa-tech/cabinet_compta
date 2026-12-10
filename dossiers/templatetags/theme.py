"""Templatetags du nouveau thème : icônes, menu latéral, barre du haut.

    {% load theme %}
    {% icone "recherche" %}          SVG en ligne, trait simple
    {% icone "recherche" "grande" %} classe CSS ajoutée à .icon
    {% menu_lateral %}               menu du rôle de l'utilisateur
    {% barre_du_haut %}              recherche, Notes, Tâches, utilisateur
"""

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from cabinet_compta import acces
from cabinet_compta.menu import construire_menu, libelle_role


register = template.Library()


# Une icône = un nom. Tracés maison (viewBox 24 × 24), trait currentColor.
# Contenu fixe écrit ici : jamais de donnée saisie.
ICONES = {
    "accueil": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "livre": '<path d="M5 4h11a2 2 0 012 2v14H7a2 2 0 01-2-2z"/>'
             '<path d="M5 18a2 2 0 012-2h11"/><path d="M9 8h5"/>',
    "utilisateurs": '<circle cx="9" cy="8" r="3.5"/>'
                    '<path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/>'
                    '<path d="M16 4.6a3.5 3.5 0 010 6.8"/><path d="M18 14.8c1.8.7 3 2.5 3.5 5.2"/>',
    "utilisateur": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
    "dossier": '<path d="M3 6.5A1.5 1.5 0 014.5 5H9l2 2.5h8.5A1.5 1.5 0 0121 9v9.5'
               'a1.5 1.5 0 01-1.5 1.5h-15A1.5 1.5 0 013 18.5z"/>',
    "archive": '<rect x="3" y="4" width="18" height="4" rx="1"/>'
               '<path d="M5 8v11a1 1 0 001 1h12a1 1 0 001-1V8"/><path d="M10 12h4"/>',
    "recu": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    "banque": '<path d="M3 9l9-5 9 5"/><path d="M4 9h16M5 9v9M9.5 9v9M14.5 9v9M19 9v9M3 20h18"/>',
    "batiment": '<rect x="5" y="3" width="14" height="18" rx="1"/>'
                '<path d="M9 7h2M13 7h2M9 11h2M13 11h2M9 15h2M13 15h2"/>',
    "graphique": '<path d="M4 4v16h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>',
    "voiture": '<path d="M4 15l1.5-5a2 2 0 011.9-1.5h9.2a2 2 0 011.9 1.5L20 15v3H4z"/>'
               '<path d="M4 15h16M7 18v2M17 18v2"/>',
    "globe": '<circle cx="12" cy="12" r="9"/>'
             '<path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9'
             'c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/>',
    "pieces": '<ellipse cx="9" cy="7" rx="6" ry="3"/><path d="M3 7v5c0 1.7 2.7 3 6 3s6-1.3 6-3V7"/>'
              '<path d="M15 11c3.3 0 6 1.3 6 3v4c0 1.7-2.7 3-6 3-2.2 0-4.1-.6-5.2-1.5"/>',
    "bouclier": '<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
    "liste": '<path d="M9 6h11M9 12h11M9 18h11"/>'
             '<circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    "euro": '<path d="M18 6.5a7 7 0 100 11"/><path d="M4 10.5h10M4 13.5h10"/>',
    "plus": '<rect x="3.5" y="3.5" width="17" height="17" rx="2.5"/><path d="M12 8v8M8 12h8"/>',
    "reglages": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/>'
                '<circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "grille": '<rect x="3.5" y="4" width="17" height="16" rx="2"/>'
              '<path d="M3.5 9.5h17M3.5 15h17M9 4v16M15 4v16"/>',
    "balance": '<path d="M12 4v16M7 20h10M5 7h14"/>'
               '<path d="M5 7l-3 6a3 3 0 006 0zM19 7l-3 6a3 3 0 006 0z"/>',
    "calques": '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
    "coches": '<path d="M4 6l1.5 1.5L8 5M4 12l1.5 1.5L8 11M4 18l1.5 1.5L8 17"/>'
              '<path d="M11 6h9M11 12h9M11 18h9"/>',
    "engrenage": '<circle cx="12" cy="12" r="3"/>'
                 '<path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8'
                 'M16.6 16.6l1.8 1.8M5.6 18.4l1.8-1.8M16.6 7.4l1.8-1.8"/>',
    "calendrier": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "recherche": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.4-4.4"/>',
    "note": '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h6M9 16h6"/>',
    "taches": '<rect x="3.5" y="3.5" width="17" height="17" rx="3"/><path d="M8 12l3 3 5-6"/>',
    "deconnexion": '<path d="M14 4H6a1 1 0 00-1 1v14a1 1 0 001 1h8"/><path d="M10 12h10M17 8l4 4-4 4"/>',
    "retour": '<path d="M15 5l-7 7 7 7"/>',
    "chevron": '<path d="M9 5l7 7-7 7"/>',
    "replier": '<path d="M11 6l-6 6 6 6M19 6l-6 6 6 6"/>',
    "palette": '<path d="M12 3a9 9 0 000 18c1.4 0 2-1 2-2s-1-1.5-1-2.5 1-1.5 2-1.5h2a4 4 0 004-4'
               'c0-4.4-4-8-9-8z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/>'
               '<circle cx="15" cy="7.5" r="1"/>',
    "telecharger": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "croix": '<path d="M6 6l12 12M18 6L6 18"/>',
    # Triangle d'alerte : avec la classe "icon-seuil", triangle plein et
    # point d'exclamation blanc (theme.css, marque de seuil).
    "alerte": '<path class="icon-fond" d="M12 3.5L21.5 20h-19z"/>'
              '<path class="icon-trait" d="M12 10v4.5M12 17.4v.1"/>',
}


@register.simple_tag
def icone(nom, classe=""):
    if nom not in ICONES:
        raise template.TemplateSyntaxError(f"Icône inconnue : {nom!r}")
    return format_html(
        '<svg class="icon{}" viewBox="0 0 24 24" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
        'focusable="false">{}</svg>',
        f" {classe}" if classe else "",
        mark_safe(ICONES[nom]),
    )


# Icône du statut du SUIVI COMPTABLE (4.5c) : document au coin plié, 3 lignes
# de texte, sans coche. Seule définition du dessin : les couleurs viennent de
# la classe du parent (.suivi-doc + is-todo / is-doing / is-done, theme.css § 8),
# le nom accessible (aria-label, title) aussi. Le statut de la clôture garde
# son rond .status.
DOCUMENT_SUIVI = (
    '<svg viewBox="0 0 16 16" stroke-width="1" stroke-linejoin="round" '
    'aria-hidden="true" focusable="false">'
    '<path class="doc-feuille" d="M2.5 1.5h7.5l3.5 3.5v9.5h-11z"/>'
    '<path class="doc-pli" d="M10 1.5V5h3.5z"/>'
    '<path class="doc-lignes" stroke-width="1.2" stroke-linecap="round" '
    'd="M5 7.5h6M5 10h6M5 12.5h3.5"/>'
    '</svg>'
)


@register.simple_tag
def icone_suivi():
    """{% icone_suivi %} : dessin du statut du suivi comptable, à placer dans
    un élément .suivi-doc qui porte l'état et le nom accessible."""
    return mark_safe(DOCUMENT_SUIVI)


@register.inclusion_tag("layout/menu_lateral.html", takes_context=True)
def menu_lateral(context):
    return {"menu": construire_menu(context["request"])}


def initiales(user):
    lettres = (user.first_name[:1] + user.last_name[:1]).strip()
    return (lettres or user.get_username()[:2]).upper()


@register.inclusion_tag("layout/barre_du_haut.html", takes_context=True)
def barre_du_haut(context):
    request = context["request"]
    user = request.user

    def lien(nom):
        return reverse(nom) if acces.peut_ouvrir(user, nom) else None

    barre = {
        "recherche": lien("client_search"),
        "notes": lien("user_notes"),
        "taches": lien("todo_list"),
        "nb_taches": 0,
        "profil": reverse("mon_profil"),
        "deconnexion": reverse("logout"),
        "nom": user.get_full_name() or user.get_username(),
        "role": libelle_role(user),
        "initiales": initiales(user),
    }
    if barre["taches"]:
        from dossiers.models import Todo
        barre["nb_taches"] = Todo.objects.filter(user=user, done=False).count()
    return {"barre": barre, "csrf_token": context.get("csrf_token")}
