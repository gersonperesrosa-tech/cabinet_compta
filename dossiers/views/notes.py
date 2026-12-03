"""Notes clients et notes personnelles."""

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from ..models import (
    Client,
    ClientNote,
    NoteCategorie,
    NoteTag,
    UserNote,
    UserNoteCategorie,
)


# ----------------------------------------------------
#   NOTES CLIENTS
# ----------------------------------------------------


@login_required
def client_notes(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    # Notes filtrées par utilisateur
    notes = ClientNote.objects.filter(
        client=client,
        user=request.user
    ).order_by("-created_at")

    # Tags & catégories du client
    tags = NoteTag.objects.filter(client=client)
    categories = NoteCategorie.objects.filter(client=client)

    # Année actuelle pour le bouton "Suivi comptable"
    current_year = now().year

    # Création d'une nouvelle note
    if request.method == "POST":
        contenu = request.POST.get("contenu")
        categorie_id = request.POST.get("categorie")
        tags_ids = request.POST.getlist("tags")

        if contenu:
            note = ClientNote.objects.create(
                user=request.user,
                client=client,
                contenu=contenu,
                categorie_id=categorie_id if categorie_id else None
            )
            note.tags.set(tags_ids)

        return redirect("client_notes", client_id=client.id)

    return render(request, "notes/client_notes_page.html", {
        "client": client,
        "notes": notes,
        "tags": tags,
        "categories": categories,
        "current_year": current_year,   # 🔥 indispensable pour ton bouton
    })


@login_required
def edit_note(request, note_id):
    note = get_object_or_404(ClientNote, id=note_id, user=request.user)
    client = note.client

    tags = NoteTag.objects.filter(client=client)
    categories = NoteCategorie.objects.filter(client=client)

    if request.method == "POST":
        note.contenu = request.POST.get("contenu")
        note.categorie_id = request.POST.get("categorie") or None
        note.tags.set(request.POST.getlist("tags"))
        note.save()

        return redirect("client_notes", client_id=client.id)

    return render(request, "notes/edit_note.html", {
        "note": note,
        "tags": tags,
        "categories": categories,
    })


@login_required
def view_note(request, note_id):
    note = get_object_or_404(ClientNote, id=note_id, user=request.user)
    return render(request, "notes/view_note.html", {"note": note})


@login_required
@require_POST
def delete_note(request, note_id):
    note = get_object_or_404(ClientNote, id=note_id, user=request.user)
    client_id = note.client.id
    note.delete()
    return redirect("client_notes", client_id=client_id)


@login_required
def add_tag(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    if request.method == "POST":
        nom = request.POST.get("nom")
        if nom:
            NoteTag.objects.create(client=client, nom=nom)

    return redirect("client_notes", client_id=client.id)


@login_required
def add_categorie(request, client_id):
    client = get_object_or_404(Client, id=client_id)

    if request.method == "POST":
        nom = request.POST.get("nom")
        if nom:
            NoteCategorie.objects.create(client=client, nom=nom)

    return redirect("client_notes", client_id=client.id)


@login_required
@require_POST
def delete_categorie(request, cat_id):
    cat = get_object_or_404(NoteCategorie, id=cat_id)
    client_id = cat.client.id
    cat.delete()
    return redirect("client_notes", client_id=client_id)


# ----------------------------------------------------
#   NOTES PERSONNELLES
# ----------------------------------------------------


@login_required
def add_user_note_categorie(request):
    if request.method == "POST":
        nom = request.POST.get("nom")
        if nom:
            UserNoteCategorie.objects.create(
                user=request.user,
                nom=nom
            )
        return redirect("add_user_note")  # retour au formulaire de note

    return render(request, "dossiers/add_user_note_categorie.html")


@login_required
def user_notes(request):
    notes = UserNote.objects.filter(user=request.user)

    # Filtre texte
    search = request.GET.get("search")
    if search:
        notes = notes.filter(
            Q(titre__icontains=search) |
            Q(contenu__icontains=search)
        )

    # Filtre catégorie
    categorie_id = request.GET.get("categorie")
    if categorie_id:
        notes = notes.filter(categorie_id=categorie_id)

    categories = UserNoteCategorie.objects.filter(user=request.user)

    notes = notes.order_by("-created_at")

    return render(request, "dossiers/user_notes_list.html", {
        "notes": notes,
        "categories": categories,
        "search": search,
        "categorie_id": categorie_id,
    })


@login_required
def add_user_note(request):
    user = request.user

    # Charger toutes les catégories de l'utilisateur
    categories = UserNoteCategorie.objects.filter(user=user)

    # ----------------------------------------------------
    # 1) SUPPRESSION D'UNE CATÉGORIE
    # ----------------------------------------------------
    if request.method == "POST" and "delete_category" in request.POST:
        cat_id = request.POST.get("delete_category")
        UserNoteCategorie.objects.filter(id=cat_id, user=user).delete()
        return redirect("add_user_note")

    # ----------------------------------------------------
    # 2) AJOUT D'UNE NOUVELLE CATÉGORIE
    # ----------------------------------------------------
    if request.method == "POST" and "new_category" in request.POST:
        nom = request.POST.get("nom_categorie")
        if nom:
            UserNoteCategorie.objects.create(user=user, nom=nom)
        return redirect("add_user_note")

    # ----------------------------------------------------
    # 3) CRÉATION D'UNE NOUVELLE NOTE
    # ----------------------------------------------------
    if request.method == "POST" and "new_note" in request.POST:
        titre = request.POST.get("titre")
        contenu = request.POST.get("contenu")
        categorie_id = request.POST.get("categorie")

        if contenu:
            UserNote.objects.create(
                user=user,
                titre=titre,
                contenu=contenu,
                categorie_id=categorie_id if categorie_id else None
            )
        return redirect("user_notes")

    # ----------------------------------------------------
    # 4) AFFICHAGE DU FORMULAIRE
    # ----------------------------------------------------
    return render(request, "dossiers/add_user_note.html", {
        "categories": categories,
    })


@login_required
def edit_user_note(request, note_id):
    note = get_object_or_404(UserNote, id=note_id, user=request.user)
    categories = UserNoteCategorie.objects.filter(user=request.user)

    if request.method == "POST":
        note.titre = request.POST.get("titre")
        note.contenu = request.POST.get("contenu")
        note.categorie_id = request.POST.get("categorie") or None
        note.save()
        return redirect("user_notes")

    return render(request, "dossiers/edit_user_note.html", {
        "note": note,
        "categories": categories,
    })


@login_required
@require_POST
def delete_user_note(request, note_id):
    note = get_object_or_404(UserNote, id=note_id, user=request.user)
    note.delete()
    return redirect("user_notes")


@login_required
def view_user_note(request, note_id):
    note = get_object_or_404(UserNote, id=note_id, user=request.user)
    return render(request, "dossiers/view_user_note.html", {"note": note})
