from functools import wraps

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from paie.models import PaieMois, Salarie, VariablePaie
from dossiers.models import NotificationPaie
from dossiers.notifications import envoyer_notifications_paie
from dossiers.audit import audit
from dossiers.brouillon import ligne_ou_brouillon
from cabinet_compta.acces import est_cabinet, message_acces


# ----------------------------------------------------
#   CLOISONNEMENT : un client ne voit que ses données
# ----------------------------------------------------

def _sans_fiche_client(request):
    """Réponse pour un compte qui n'est lié à aucune fiche client."""
    if est_cabinet(request.user):
        message_acces(request, "Cette page est propre à chaque client : votre compte n'est lié à aucun client.")
        return redirect("paie:cabinet_clients_paie")
    message_acces(request, "Votre compte n'est lié à aucun client. Contactez le cabinet.")
    return redirect("mon_profil")


def fiche_client_requise(view):
    """La page a besoin de la fiche client de l'utilisateur, même pour le cabinet."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if getattr(request.user, "client", None) is None:
            return _sans_fiche_client(request)
        return view(request, *args, **kwargs)
    return wrapper


def fiche_client_requise_sauf_cabinet(view):
    """La page a besoin de la fiche client de l'utilisateur, sauf pour le cabinet."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not est_cabinet(request.user) and getattr(request.user, "client", None) is None:
            return _sans_fiche_client(request)
        return view(request, *args, **kwargs)
    return wrapper


def _filtre_client(request):
    """Le cabinet voit tous les clients, un client ne voit que les siens."""
    return {} if est_cabinet(request.user) else {"client": request.user.client}


@login_required
@fiche_client_requise
def paie_client_dashboard(request):
    client = request.user.client

    mois_en_cours = (
        PaieMois.objects
        .filter(client=client)
        .order_by("-annee", "-mois")
        .first()
    )

    derniers_mois = (
        PaieMois.objects
        .filter(client=client)
        .order_by("-annee", "-mois")[:3]
    )

    salaries = Salarie.objects.filter(client=client)
    nb_salaries = salaries.count()
    nb_actifs = salaries.filter(actif=True).count()
    nb_inactifs = nb_salaries - nb_actifs

    variables_remplies = 0
    total_variables = 0

    if mois_en_cours:
        total_variables = VariablePaie.objects.filter(paie_mois=mois_en_cours).count()
        variables_remplies = VariablePaie.objects.filter(
            paie_mois=mois_en_cours
        ).exclude(
            heures_sup_25="",
            heures_sup_50="",
            primes="",
            conges_debut="",
            conges_fin="",
            absences_maladie="",
            absences_autres="",
            acomptes="",
            autres_infos=""
        ).count()

    context = {
        "client": client,
        "mois_en_cours": mois_en_cours,
        "derniers_mois": derniers_mois,
        "nb_salaries": nb_salaries,
        "nb_actifs": nb_actifs,
        "nb_inactifs": nb_inactifs,
        "variables_remplies": variables_remplies,
        "total_variables": total_variables,
    }

    # ⭐ AUDIT : consultation du dashboard
    audit(
        client=client,
        user=request.user,
        action="Consultation du tableau de bord paie",
        metadata={}
    )

    return render(request, "paie/client/dashboard.html", context)


# ----------------------------------------------------
#   SALARIES
# ----------------------------------------------------


@login_required
@fiche_client_requise_sauf_cabinet
def liste_salaries(request):

    if est_cabinet(request.user):
        salaries = Salarie.objects.all().order_by("nom")

        # ⭐ AUDIT
        audit(
            client=None,
            user=request.user,
            action="Consultation de la liste des salariés (ADMIN)",
            metadata={}
        )

        return render(request, "paie/client/salaries.html", {"salaries": salaries})

    # CLIENT → accès limité
    client = request.user.client
    salaries = Salarie.objects.filter(client=client).order_by("nom")

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action="Consultation de la liste des salariés",
        metadata={}
    )

    return render(request, "paie/client/salaries.html", {"salaries": salaries})


