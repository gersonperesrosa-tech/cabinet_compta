from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from cabinet_compta.suppression_utilisateur import motif_refus


admin.site.unregister(User)


@admin.register(User)
class UtilisateurAdmin(UserAdmin):
    """/admin/ : un utilisateur lié à des données ne peut pas être supprimé."""

    def get_deleted_objects(self, objs, request):
        # Appelée par la fiche utilisateur ET par l'action « Supprimer les
        # utilisateurs sélectionnés ». Si `protected` n'est pas vide, Django
        # refuse la suppression, pour toute la sélection.
        a_supprimer, nombres, permissions, protected = super().get_deleted_objects(objs, request)
        motifs = [motif for motif in map(motif_refus, objs) if motif]
        for motif in motifs:
            self.message_user(request, motif, messages.ERROR)
        return a_supprimer, nombres, permissions, motifs + list(protected)
