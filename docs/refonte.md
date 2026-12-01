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

### Phase 2a · Restes de la phase 1 et modèles vides (faite le 01/12/2026, en deux push : code, puis migration)
Anciennes routes TVA, code lié aux modèles vides, puis migration `dossiers/0028` qui supprime ces 10 tables. Nombre de lignes en production au 01/12/2026 :

| Table | Lignes |
|---|---|
| `dossiers_tva` | 0 |
| `dossiers_tva_ca12` | 0 |
| `dossiers_historiquetva` | 0 |
| `dossiers_is` | 0 |
| `dossiers_clotureannee` (ancienne, à ne pas confondre avec `cloture_clotureannee`) | 0 |
| `dossiers_clotureclient` | 0 |
| `dossiers_kanbancolumn` | 0 |
| `dossiers_kanbancard` | 0 |
| `dossiers_kanbancardtag` | 0 |
| `dossiers_kanbantag` | 2 (étiquettes sans carte, perte acceptée) |

`TVAAnnee`, `TVAModule`, `TVAClientAnnee`, `TVADeclaration`, `ModuleFiscal`, `AnneeFiscale` et `ClientModuleFiscal` sont le système **actuel** : on n'y touche pas.

### Phase 2b · Découpage
**En premier :** Lister toutes les vues qui modifient la base sur une requête GET, et les passer en POST ou les supprimer.

**Puis corriger deux bugs :**
- `client_search` (recherche client) sans texte redirige vers `mon_espace`, une URL qui n'existe pas : la page plante.
- `user_space/dashboard.html` : un script appelle `/dossiers/notification-paie-lu/…`, une adresse qui n'existe pas (le second appel, `/dossiers/notifications/paie/…/lu/`, existe).

Ensuite : `dossiers/views.py` et `dossiers/models.py` deviennent des packages, **sans changer les noms d'URL ni les tables**.

### Phase 3 · Thème unique
CSS maison, police hébergée localement, un seul layout de base décliné en cabinet / client / partenaire, `docs/theme.md`.

### Phase 4 · Refonte page par page
Puis suppression de Bootstrap.

### Phase 5 · Modèles obsolètes
Suppression **un par un**, après vérification et accord de Gerson. Les 10 modèles vides sont traités en phase 2a.

## Décisions prises

- **Kanban** supprimé : les pages en phase 1, les tables en phase 2a.
- **Todo** à refaire en phase 4.
- Le **tableau expérimental** de clôture est conservé et deviendra définitif.
- L'**ancienne clôture** (`dossiers.ClotureClient`, `dossiers.ClotureAnnee`), vide en production, est supprimée en phase 2a.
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

### Repéré pendant la phase 2a
- `tva_franchise` et `tva_exoneres` : aucune page n'y mène.
- `dossiers/static/js/dashboard.js` n'est chargé par aucune page.
- Copies de `tva_admin.js` et `tva_admin.css` encore dans `staticfiles/` (à régler avec ce dossier).
- Après la migration, les types de contenu et permissions des modèles supprimés restent en base (comportement normal de Django). Ils ne gênent pas : l'export les retire.

## Sauvegarde : ce qu'il faut savoir

Page « Administrateur » puis « État des données » (superutilisateur).

**Contenu** : les données des apps du projet, les utilisateurs et les groupes. Pas les sessions, ni l'historique de `/admin/`, ni les types de contenu et permissions (recréés par `migrate`).

Les permissions qui portent sur un modèle supprimé sont retirées du fichier (pas de la base), sinon il ne se rechargerait pas.

**Sensible** : données personnelles et empreintes de mots de passe. Les mots de passe saisis dans le journal d'audit sont masqués dans le fichier.

**Recharger** (dans une base **vide**, jamais sur la production sans décision) :

1. `python manage.py migrate` avec le même code que lors de l'export, sans la variable `CREATE_SUPERUSER` ;
2. `python manage.py loaddata expertea-sauvegarde-AAAA-MM-JJ-HHMM.json.gz`.

**Limites**
- Les identifiants des utilisateurs et des groupes peuvent changer ; les liens sont conservés.
- Les tests vérifient l'aller-retour sur **SQLite**, pas sur PostgreSQL, et pas sur les données réelles.
- Ce n'est pas une copie complète de la base : elle ne remplace pas une sauvegarde PostgreSQL faite par le prestataire.
- **À faire** : essayer de recharger une vraie sauvegarde sur un poste local.
