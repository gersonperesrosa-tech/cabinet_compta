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
Trois push, sans aucune migration :
- **Push A1** (fait le 01/12/2026) : actions en POST, vues appelées par rien supprimées, bugs corrigés.
- **Push A2** (fait le 01/12/2026) : les pages de consultation ne créent plus de ligne en base à l'ouverture. La ligne est créée à « Enregistrer ». Les pages de gestion affichent toujours tous les clients concernés, même sans déclaration.
- **Push B** (préparé le 03/12/2026) : `dossiers/views.py`, `dossiers/models.py`, `paie/views_cabinet.py` et `facturation_sociale/views.py` deviennent des packages, **sans changer les noms d'URL ni les tables**. `cloture/views.py` n'est pas découpé (voir phase 2c).

Laissés tels quels, par décision : les consultations inscrites au journal d'audit, et la déconnexion par lien (à revoir en phase 3).

### Phase 2c · Clôture réduite à deux écrans (juste après la 2b)
Décision du cabinet, 01/12/2026. Rien n'est commencé.

- Seuls deux écrans de clôture restent : le tableau expérimental et le Juridique.
- Le tableau expérimental est renommé « Suivi Clôture » (titre, menu, textes). Retirer le sous-titre « Espace de test indépendant… » et le badge « Prêt ». Ses données sont conservées intégralement.
- Supprimés avec leurs données : Révision, Plaquettes/Liasses, Déclarations, Mission, CA12 et IS/CI de la clôture (ModuleCA12, ModuleISCI ; ces colonnes existent déjà dans Suivi Clôture), et la vue globale.
- Le Juridique sera refait en tableau de type tableur, sur le modèle de Suivi Clôture.

À régler aussi en 2c :
- `ClientArchiveMiddleware` prend tout `module_id` d'une adresse pour une fiche Révision (puis Plaquettes, CA12…), même sur les pages Juridique, Mission, TVA et fiscal. Il peut viser le mauvais client : refuser un enregistrement à tort, ou laisser modifier un client archivé.
- Le groupe 3 de la 2b (push A2) aura déjà corrigé le tableau expérimental, qui ne créera plus de lignes à l'ouverture.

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
- `data/clients.csv` reste dans l'historique git. Décision : on ne réécrit pas l'historique.

### Comportement
- `ClientArchiveMiddleware` met `module_paie` à faux quand on ouvre un client archivé qui l'a encore, même en GET. Une seule écriture par client, limitée à ce champ depuis la phase 2b. Gardé par décision.

### Repéré pendant la phase 0
- `cabinet_compta/context_processors.py` compare les groupes « Client » et « Partenaire » en respectant la casse, alors que `acces.py` l'ignore.
- `administration/views.py` : imports répétés et trois fonctions identiques pour vérifier le superutilisateur (`admin_required`, `is_admin`, `is_superadmin`).
- `CLAUDE.md` cite des fichiers `prompts/*.md` qui ne sont pas dans le dépôt.
- `cabinet_compta/settings_local.py` n'est pas commité : sans lui, les tests ne se lancent pas sur un autre poste.

### Repéré pendant la phase 2b
- `base.css` : `.table a { color: #000 !important }` met en noir tous les liens des tableaux, boutons compris. En attendant la phase 3, les boutons concernés ont `text-black`.
- Les deux affichages « None » (N-1 en gestion, commentaire du suivi comptable) sont corrigés (push B). Un « None » déjà **enregistré** comme texte dans un commentaire reste affiché : à effacer à la main.
- La colonne « N° client » des pages de gestion affiche « None » pour un client sans numéro (non corrigé).
- Routes en double gardées telles quelles : `suivi_comptable` a deux chemins, `clients/ajouter/` est déclaré deux fois.
- Les lignes vides créées par l'ancien fonctionnement restent en base (statut gris « — » dans les pages de gestion).

### Repéré pendant la phase 2a
- `tva_franchise` et `tva_exoneres` : aucune page n'y mène.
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
