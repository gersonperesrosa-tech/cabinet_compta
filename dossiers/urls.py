from django.contrib.auth import views as auth_views
from django.urls import path
from django.views.generic import RedirectView

from . import views

# Sans namespace. L'ordre des routes compte : la première qui correspond gagne.
REDIRECTION_FR_EXO = RedirectView.as_view(
    pattern_name="tva_gestion_fr_exo", permanent=True, query_string=True)

urlpatterns = [
    # ---- Comptes : connexion et profil ----
    path("login/", views.CustomLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("mon-profil/", views.mon_profil, name="mon_profil"),

    # ---- Comptes : mot de passe oublié ----
    path("reset-password/", auth_views.PasswordResetView.as_view(
        template_name="registration/password_reset_form.html",
        email_template_name="registration/password_reset_email.html",
        subject_template_name="registration/password_reset_subject.txt",
        success_url="/dossiers/reset-password/done/",
    ), name="password_reset"),
    path("reset-password/done/", auth_views.PasswordResetDoneView.as_view(
        template_name="registration/password_reset_done.html"
    ), name="password_reset_done"),
    path("reset-password/confirm/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/password_reset_confirm.html",
        success_url="/dossiers/reset-password/complete/",
    ), name="password_reset_confirm"),
    path("reset-password/complete/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/password_reset_complete.html"
    ), name="password_reset_complete"),

    # ---- Comptes : changement de mot de passe (3 bases) ----
    path(
        "changer-mot-de-passe/",
        views.CustomPasswordChangeView.as_view(),
        name="change_password"
    ),
    path(
        "changer-mot-de-passe/succes/",
        views.CustomPasswordChangeDoneView.as_view(),
        name="password_change_done"
    ),

    # ---- Tableau de bord et espace utilisateur ----
    path("mon-espace/", views.user_space, name="user_space"),
    path("dashboard/", views.dashboard, name="dashboard"),

    # ---- Clients : ajout (même chemin répété plus bas) ----
    path("clients/ajouter/", views.ajouter_client, name="ajouter_client"),

    # ---- Notes personnelles ----
    path("mes-notes/", views.user_notes, name="user_notes"),
    path("mes-notes/ajouter/", views.add_user_note, name="add_user_note"),
    path("mes-notes/<int:note_id>/modifier/", views.edit_user_note, name="edit_user_note"),
    path("mes-notes/<int:note_id>/supprimer/", views.delete_user_note, name="delete_user_note"),
    path("mes-notes/categories/ajouter/", views.add_user_note_categorie, name="add_user_note_categorie"),
    path("note/<int:note_id>/", views.view_user_note, name="view_user_note"),

    # ---- Liste de tâches ----
    path('todo/', views.todo_list, name='todo_list'),
    path('todo/add/', views.todo_add, name='todo_add'),
    path('todo/edit/<int:todo_id>/', views.todo_edit, name='todo_edit'),
    path('todo/toggle/<int:todo_id>/', views.todo_toggle, name='todo_toggle'),
    path('todo/delete/<int:todo_id>/', views.todo_delete, name='todo_delete'),
    path("todo/completed/", views.todo_completed, name="todo_completed"),
    path("todo/completed/delete-multiple/", views.todo_delete_multiple, name="todo_delete_multiple"),
    path('todo/subtask/add/<int:todo_id>/', views.subtask_add, name='subtask_add'),
    path('todo/subtask/toggle/<int:subtask_id>/', views.subtask_toggle, name='subtask_toggle'),

    # ---- Notes clients ----
    path("client/<int:client_id>/notes/", views.client_notes, name="client_notes"),
    path("notes/<int:note_id>/edit/", views.edit_note, name="edit_note"),
    path("notes/<int:note_id>/delete/", views.delete_note, name="delete_note"),
    path("note-client/<int:note_id>/", views.view_note, name="view_note"),
    path("client/<int:client_id>/notes/add_tag/", views.add_tag, name="add_tag"),
    path("client/<int:client_id>/notes/add_categorie/", views.add_categorie, name="add_categorie"),
    path("categories/<int:cat_id>/delete/", views.delete_categorie, name="delete_categorie"),

    # ---- Clients ----
    path("clients/", views.liste_clients, name="liste_clients"),
    path("clients/ajouter/", views.ajouter_client, name="ajouter_client"),
    path("clients/archives/", views.archives_clients, name="archives_clients"),
    path("clients/<int:client_id>/restaurer/", views.restaurer_client, name="restaurer_client"),
    path("client/<int:client_id>/", views.fiche_client, name="fiche_client"),

    # ---- Suivi comptable : une seule page (4.4) ----
    path('suivi-comptable/', views.liste_suivi_comptable, name='liste_suivi_comptable'),
    path('suivi-comptable/cellule/', views.suivi_cellule, name='suivi_cellule'),
    # Anciennes adresses de la fiche (supprimée en 4.4) : 301 vers la page.
    path("suivi-comptable/<int:client_id>/<int:annee>/", views.suivi_comptable_ancienne_adresse,
         name="suivi_comptable"),
    path('client/<int:client_id>/suivi-comptable/<int:annee>/',
         views.suivi_comptable_ancienne_adresse,
         name='suivi_comptable'),

    # ---- Seuils fiscaux ----
    path("seuils/", views.seuils_list, name="seuils_list"),
    path("seuils/add/", views.seuils_add, name="seuils_add"),
    path("seuils/<int:pk>/edit/", views.seuils_edit, name="seuils_edit"),
    path("seuils/<int:pk>/delete/", views.seuils_delete, name="seuils_delete"),

    # ---- TVA : années, modules, saisie et historique ----
    path("tva/annees/", views.tva_annees, name="tva_annees"),
    path("tva/annees/creer/", views.tva_creer_annee, name="tva_creer_annee"),
    path("tva/annees/<int:annee_id>/modules/", views.tva_modules_annee, name="tva_modules_annee"),
    path("tva/module/<int:module_id>/clients/", views.tva_clients_module, name="tva_clients_module"),
    path("tva/module/<int:module_id>/clients/ajouter/", views.tva_clients_module_ajouter, name="tva_clients_module_ajouter"),
    path("tva/module/client/<int:client_annee_id>/supprimer/", views.tva_clients_module_supprimer, name="tva_clients_module_supprimer"),
    path("tva/client/<int:client_id>/annee/<int:annee_id>/historique/", views.tva_historique_client, name="tva_historique_client"),

    # ---- TVA : gestion par régime ----
    path("tva/gestion/ca3m/", views.tva_gestion_ca3m, name="tva_gestion_ca3m"),
    path("tva/gestion/cellule/", views.tva_cellule, name="tva_cellule"),
    path("tva/gestion/ca3t/", views.tva_gestion_ca3t, name="tva_gestion_ca3t"),
    path("tva/gestion/ca12/", views.tva_gestion_ca12, name="tva_gestion_ca12"),
    path("tva/gestion/franchise-exoneres/", views.tva_gestion_fr_exo, name="tva_gestion_fr_exo"),
    # Anciennes pages séparées : redirigées vers la page commune (?annee= gardé).
    path("tva/gestion/fr/", REDIRECTION_FR_EXO, name="tva_gestion_fr"),
    path("tva/gestion/exo/", REDIRECTION_FR_EXO, name="tva_gestion_exo"),

    # ---- TVA : validations ----
    path("tva/ca3m/valider/<int:annee_id>/", views.tva_valider_ca3m, name="tva_valider_ca3m"),
    path("tva/ca3t/valider/<int:annee_id>/", views.tva_valider_ca3t, name="tva_valider_ca3t"),
    path("tva/ca12/valider/<int:annee_id>/", views.tva_valider_ca12, name="tva_valider_ca12"),

    # ---- Fiscal : années, modules et clients inscrits ----
    path("fiscal/annees/", views.fiscal_annees, name="fiscal_annees"),
    path("fiscal/<int:annee_id>/modules/", views.fiscal_modules, name="fiscal_modules"),
    path("fiscal/<int:annee_id>/module/<int:module_id>/clients/", views.fiscal_clients_module, name="fiscal_clients_module"),
    path("fiscal/module/client/<int:cm_id>/supprimer/", views.fiscal_supprimer_client_module, name="fiscal_supprimer_client_module"),
    path("fiscal/gestion/cellule/", views.fiscal_cellule, name="fiscal_cellule"),

    # ---- Fiscal : IS, CFE, CVAE ----
    # IS, CFE, CVAE (4.3b) : année en ?annee=<id AnneeFiscale>, saisie dans le tableau (fiscal_cellule)
    path("fiscal/is/gestion/", views.is_gestion, name="is_gestion"),
    path("cfe/gestion/", views.cfe_gestion, name="cfe_gestion"),
    path("cvae/gestion/", views.cvae_gestion, name="cvae_gestion"),
    # Anciennes adresses → 301 vers la page de gestion de l'année
    path("fiscal/is/gestion/<int:annee_id>/", views.is_ancienne_adresse, name="is_ancienne_adresse"),
    path("fiscal/is/saisie/<int:cm_id>/", views.is_saisie, name="is_saisie"),
    path("cfe/gestion/<int:annee_id>/", views.cfe_ancienne_adresse, name="cfe_ancienne_adresse"),
    path("cfe/saisie/<int:cm_id>/", views.cfe_saisie, name="cfe_saisie"),
    path("cvae/gestion/<int:annee_id>/", views.cvae_ancienne_adresse, name="cvae_ancienne_adresse"),
    path("cvae/saisie/<int:cm_id>/", views.cvae_saisie, name="cvae_saisie"),

    # ---- Fiscal : TVS, DES/DEB, dividendes ----
    # TVS, DES/DEB, Dividendes (4.3c) : année en ?annee=<id AnneeFiscale>, saisie dans le tableau (fiscal_cellule)
    path("tvs/gestion/", views.tvs_gestion, name="tvs_gestion"),
    path("desdeb/gestion/", views.desdeb_gestion, name="desdeb_gestion"),
    path("dividendes/gestion/", views.dividendes_gestion, name="dividendes_gestion"),
    path("tvs/vehicule/ajouter/<int:cm_id>/", views.tvs_vehicule_ajouter, name="tvs_vehicule_ajouter"),
    path("tvs/vehicule/<int:vehicule_id>/supprimer/", views.tvs_vehicule_supprimer, name="tvs_vehicule_supprimer"),
    # Anciennes adresses → 301 vers la page de gestion de l'année
    path("tvs/gestion/<int:annee_id>/", views.tvs_ancienne_adresse, name="tvs_ancienne_adresse"),
    path("tvs/saisie/<int:cm_id>/", views.tvs_saisie, name="tvs_saisie"),
    path("desdebs/gestion/<int:annee_id>/", views.desdeb_ancienne_adresse, name="desdeb_ancienne_adresse"),
    path("desdebs/saisie/<int:cm_id>/", views.desdeb_saisie, name="desdeb_saisie"),
    path("dividendes/gestion/<int:annee_id>/", views.dividendes_ancienne_adresse, name="dividendes_ancienne_adresse"),
    path("dividendes/saisie/<int:cm_id>/", views.dividendes_saisie, name="dividendes_saisie"),

    # ---- URSSAF ----
    # Année : ?annee=<id AnneeFiscale>. Saisie dans le tableau (fiscal_cellule).
    path("urssaf/mensuel/", views.urssaf_mensuel_gestion, name="urssaf_mensuel_gestion"),
    path("urssaf/trimestriel/", views.urssaf_trimestriel_gestion, name="urssaf_trimestriel_gestion"),
    # Anciennes adresses (301) : gestion par id d'année, pages de saisie supprimées
    path("urssaf/mensuel/<int:annee_id>/", views.urssaf_mensuel_ancienne_adresse, name="urssaf_mensuel_ancienne_adresse"),
    path("urssaf/mensuel/saisie/<int:cm_id>/", views.urssaf_mensuel_saisie, name="urssaf_mensuel_saisie"),
    path("urssaf/trimestriel/<int:annee_id>/", views.urssaf_trimestriel_ancienne_adresse, name="urssaf_trimestriel_ancienne_adresse"),
    path("urssaf/trimestriel/saisie/<int:cm_id>/", views.urssaf_trimestriel_saisie, name="urssaf_trimestriel_saisie"),

    # ---- DP ----
    path("dp/saisie/<int:client_id>/", views.dp_saisie, name="dp_saisie"),
    path("dp/gestion/", views.dp_gestion, name="dp_gestion"),

    # ---- Notifications ----
    path("notifications/paie/<int:notif_id>/lu/", views.notification_paie_lu, name="notification_paie_lu"),
    path("notifications/emails/", views.notification_email_settings, name="notification_email_settings"),
    path("notifications/emails/delete/<int:email_id>/", views.notification_email_delete, name="notification_email_delete"),

    # ---- Clients : recherche, hub et archivage ----
    path("client/search/", views.client_search, name="client_search"),
    path("client/hub/<int:client_id>/", views.client_hub, name="client_hub"),
    path("client/archive/interdit/", views.client_archive_interdit, name="client_archive_interdit"),
]
