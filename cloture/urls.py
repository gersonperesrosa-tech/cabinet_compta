from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    # Gestion des années de clôture
    path("", views.cloture_home, name="cloture_home"),
    path("create/", views.cloture_create, name="cloture_create"),
    path("<int:cloture_id>/", views.cloture_detail, name="cloture_detail"),
    path("<int:cloture_id>/clients/", views.cloture_add_clients, name="cloture_add_clients"),
    path("<int:cloture_id>/remove-client/<int:client_id>/", views.cloture_remove_client, name="cloture_remove_client"),
    path("<int:cloture_id>/add-juridique/<int:client_id>/", views.cloture_add_juridique, name="cloture_add_juridique"),
    path("<int:cloture_id>/remove-juridique/<int:client_id>/", views.cloture_remove_juridique, name="cloture_remove_juridique"),

    # Suivi Clôture (ancien « tableau expérimental » : chemins gardés pour les favoris)
    path("tableau-experimental/", views.tableau_experimental_cloture, name="tableau_experimental_cloture"),
    path("tableau-experimental/sauvegarder-cellule/", views.sauvegarder_cellule_experimentale, name="sauvegarder_cellule_experimentale"),

    # Juridique : même moteur que le Suivi Clôture
    path("suivi-juridique/", views.suivi_juridique, name="suivi_juridique"),
    # Ancienne adresse du Juridique (favoris), l'année est conservée
    path("juridique/", RedirectView.as_view(pattern_name="suivi_juridique", query_string=True),
         name="ancien_juridique"),
]
