from django.urls import path
from django.views.generic import RedirectView

from . import views
from .models import ClotureExperimentaleLigne as Ligne

JURIDIQUE = {"tableau": Ligne.TABLEAU_JURIDIQUE}
ECF = {"tableau": Ligne.TABLEAU_ECF}

urlpatterns = [
    # Années de clôture : une seule page (liste + création)
    path("", views.cloture_home, name="cloture_home"),
    path("create/", views.cloture_create, name="cloture_create"),
    path("<int:cloture_id>/", views.cloture_detail, name="cloture_detail"),
    path("<int:cloture_id>/clients/", views.cloture_add_clients, name="cloture_add_clients"),
    path("<int:cloture_id>/remove-client/<int:client_id>/", views.cloture_remove_client, name="cloture_remove_client"),
    # Inscription au Juridique et à l'ECF : mêmes vues, le tableau en paramètre
    path("<int:cloture_id>/add-juridique/<int:client_id>/", views.cloture_ajouter_inscription, JURIDIQUE,
         name="cloture_add_juridique"),
    path("<int:cloture_id>/remove-juridique/<int:client_id>/", views.cloture_retirer_inscription, JURIDIQUE,
         name="cloture_remove_juridique"),
    path("<int:cloture_id>/add-ecf/<int:client_id>/", views.cloture_ajouter_inscription, ECF,
         name="cloture_add_ecf"),
    path("<int:cloture_id>/remove-ecf/<int:client_id>/", views.cloture_retirer_inscription, ECF,
         name="cloture_remove_ecf"),

    # Les trois tableaux, même moteur et même page
    path("suivi/", views.tableau_experimental_cloture, name="tableau_experimental_cloture"),
    path("suivi-juridique/", views.suivi_juridique, name="suivi_juridique"),
    path("suivi-ecf/", views.suivi_ecf, name="suivi_ecf"),
    # Sauvegarde des cellules : adresse inchangée (un onglet ouvert continue)
    path("tableau-experimental/sauvegarder-cellule/", views.sauvegarder_cellule_experimentale,
         name="sauvegarder_cellule_experimentale"),

    # Anciennes adresses (favoris), l'année est conservée
    path("tableau-experimental/", RedirectView.as_view(
        pattern_name="tableau_experimental_cloture", permanent=True, query_string=True),
        name="ancien_suivi_cloture"),
    path("juridique/", RedirectView.as_view(pattern_name="suivi_juridique", query_string=True),
         name="ancien_juridique"),
]