@login_required
@fiche_client_requise_sauf_cabinet
def client_fiche_salarie(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id, **_filtre_client(request))

    # ⭐ AUDIT
    audit(
        client=salarie.client,
        user=request.user,
        action=f"Consultation de la fiche salarié {salarie.nom}",
        metadata={"salarie_id": salarie.id}
    )

    return render(request, "paie/client/salaries/fiche_salarie.html", {
        "salarie": salarie
    })


@login_required
@fiche_client_requise_sauf_cabinet
def client_salarie_remunerations(request, salarie_id):
    salarie = get_object_or_404(Salarie, id=salarie_id, **_filtre_client(request))

    variables = VariablePaie.objects.filter(
        salarie=salarie
    ).select_related("paie_mois").order_by("-paie_mois__annee", "-paie_mois__mois")

    # ⭐ AUDIT
    audit(
        client=salarie.client,
        user=request.user,
        action=f"Consultation des rémunérations du salarié {salarie.nom}",
        metadata={"salarie_id": salarie.id}
    )

    return render(request, "paie/client/salaries/remunerations.html", {
        "salarie": salarie,
        "variables": variables,
    })




# ----------------------------------------------------
#   VARIABLES
# ----------------------------------------------------

from datetime import date
from django.db import models


@login_required
@fiche_client_requise_sauf_cabinet
def variables_salarie(request, mois_id, salarie_id):

    # ADMIN → accès total
    if est_cabinet(request.user):
        mois = get_object_or_404(PaieMois, id=mois_id)
        salarie = get_object_or_404(Salarie, id=salarie_id)
    else:
        # CLIENT → accès limité
        client = request.user.client
        mois = get_object_or_404(PaieMois, id=mois_id, client=client)
        salarie = get_object_or_404(Salarie, id=salarie_id, client=client)

    # --- LOGIQUE D'AFFICHAGE DU SALARIÉ DANS CE MOIS -----------------------

    date_debut_mois = date(mois.annee, mois.mois, 1)

    if not (
        salarie.actif or
        salarie.date_sortie is None or
        salarie.date_sortie >= date_debut_mois
    ):
        return render(request, "paie/client/salaries/salarie_non_disponible.html", {
            "mois": mois,
            "salarie": salarie,
        })

    # Si le mois est validé → pas de modification
    if mois.client_valide:
        return render(request, "paie/client/mois_verrouille.html", {"mois": mois})

    # Les variables, créées en base seulement à l'enregistrement
    variables = ligne_ou_brouillon(
        request, VariablePaie, paie_mois=mois, salarie=salarie
    )

    # POST → mise à jour manuelle
    if request.method == "POST":
        variables.heures_sup_25 = request.POST.get("heures_sup_25", "")
        variables.conges_debut = request.POST.get("conges_debut", "")
        variables.absences_maladie = request.POST.get("absences_maladie", "")
        variables.absences_autres = request.POST.get("absences_autres", "")
        variables.primes = request.POST.get("primes", "")
        variables.acomptes = request.POST.get("acomptes", "")
        variables.autres_infos = request.POST.get("autres_infos", "")
        variables.save()

        # AUDIT : modification des variables
        audit(
            client=mois.client,
            user=request.user,
            action=f"Modification des variables du salarié {salarie.nom} pour {mois.mois}/{mois.annee}",
            metadata={"mois_id": mois.id, "salarie_id": salarie.id}
        )

        return redirect("paie:client_mois_detail", mois_id=mois.id)

    # AUDIT : consultation des variables
    audit(
        client=mois.client,
        user=request.user,
        action=f"Consultation des variables du salarié {salarie.nom} pour {mois.mois}/{mois.annee}",
        metadata={"mois_id": mois.id, "salarie_id": salarie.id}
    )

    # GET → on envoie les données au template
    return render(request, "paie/client/variables_salarie.html", {
        "mois": mois,
        "salarie": salarie,
        "variables": variables,
    })


# ----------------------------------------------------
#   MOIS
# ----------------------------------------------------


from django.utils import timezone


def _marquer_valide(mois):
    """Valide le mois. Faux s'il l'était déjà (double envoi) : il n'y a alors rien à faire."""
    mois.client_valide = True
    mois.date_validation_client = timezone.now()
    return PaieMois.objects.filter(pk=mois.pk, client_valide=False).update(
        client_valide=True, date_validation_client=mois.date_validation_client,
    ) == 1


