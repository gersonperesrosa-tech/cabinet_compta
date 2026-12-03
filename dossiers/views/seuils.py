"""Seuils fiscaux."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import SeuilFiscalForm
from ..models import SeuilFiscal


    # -------------------------
    # SEUILS
    # -------------------------

# Seuils fiscaux


@login_required
def seuils_list(request):
    seuils = SeuilFiscal.objects.all().order_by("module", "code")
    return render(request, "dossiers/seuils_list.html", {"seuils": seuils})


@login_required
def seuils_add(request):
    if request.method == "POST":
        form = SeuilFiscalForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("seuils_list")
    else:
        form = SeuilFiscalForm()

    return render(request, "dossiers/seuils_form.html", {"form": form})


@login_required
def seuils_edit(request, pk):
    seuil = get_object_or_404(SeuilFiscal, pk=pk)

    if request.method == "POST":
        form = SeuilFiscalForm(request.POST, instance=seuil)
        if form.is_valid():
            form.save()
            return redirect("seuils_list")
    else:
        form = SeuilFiscalForm(instance=seuil)

    return render(request, "dossiers/seuils_form.html", {"form": form})


@require_POST
def seuils_delete(request, pk):
    seuil = get_object_or_404(SeuilFiscal, pk=pk)
    seuil.delete()
    return redirect("seuils_list")
