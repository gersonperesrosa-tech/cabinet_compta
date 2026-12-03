"""Notifications de paie et configuration des e-mails."""

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import NotificationEmailForm
from ..models import NotificationEmail, NotificationPaie, NotificationPaieLu


# ----------------------------------------------------
#   MODULE NOTIFICATIONS DASHBOARD DE LA PAIE
# ----------------------------------------------------


@login_required
@require_POST
def notification_paie_lu(request, notif_id):
    notif = get_object_or_404(NotificationPaie, id=notif_id)

    NotificationPaieLu.objects.get_or_create(
        notification=notif,
        user=request.user
    )

    return JsonResponse({"status": "ok"})


# ----------------------------------------------------
#  CONFIGURATION DES MAILS A ENVOYER
# ----------------------------------------------------


def notification_email_settings(request):
    emails = NotificationEmail.objects.all().order_by("event")
    form = NotificationEmailForm()

    if request.method == "POST":
        form = NotificationEmailForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("notification_email_settings")

    return render(request, "dossiers/notification_email_settings.html", {
        "emails": emails,
        "form": form,
    })


@require_POST
def notification_email_delete(request, email_id):
    email = get_object_or_404(NotificationEmail, id=email_id)
    email.delete()
    return redirect("notification_email_settings")
