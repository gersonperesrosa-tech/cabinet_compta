# Refonte de Gestion Expertea

Deux objectifs : nettoyer le code, puis donner un nouveau thème visuel. Les règles à respecter sont dans `CLAUDE.md`. On avance phase par phase, avec un plan court validé avant chacune.

## Phases

### Phase 0 · Fondations (faite le 30/11/2026)
Documentation, page « État des données », export de sauvegarde. Aucun comportement, modèle, URL ni réglage existant modifié.

### Phase 1 · Nettoyage sûr (faite le 01/12/2026)

**En premier :** Nettoyage des anciennes lignes AuditLog contenant des mots de passe en clair (migration de données, accord explicite requis, à faire après le téléchargement d'une sauvegarde).

Ensuite :
- templates orphelins ;
- fichiers « old » ;
- fonctions définies en double dans `dossiers/views.py` ;
- imports morts ;
- pages et menu du Kanban.

### Phase 2 · Découpage
`dossiers/views.py` et `dossiers/models.py` deviennent des packages, **sans changer les noms d'URL ni les tables**.

### Phase 3 · Thème unique
CSS maison, police hébergée localement, un seul layout de base décliné en cabinet / client / partenaire, `docs/theme.md`.

### Phase 4 · Refonte page par page
Puis suppression de Bootstrap.

### Phase 5 · Modèles obsolètes
Suppression **un par un**, après vérification et accord de Gerson.

- Vérifier les lignes TVA créées par erreur par les anciennes pages ca3m/ca3t/ca12.

## Décisions prises

- **Kanban** supprimé : les pages en phase 1, les tables en phase 5.
- **Todo** à refaire en phase 4.
- Le **tableau expérimental** de clôture est conservé et deviendra définitif.
- L'**ancienne clôture** (`dossiers.ClotureClient`, `dossiers.ClotureAnnee`) est à vérifier via la page « État des données ».
- **Bootstrap** retiré à la fin.

### Couleurs

| Couleur | Code | Usage |
|---|---|---|
| Marine | `#013363` | couleur principale de l'interface |
| Rouge | `#E4003A` | **signature uniquement** : logo, repère du menu actif. Jamais sur un bouton ni un badge |
| Gris | `#C6C6C6` | couleur du logo |

L'état « en retard » aura son propre rouge d'état, distinct du rouge de signature.

## À traiter plus tard (ne pas toucher sans décision)

### Réglages et dépôt
- `STATICFILES_STORAGE` est ignoré par Django 6 : à remplacer par `STORAGES`.
- `STATIC_ROOT = "static"`, dossier qui est aussi dans `.gitignore`.
- Dossier `staticfiles/` commité.
- `CSRF_TRUSTED_ORIGINS` (Render) obsolète.
- `ALLOWED_HOSTS = ["*"]`.
- Conflit de nom des templatetags `custom_tags` entre `dossiers` et `paie`.
- `data/clients.csv` reste dans l'historique git. Décision : on ne réécrit pas l'historique.

### Comportement
- `ClientArchiveMiddleware` écrit en base (`client.save()` sur `module_paie`) à chaque requête qui touche un client archivé, même en GET.

### Repéré pendant la phase 0
- `cabinet_compta/context_processors.py` compare les groupes « Client » et « Partenaire » en respectant la casse, alors que `acces.py` l'ignore.
- `administration/views.py` : imports répétés et trois fonctions identiques pour vérifier le superutilisateur (`admin_required`, `is_admin`, `is_superadmin`).
- `CLAUDE.md` cite des fichiers `prompts/*.md` qui ne sont pas dans le dépôt.
- `cabinet_compta/settings_local.py` n'est pas commité : sans lui, les tests ne se lancent pas sur un autre poste.

### Repéré pendant la phase 1
Pages déjà cassées, non modifiées :
- `/client/<id>/tva/<année>/` et la page IS d'un client (`dossiers/tva.html`, `dossiers/is.html`) héritent de `dossiers/base.html`, qui n'existe pas.
- `dossiers.views.cloture_annees` et `cloture_clients` (ancienne clôture) appellent des templates absents.
- `paie/client/mois_verrouille.html` n'existe pas.

Restes de l'ancien système TVA, à décider :
- Les routes `tva_ca3m_formulaire`, `tva_ca3m_save`, `tva_ca3t_popup`, `tva_ca3t_save`, `tva_ca12_popup`, `tva_ca12_save` et les trois `*_creer_annee_suivante` ne sont plus appelées par aucune page, mais elles **écrivent en base**.
- Quatre d'entre elles redirigent vers `/tva/ca3m/`, `/tva/ca3t/` ou `/tva/ca12/`, supprimées.

Autres :
- `notes/partials/notes_list.html` n'est plus inclus nulle part.
- CSS du Kanban encore présent dans `base.css` (partira avec le nouveau thème).
- La commande `import_clients` est conservée.

## Sauvegarde : ce qu'il faut savoir

Page « Administrateur » puis « État des données » (superutilisateur).

**Contenu** : les données des apps du projet, les utilisateurs et les groupes. Pas les sessions, ni l'historique de `/admin/`, ni les types de contenu et permissions (recréés par `migrate`).

**Sensible** : données personnelles et empreintes de mots de passe. Les mots de passe saisis dans le journal d'audit sont masqués dans le fichier.

**Recharger** (dans une base **vide**, jamais sur la production sans décision) :

1. `python manage.py migrate` avec le même code que lors de l'export, sans la variable `CREATE_SUPERUSER` ;
2. `python manage.py loaddata expertea-sauvegarde-AAAA-MM-JJ-HHMM.json.gz`.

**Limites**
- Les identifiants des utilisateurs et des groupes peuvent changer ; les liens sont conservés.
- Les tests vérifient l'aller-retour sur **SQLite**, pas sur PostgreSQL, et pas sur les données réelles.
- Ce n'est pas une copie complète de la base : elle ne remplace pas une sauvegarde PostgreSQL faite par le prestataire.
- **À faire** : essayer de recharger une vraie sauvegarde sur un poste local.
