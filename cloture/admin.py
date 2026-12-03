from django.contrib import admin
from .models import (
    ClotureAnnee,
    ClotureExperimentaleLigne,
    ClotureExperimentaleCellule,
)

@admin.register(ClotureAnnee)
class ClotureAnneeAdmin(admin.ModelAdmin):
    list_display = ("annee", "date_creation")
    search_fields = ("annee",)
    filter_horizontal = ("clients",)


class ClotureExperimentaleCelluleInline(admin.TabularInline):
    model = ClotureExperimentaleCellule
    extra = 0
    readonly_fields = ("updated_at",)


# Lignes du Suivi Clôture et du Juridique
@admin.register(ClotureExperimentaleLigne)
class ClotureExperimentaleLigneAdmin(admin.ModelAdmin):
    list_display = ("client", "cloture", "tableau", "statut_general", "version", "updated_at")
    list_filter = ("tableau", "statut_general", "cloture")
    search_fields = ("client__nom", "client__numero")
    inlines = (ClotureExperimentaleCelluleInline,)
