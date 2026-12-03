from django.shortcuts import redirect
from django.urls import resolve

from dossiers.models import Client, TVAClientAnnee, ClientModuleFiscal


# Seuls paramètres d'adresse dont on déduit le client : chacun désigne
# toujours le même modèle, dans toutes les routes (liste figée par
# cabinet_compta/test_middleware_archive.py). Un « module_id » ne désigne
# jamais un client : c'est un module TVA ou fiscal. Le lire comme une
# ancienne fiche de clôture visait un client au hasard (bug TVS, 03/12/2026).
CLIENT_PAR_PARAMETRE = {
    "client_id": Client,
    "tva_client_annee_id": TVAClientAnnee,
    "client_module_id": ClientModuleFiscal,
}


def client_de_l_adresse(url_kwargs):
    for parametre, modele in CLIENT_PAR_PARAMETRE.items():
        if parametre in url_kwargs:
            objet = modele.objects.filter(pk=url_kwargs[parametre]).first()
            if objet is None:
                return None
            return objet if modele is Client else objet.client
    return None


class ClientArchiveMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        resolver = resolve(request.path)
        client = client_de_l_adresse(resolver.kwargs)

        # Si aucun client détecté → laisser passer
        if not client:
            return self.get_response(request)

        # Si client non archivé → laisser passer
        if not client.archive:
            return self.get_response(request)

        # 🔥 Désactiver automatiquement la paie
        if client.module_paie:
            client.module_paie = False
            client.save(update_fields=["module_paie"])

        # 🔥 Bloquer toute modification (POST), sauf la restauration du client
        if request.method == "POST" and resolver.view_name != "restaurer_client":
            return redirect("client_archive_interdit")

        return self.get_response(request)


from django.utils.deprecation import MiddlewareMixin
from dossiers.audit_masquage import masquer_champs
from dossiers.models import AuditLog

def donnees_pour_audit(post):
    """Les données du formulaire, mots de passe et jeton CSRF masqués."""
    return masquer_champs(dict(post.lists()))


class AuditMiddleware(MiddlewareMixin):

    def process_view(self, request, view_func, view_args, view_kwargs):
        # On ignore les assets, admin, etc.
        if request.path.startswith("/static/") or request.path.startswith("/admin/"):
            return None

        # On ignore les GET sans importance
        if request.method == "GET":
            return None

        # Trouver la vue appelée
        view_name = resolve(request.path).url_name or "unknown_view"

        # Trouver l'app
        app_name = resolve(request.path).app_name or "unknown_app"

        # Trouver le client si présent dans les kwargs
        client_id = view_kwargs.get("client_id", None)

        # Enregistrer
        AuditLog.objects.create(
            client_id=client_id,
            user=request.user if request.user.is_authenticated else None,
            app=app_name,
            action=f"{request.method} sur {view_name}",
            metadata={
                "path": request.path,
                "method": request.method,
                "POST": donnees_pour_audit(request.POST),
            }
        )

        return None
