"""Notes sur les clients et notes personnelles."""

from django.contrib.auth.models import User
from django.db import models

from .clients import Client


# -------------------------------------------------------
# MODULE NOTE PRIVEE CLIENTS
# -------------------------------------------------------


class NoteTag(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    nom = models.CharField(max_length=50)

    def __str__(self):
        return self.nom


class NoteCategorie(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    nom = models.CharField(max_length=50)

    def __str__(self):
        return self.nom


class ClientNote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    contenu = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    categorie = models.ForeignKey(NoteCategorie, null=True, blank=True, on_delete=models.SET_NULL)
    tags = models.ManyToManyField(NoteTag, blank=True)

    def tags_list(self):
        return ", ".join(t.nom for t in self.tags.all())

    def categorie_nom(self):
        return self.categorie.nom if self.categorie else ""

class UserNoteCategorie(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    nom = models.CharField(max_length=100)

    def __str__(self):
        return self.nom


class UserNote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    categorie = models.ForeignKey(UserNoteCategorie, on_delete=models.SET_NULL, null=True, blank=True)
    titre = models.CharField(max_length=200, blank=True)
    contenu = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