@login_required
@fiche_client_requise_sauf_cabinet
@require_POST
def valider_mois(request, mois_id):

    # ADMIN → accès total
    if est_cabinet(request.user):
        mois = get_object_or_404(PaieMois, id=mois_id)
        if not _marquer_valide(mois):
            return redirect("paie:client_mois_detail", mois_id=mois.id)

        NotificationPaie.objects.create(
            client=mois.client,
            paie_mois=mois,
            lu_cabinet=False,
            lu_partenaire=False
        )

        # ⭐ AUDIT
        audit(
            client=mois.client,
            user=request.user,
            action=f"Validation du mois {mois.mois}/{mois.annee} (ADMIN)",
            metadata={"mois_id": mois.id}
        )

        return redirect("paie:client_mois_detail", mois_id=mois.id)

    # CLIENT → accès limité
    client = request.user.client
    mois = get_object_or_404(PaieMois, id=mois_id, client=client)

    if not _marquer_valide(mois):
        return redirect("paie:client_mois_detail", mois_id=mois.id)

    NotificationPaie.objects.create(
        client=mois.client,
        paie_mois=mois,
        lu_cabinet=False,
        lu_partenaire=False
    )

    envoyer_notifications_paie(mois)

    # ⭐ AUDIT
    audit(
        client=mois.client,
        user=request.user,
        action=f"Validation du mois {mois.mois}/{mois.annee} (CLIENT)",
        metadata={"mois_id": mois.id}
    )

    return redirect("paie:client_mois_detail", mois_id=mois.id)



@login_required
@fiche_client_requise
@require_POST
def creer_mois_suivant(request):
    client = request.user.client

    dernier = PaieMois.objects.filter(client=client).order_by("-annee", "-mois").first()

    if not dernier:
        nouveau_mois = 1
        nouvelle_annee = timezone.now().year
    else:
        if dernier.mois == 12:
            nouveau_mois = 1
            nouvelle_annee = dernier.annee + 1
        else:
            nouveau_mois = dernier.mois + 1
            nouvelle_annee = dernier.annee

    nouveau = PaieMois.objects.create(
        client=client,
        mois=nouveau_mois,
        annee=nouvelle_annee
    )

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action=f"Création du mois {nouveau.mois}/{nouveau.annee}",
        metadata={"mois_id": nouveau.id}
    )

    return redirect("paie:client_liste_mois")





@login_required
@fiche_client_requise_sauf_cabinet
def mois_detail(request, mois_id):

    if est_cabinet(request.user):
        mois = get_object_or_404(PaieMois, id=mois_id)
        client = mois.client
    else:
        client = request.user.client
        mois = get_object_or_404(PaieMois, id=mois_id, client=client)

    # ⭐ AUDIT : consultation du mois
    audit(
        client=client,
        user=request.user,
        action=f"Consultation du mois {mois.mois}/{mois.annee}",
        metadata={"mois_id": mois.id}
    )

    date_debut_mois = date(mois.annee, mois.mois, 1)

    salaries = Salarie.objects.filter(
        client=client
    ).filter(
        models.Q(actif=True) |
        models.Q(date_sortie__isnull=True) |
        models.Q(date_sortie__gte=date_debut_mois)
    ).order_by("nom")

    variables = VariablePaie.objects.filter(paie_mois=mois)
    variables_dict = {v.salarie_id: v for v in variables}

    return render(request, "paie/client/mois_detail.html", {
        "mois": mois,
        "salaries": salaries,
        "variables_dict": variables_dict,
    })





@login_required
@fiche_client_requise
def client_liste_mois(request):
    client = request.user.client
    mois_list = PaieMois.objects.filter(client=client).order_by('-annee', '-mois')

    # ⭐ AUDIT
    audit(
        client=client,
        user=request.user,
        action="Consultation de la liste des mois",
        metadata={}
    )

    return render(request, "paie/client/liste_mois_client.html", {
        "mois_list": mois_list,
        "client": client,
    })
