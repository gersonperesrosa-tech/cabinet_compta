"""Tableau de bord et espace utilisateur."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from dossiers.statut_suivi import EN_COURS, TERMINE, compter_statuts, derniers_suivis

from ..models import (
    Client,
    NotificationPaie,
    TVAAnnee,
    TVAClientAnnee,
    TVADeclaration,
    TVAModule,
    Todo,
    UserNote,
)


# ----------------------------------------------------
#   DASHBOARD
# ----------------------------------------------------

@login_required
def dashboard(request):
    clients = Client.objects.filter(archive=False).order_by('nom')

    return render(request, 'dashboard/dashboard.html', {
        'clients': clients,
    })


@login_required
def user_space(request):
    user = request.user
    today = date.today()
    current_year = today.year

    # ----------------------------------------------------
    # 1) NOTES & TÂCHES
    # ----------------------------------------------------
    last_notes = UserNote.objects.filter(user=user).order_by('-created_at')[:3]
    last_todos = Todo.objects.filter(
        user=user,
        done=False
    ).order_by('-created_at')[:3]
    reminders_today = Todo.objects.filter(
        user=user,
        reminder_date__date=today,
        done=False
    ).order_by("reminder_date")

    # ----------------------------------------------------
    # 2) KPIs COMPTABILITÉ (ANNÉE EN COURS)
    # ----------------------------------------------------

    # Clients concernés : uniquement périodicité mensuelle
    clients_concernes_qs = Client.objects.filter(
        periodicite="MENSUEL"
    )
    kpi_total_clients = clients_concernes_qs.count()
    
    # Statut lu sur le dernier suivi de chaque client (dossiers/statut_suivi.py)
    suivis_qs = derniers_suivis(clients_concernes_qs.values_list("pk", flat=True),
                                champs=("statut", "statut_mois")).values()

    compte = compter_statuts(suivis_qs)
    kpi_terminees = compte[TERMINE]
    kpi_en_cours = compte[EN_COURS]
    
    # Non commencée
    kpi_non_commencees = kpi_total_clients - kpi_terminees - kpi_en_cours
    if kpi_non_commencees < 0:
        kpi_non_commencees = 0
    
    # Pourcentage
    kpi_pourcentage_terminees = (
        round((kpi_terminees / kpi_total_clients) * 100, 1)
        if kpi_total_clients > 0 else 0
    )

    # ----------------------------------------------------
    # 3) KPIs CA3M (SUIVI COMPTABLE)
    # ----------------------------------------------------
    total_ca3m = 0
    ca3m_terminees = 0
    ca3m_en_cours = 0
    ca3m_non_commencees = 0
    ca3m_pourcentage_terminees = 0

    try:
        tva_annee = TVAAnnee.objects.get(annee=current_year)
        module_ca3m = TVAModule.objects.get(annee=tva_annee, type="CA3M")

        clients_ca3m_qs = TVAClientAnnee.objects.filter(
            annee=tva_annee,
            module=module_ca3m
        )

        total_ca3m = clients_ca3m_qs.count()

        suivis_ca3m = derniers_suivis(clients_ca3m_qs.values_list("client_id", flat=True),
                                      champs=("statut", "statut_mois")).values()

        compte_ca3m = compter_statuts(suivis_ca3m)
        ca3m_terminees = compte_ca3m[TERMINE]
        ca3m_en_cours = compte_ca3m[EN_COURS]

        ca3m_non_commencees = total_ca3m - ca3m_terminees - ca3m_en_cours
        if ca3m_non_commencees < 0:
            ca3m_non_commencees = 0

        ca3m_pourcentage_terminees = (
            round((ca3m_terminees / total_ca3m) * 100, 1)
            if total_ca3m > 0 else 0
        )

    except (TVAAnnee.DoesNotExist, TVAModule.DoesNotExist):
        pass

# ----------------------------------------------------
# 4) KPIs TVA (STATUT DU MOIS PRÉCÉDENT STRICT)
# ----------------------------------------------------

    # Déterminer le mois TVA à analyser
    if today.month == 1:
        tva_year = current_year - 1
        tva_month = 12
    else:
        tva_year = current_year
        tva_month = today.month - 1

    mois_map = {
        1: "janvier",
        2: "fevrier",
        3: "mars",
        4: "avril",
        5: "mai",
        6: "juin",
        7: "juillet",
        8: "aout",
        9: "septembre",
        10: "octobre",
        11: "novembre",
        12: "decembre",
    }

    mois_label = mois_map[tva_month]
    champ_statut = f"statut_{mois_label}"

    # Initialisation KPI
    tva_blanc = 0
    tva_orange = 0
    tva_jaune = 0
    tva_teletransmis = 0
    tva_acceptes = 0   # VERT_FONCE

    try:
        tva_annee = TVAAnnee.objects.get(annee=tva_year)
        module_ca3m = TVAModule.objects.get(annee=tva_annee, type="CA3M")

        clients_ca3m_qs = TVAClientAnnee.objects.filter(
            annee=tva_annee,
            module=module_ca3m
        )
    
        declarations = TVADeclaration.objects.filter(
            tva_client_annee__in=clients_ca3m_qs
        )

        # --- Comptage des statuts ---
        for decl in declarations:
            statut = getattr(decl, champ_statut, "BLANC") or "BLANC"

            if statut == "BLANC":
                tva_blanc += 1

            elif statut == "ORANGE":
                tva_orange += 1

            elif statut == "JAUNE":
                tva_jaune += 1

            elif statut == "VERT_CLAIR":
                tva_teletransmis += 1

            elif statut == "VERT_FONCE":
                tva_acceptes += 1

            elif statut == "NA":
                # NA ignoré volontairement
                pass

            else:
                # fallback sécurité
                tva_blanc += 1

        # --- Pourcentages ---
        def pct(val):
            return round((val / total_ca3m) * 100, 1) if total_ca3m > 0 else 0

        pct_blanc = pct(tva_blanc)
        pct_orange = pct(tva_orange)
        pct_jaune = pct(tva_jaune)
        pct_teletransmis = pct(tva_teletransmis)
        pct_acceptes = pct(tva_acceptes)

    except (TVAAnnee.DoesNotExist, TVAModule.DoesNotExist):
        tva_blanc = tva_orange = tva_jaune = tva_teletransmis = tva_acceptes = 0
        pct_blanc = pct_orange = pct_jaune = pct_teletransmis = pct_acceptes = 0

    # ----------------------------------------------------
    # 5) NOTIFICATIONS PAIE
    # ----------------------------------------------------
    notifications_paie = NotificationPaie.objects.exclude(
        notificationpaielu__user=request.user
    ).order_by("-date")


    # ----------------------------------------------------
    # 6) RENDER
    # ----------------------------------------------------
    return render(request, "user_space/dashboard.html", {
        "user": user,

        # Notes & tâches
        "last_notes": last_notes,
        "last_todos": last_todos,
        "reminders_today": reminders_today,

        # Comptabilité
        "kpi_total_clients": kpi_total_clients,
        "kpi_terminees": kpi_terminees,
        "kpi_en_cours": kpi_en_cours,
        "kpi_non_commencees": kpi_non_commencees,
        "kpi_pourcentage_terminees": kpi_pourcentage_terminees,

        # CA3M (saisie comptable)
        "total_ca3m": total_ca3m,
        "ca3m_terminees": ca3m_terminees,
        "ca3m_en_cours": ca3m_en_cours,
        "ca3m_non_commencees": ca3m_non_commencees,
        "ca3m_pourcentage_terminees": ca3m_pourcentage_terminees,

        # TVA
        "tva_month_label": mois_label.capitalize(),

        "tva_blanc": tva_blanc,
        "tva_orange": tva_orange,
        "tva_jaune": tva_jaune,
        "tva_teletransmis": tva_teletransmis,
        "tva_acceptes": tva_acceptes,

        "pct_blanc": pct_blanc,
        "pct_orange": pct_orange,
        "pct_jaune": pct_jaune,
        "pct_teletransmis": pct_teletransmis,
        "pct_acceptes": pct_acceptes,

        # Notifications paie
        "notifications_paie": notifications_paie,
    })
