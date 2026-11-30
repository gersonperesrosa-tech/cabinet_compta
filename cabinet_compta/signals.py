from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.db.models.signals import post_migrate, pre_delete
from django.dispatch import receiver
import os

@receiver(post_migrate)
def create_superuser(sender, **kwargs):
    if os.environ.get("CREATE_SUPERUSER") == "True":
        User = get_user_model()
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

        if username and password and not User.objects.filter(username=username).exists():
            User.objects.create_superuser(username=username, email=email, password=password)
            print("Superuser created automatically.")


@receiver(pre_delete, sender="auth.User")
def refuser_suppression_utilisateur_avec_donnees(sender, instance, **kwargs):
    """Filet de sécurité : vaut aussi pour le shell, une commande ou une future page."""
    from cabinet_compta.suppression_utilisateur import motif_refus

    motif = motif_refus(instance)
    if motif:
        # Django annule toute la suppression (transaction).
        raise ProtectedError(motif, {instance})
