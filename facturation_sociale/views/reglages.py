"""Configurations : prestations, prestataires et tarifs."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from ..decorators import acces_cabinet
from ..forms import PrestataireSocialForm, TarifPrestataireForm, TypePrestationForm
from ..models import PrestataireSocial, TarifPrestataire, TypePrestation


@acces_cabinet
def configurations(request):
    return render(
        request,
        "facturation_sociale/configurations.html",
    )


@acces_cabinet
def prestations(request):
    prestations = TypePrestation.objects.all()

    if request.method == "POST":
        form = TypePrestationForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "La prestation a été ajoutée avec succès.",
            )

            return redirect(
                "facturation_sociale:prestations"
            )

    else:
        form = TypePrestationForm()

    context = {
        "prestations": prestations,
        "form_prestation": form,
    }

    return render(
        request,
        "facturation_sociale/prestations.html",
        context,
    )


@acces_cabinet
def modifier_prestation(request, pk):
    prestation = get_object_or_404(
        TypePrestation,
        pk=pk,
    )

    prestations = TypePrestation.objects.all()

    if request.method == "POST":
        form = TypePrestationForm(
            request.POST,
            instance=prestation,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "La prestation a été modifiée avec succès.",
            )

            return redirect(
                "facturation_sociale:prestations"
            )

    else:
        form = TypePrestationForm(
            instance=prestation
        )

    context = {
        "prestations": prestations,
        "form_prestation": form,
        "prestation_modifiee": prestation,
    }

    return render(
        request,
        "facturation_sociale/prestations.html",
        context,
    )


@acces_cabinet
def prestataires(request):
    prestataires = PrestataireSocial.objects.all()

    if request.method == "POST":
        form = PrestataireSocialForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Le prestataire a été ajouté avec succès.",
            )

            return redirect(
                "facturation_sociale:prestataires"
            )

    else:
        form = PrestataireSocialForm()

    context = {
        "prestataires": prestataires,
        "form_prestataire": form,
    }

    return render(
        request,
        "facturation_sociale/prestataires.html",
        context,
    )


@acces_cabinet
def modifier_prestataire(request, pk):
    prestataire = get_object_or_404(
        PrestataireSocial,
        pk=pk,
    )

    prestataires = PrestataireSocial.objects.all()

    if request.method == "POST":
        form = PrestataireSocialForm(
            request.POST,
            instance=prestataire,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Le prestataire a été modifié avec succès.",
            )

            return redirect(
                "facturation_sociale:prestataires"
            )

    else:
        form = PrestataireSocialForm(
            instance=prestataire
        )

    context = {
        "prestataires": prestataires,
        "form_prestataire": form,
        "prestataire_modifie": prestataire,
    }

    return render(
        request,
        "facturation_sociale/prestataires.html",
        context,
    )


@acces_cabinet
def tarifs_prestataires(request):
    tarifs = (
        TarifPrestataire.objects
        .select_related(
            "prestation",
            "prestataire",
        )
        .all()
    )

    if request.method == "POST":
        form = TarifPrestataireForm(
            request.POST
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Le tarif prestataire a été ajouté avec succès.",
            )

            return redirect(
                "facturation_sociale:tarifs_prestataires"
            )

    else:
        form = TarifPrestataireForm()

    context = {
        "tarifs": tarifs,
        "form_tarif": form,
    }

    return render(
        request,
        "facturation_sociale/tarifs_prestataires.html",
        context,
    )


@acces_cabinet
def modifier_tarif_prestataire(request, pk):
    tarif = get_object_or_404(
        TarifPrestataire.objects.select_related(
            "prestation",
            "prestataire",
        ),
        pk=pk,
    )

    tarifs = (
        TarifPrestataire.objects
        .select_related(
            "prestation",
            "prestataire",
        )
        .all()
    )

    if request.method == "POST":
        form = TarifPrestataireForm(
            request.POST,
            instance=tarif,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Le tarif prestataire a été modifié avec succès.",
            )

            return redirect(
                "facturation_sociale:tarifs_prestataires"
            )

    else:
        form = TarifPrestataireForm(
            instance=tarif
        )

    context = {
        "tarifs": tarifs,
        "form_tarif": form,
        "tarif_modifie": tarif,
    }

    return render(
        request,
        "facturation_sociale/tarifs_prestataires.html",
        context,
    )
