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
Décision du cabinet, 01/12/2026, précisée le 03/12/2026. Trois push.

- Seuls deux écrans de clôture restent : le tableau expérimental, renommé « Suivi Clôture », et le Juridique.
- Le Juridique devient un tableau identique au Suivi Clôture (même moteur), avec ses colonnes : Juridique fait, Envoi client, Retour client, Envoi greffe, Validation greffe. **On repart à vide** : les 5 fiches `ModuleJuridique` ne sont pas reprises, Gerson les ressaisit.
- Supprimés avec leurs données : Révision, Plaquettes/Liasses, Déclarations, Mission, CA12 et IS/CI de la clôture (ModuleCA12, ModuleISCI ; ces colonnes existent déjà dans Suivi Clôture), la vue globale et l'ancien Juridique (`ModuleJuridique`).
- Conservés avec toutes leurs données : `cloture.ClotureAnnee`, le Suivi Clôture.

**Push 1** (préparé le 03/12/2026)
- Migration `cloture/0014` : champ `tableau` sur `ClotureExperimentaleLigne`, unicité (clôture, client, tableau). Lignes existantes = « cloture ».
- Colonnes par tableau dans `cloture/views.py` (`TABLEAUX`) ; une vue, un template, une sauvegarde qui vérifie la colonne.
- Juridique : `/cloture/suivi-juridique/`. Inscrit au juridique = une ligne « juridique » existe, créée par « Ajouter le juridique » sur la page d'une année. Jamais sans clôture.
- La sauvegarde de cellule refuse un client archivé.
- Menu : « Suivi Clôture » et « Juridique ». Les anciennes pages restent accessibles par leur adresse.

**Push « archivage »** (préparé le 03/12/2026, avant le push 2)
- Migration `dossiers/0029` : `Client.date_archivage`, rempli par `Client.save()`. Clients déjà archivés datés du 03/12/2026 (date conventionnelle, tous archivés en 2026).
- Règle du cabinet : dans le Suivi Clôture et le Juridique, un client archivé reste visible jusqu'à l'année de son archivage incluse (grisé, « Archivé »), saisie comprise. Il disparaît ensuite.

**Push 2** (préparé le 03/12/2026, sans migration)
- Vues, routes, templates, admin et templatetags des anciens modules et de la vue globale supprimés. L'inscription d'un client ne crée plus les 6 anciennes fiches. `/cloture/juridique/` redirige vers le nouveau Juridique.
- **Bug TVS** (signalé le 03/12/2026). Cause : `ClientArchiveMiddleware` prenait tout `module_id` d'une adresse pour une fiche Révision (puis Plaquettes, CA12…). Sur les pages d'ajout de clients d'un module fiscal (TVS, IS, CFE…) ou TVA, `module_id` est celui du module : si la fiche de clôture portant ce numéro appartenait à un client archivé, l'ajout était refusé (« client archivé ») et ce client perdait `module_paie` à la simple ouverture de la page. Corrigé : le client n'est déduit que de `client_id`, `tva_client_annee_id` et `client_module_id` (`CLIENT_PAR_PARAMETRE`). Toutes les routes portant ces paramètres sont figées dans `cabinet_compta/test_middleware_archive.py`.

**Push 3** (préparé le 03/12/2026, accord de Gerson) : migration `cloture/0015`, uniquement des `DeleteModel` pour les 7 anciens modèles, avec leurs données. Test du bug TVS adapté. Après ce push, la phase 2c est terminée.

### Phase 3 · Thème unique (préparée le 03/12/2026, sans migration)
CSS maison (`dossiers/static/css/theme.css`), police Manrope hébergée dans le projet, un seul layout (`templates/layout/app.html`) décliné en cabinet / client / partenaire, référence `docs/theme.md`. Menu défini dans `cabinet_compta/menu.py`. Planche de validation : `/admin-panel/theme/`. Test de garde : `cabinet_compta/test_theme.py`. Aucune page existante ne change d'affichage.

### Phase 4 · Refonte page par page
Une page ou un groupe de pages **par push**, dans cet ordre (décidé le 03/12/2026). Chaque page migrée étend `layout/app.html` et respecte la règle 11 de `CLAUDE.md` (le test de garde la vérifie automatiquement).

1. **4.1 TVA CA3M**, en deux push :
   - **4.1a** (préparé le 03/12/2026) : statut du suivi comptable à trois valeurs, mensuel (migration `dossiers/0030`), règle commune `dossiers/statut_suivi.py`, remise à zéro supprimée. Les anciennes cases `saisie_en_cours` / `saisie_terminee` restent en base : **à supprimer plus tard**, après vérification en production et accord de Gerson.
   - **4.1a mis en production et vérifié le 03/12/2026.**
   - **4.1b** (préparé le 03/12/2026, sans migration) : page pilote CA3M au nouveau thème, composant **cellule modifiable** (`docs/theme.md` § 6), montants TVA et fiscalité en euros entiers, « Rejeté » dans la saisie CA3M. Les autres pages TVA ne changent pas.
   - **4.1c** (préparé le 04/12/2026, sans migration) : listes et gestion en pleine largeur, texte des tableaux 12,5 px, lignes de 34 px (`docs/theme.md`).
2. **4.2** Reste de la TVA, en trois push :
   - **4.2a** (préparé le 04/12/2026, sans migration) : CA3M terminée. Cellule modifiable de type **texte** ; **un seul point d'entrée pour toute la TVA** (`tva_cellule`, colonnes déclarées par régime dans `CELLULES_TVA`, remplace `tva_ca3m_cellule`) ; responsable modifiable dans le tableau (0 à 2 lettres) ; nom du client → fiche client ; **page de détail CA3M supprimée** (`tva_saisie_ca3m`, son template et `tva/partials/statut_options_tva.html`) ; liens Modules TVA et fiche client (hub) vers la page de gestion (`?annee=` = id de `TVAAnnee`).
   - **4.2b** (préparé le 04/12/2026, **migration `dossiers/0031`**, ajouts seulement) : CA3T et CA12 au nouveau thème, sur le gabarit commun des trois régimes (`REGIMES_TVA`, `_page_gestion`, `tva/gestion/gestion.html`, la CA3M rendue à l'identique). Initiales des trimestres et des échéances CA12 (`user_t1` à `user_t4`, `user_acompte_1`, `user_acompte_2`, `user_solde`). CA12 : TVA N‑1 enregistrée ou calculée, total recalculé après chaque saisie (valeurs dépendantes du composant), commentaire en cellule texte. Pages de détail `tva_saisie_ca3t` et `tva_saisie_ca12` supprimées, ainsi que `dossiers/views/tva_saisie.py` et `tva/partials/statut_badge_mini.html`. Plus aucune route ne porte `tva_client_annee_id` : le test « client archivé toujours bloqué » vérifie l'historique TVA du client à la place.
   - **4.2c** (faite le 04/12/2026, sans migration) : page unique « Franchise et exonérés » ; anciennes pages en double (`tva_franchise`, `tva_exoneres`) et pages séparées supprimées ; code mort de la 4.2b retiré. **La TVA est terminée.** Suite : 4.3 Fiscal et URSSAF.
3. **4.3** Fiscal (IS, CFE, CVAE, TVS, DES/DEB, Dividendes, DP) et URSSAF. Principe (décision de Gerson) : **simplifier, pas révolutionner** : mêmes informations qu'aujourd'hui, nouveau thème, saisie directe dans le tableau, pages de saisie supprimées.
   - **4.3a** (préparée le 07/12/2026, sans migration) : URSSAF mensuelle et trimestrielle. Construction commune avec la TVA extraite dans `dossiers/gestion_periodes.py` et les gabarits `gestion/_*.html` (TVA rendue à l'identique : HTML et captures comparés) ; point d'entrée unique de la fiscalité `fiscal_cellule` (`GESTIONS_FISCALES`, `dossiers/views/fiscal_gestion.py`) ; pages `urssaf/mensuel/` et `urssaf/trimestriel/` avec `?annee=<id AnneeFiscale>`, anciennes adresses en 301. Supprimés : pages de saisie URSSAF, anciens gabarits de gestion, ajout de clients mort (`clients_disponibles`), `URSSAFMensuelle.get_mensuels()` et `URSSAFTrimestrielle.get_trimestres()`.
   - **4.3b** (préparée le 07/12/2026, sans migration) : IS, CFE, CVAE au nouveau thème, sur la même construction (`GESTIONS_FISCALES` + colonnes `ColonneEnPlus`), saisie dans le tableau par `fiscal_cellule`. Nouvelle description de champ **`MontantTexte`** (`dossiers/cellule.py`) : montants enregistrés en texte, **sans conversion ni migration** (« 391+413 » compté 804, « ROLE SUPP EN 2027 » affiché tel quel). Total calculé (jamais enregistré), N‑1 / N‑2 saisis ou calculés, **marque de seuil** (gras 800 + triangle d'alerte, seuils lus dans `SeuilFiscal`), indicateurs sur la prochaine échéance, colonne Commentaire sur l'IS et la CFE (500 caractères à la saisie), bouton « Masquer les CFE acceptées » (`filtres.js`). Adresses `fiscal/is/gestion/`, `cfe/gestion/`, `cvae/gestion/` (`?annee=`), anciennes en 301. Supprimés : vues et gabarits de saisie et de gestion IS, CFE, CVAE, tags `seuil_style` et `seuil_depasse`.
   - **4.3c** (préparée le 07/12/2026, sans migration) : TVS, DES/DEB, Dividendes au nouveau thème, trois entrées de plus dans `GESTIONS_FISCALES`, **sans indicateurs**. Nouvelle cellule **Date** (`Date`, `cellule.js`). TVS : **détail des véhicules déplié sous le client** (composant commun `.ligne-detail`, `data-deplier`), saisi par `fiscal_cellule` (`sous_ligne`, jamais recréé), boutons « Ajouter un véhicule » et suppression (POST, confirmation, audit) ; Total TVS saisi à la main + pastille `statut_tvs`. DES/DEB : référence + pastille par mois, responsable et retour client en texte libre. Dividendes : montant (0 = vide), dates, 2777D et 2561 (date + pastille), colonne Commentaire ajoutée (décision de Gerson). Adresses `tvs/gestion/`, `desdeb/gestion/`, `dividendes/gestion/` (`?annee=`), anciennes en 301. Supprimés : 6 vues et 6 gabarits, `partials/statut_options.html`, paramètre d'année fiscale des liens du menu (plus utilisé). Le Dossier permanent reste à part (4.8).
   - **4.3d** (préparée le 08/12/2026, sans migration) : finitions en composants communs. Lien « Dossier permanent » déplacé dans la section Clients du menu. **Tri des colonnes** au simple clic (`tri.js`, `gestion/_tri.html`, `valeur_tri` / `ajouter_tri`) sur la TVA, l'URSSAF et toute la fiscalité. Bouton **« Masquer les déclarations traitées »** sur la période des indicateurs (`bouton_masquer_traitees`, `gestion/_masquer.html`) : CA3M, CA3T, CA12, URSSAF, IS, CVAE. **Défilement automatique** vers la période en cours de traitement (`data-defiler`) : CA3M, CA3T, URSSAF, DES/DEB. **La phase 4.3 est terminée.**
4. **4.4** Suivi comptable (préparée le 08/12/2026, sans migration) : **une seule page en tableau modifiable**, fiche supprimée (vue `suivi_comptable`, `dossiers/suivi_comptable.html`, `SuiviComptableForm`, ancien gabarit de liste et ses scripts, `dict_extras`). Anciennes adresses de la fiche en 301 vers la page. Point d'entrée `suivi_cellule` ; nouveaux types de cellule **Mois** et **Case à cocher**, option **centimes** de `Montant` (CA actuel), statut modifiable par palette d'icônes (`lire_ligne` / `ecrire_ligne`). Composant commun **cartes-filtres** (`filtres.js`, resservira au Suivi Clôture). **Statut et CA actuel lus sur le dernier suivi** du client (`derniers_suivis`) : TVA, fiscalité, Franchise et exonérés, hub client, tableau de bord.
5. **4.5** Clôture, en deux push :
   - **4.5a** (préparée le 08/12/2026, **migration `cloture/0016`**, listes de choix seulement) : nouvel onglet **ECF** (choix `ecf` du champ `tableau`, 11 colonnes), libellé « À faire » pour `non_commence`. **Une seule page pour Suivi Clôture, Juridique et ECF** au nouveau thème (`cloture/suivi.html`, `static/js/suivi_cloture.js`), Tabulator 6.6.1 hébergé dans le projet (`static/vendor/tabulator/`, plus d'appel à unpkg), composant « Tableau Tabulator » (`theme.css` § 21, `docs/theme.md` § 5). Cartes-filtres, filtre par nom, tri, collage contrôlé (cases refusées signalées). `TABLEAUX` décrit aussi les colonnes d'identité ; régime TVA commun (`dossiers/regime_tva.py`, sorti de `views/suivi.py`). Inscription Juridique / ECF par le même code (`_lignes_inscrites`, `_inscrire`, `cloture_ajouter_inscription`, `cloture_retirer_inscription`) ; retirer un client de l'année supprime ses lignes Juridique et ECF. Seuls les clients de l'année sont affichés. Pages des années au nouveau thème : page unique « Années de clôture » (création refusée pour une année existante), page d'une année, ajout de clients (cases dépendantes `data-coche-si`). Adresses : `/cloture/suivi/` (ancienne en 301), `/cloture/suivi-ecf/`. Supprimés : `tableau_experimental.html`, `create.html`, colonne et liste « Statut général », bouton « Masquer les terminés ».
   - **4.5b** (préparée le 10/12/2026, sans migration) : **clients archivés dans un second tableau** replié sous le tableau principal, dans la même carte (composant commun `gestion/_archives.html` ; clôture : seconde instance Tabulator créée par le même code, `creerTableau`), sur CA3M, CA3T, CA12, Franchise et exonérés (chaque carte a ses archivés), URSSAF, IS, CFE, CVAE, TVS (détail déplié en lecture seule), DES/DEB, Dividendes, Suivi Clôture, Juridique, ECF. Mêmes colonnes et même gabarit de ligne (en-tête et ligne de chaque page sortis en gabarits), lignes grisées sans badge, lecture seule sauf en clôture ; filtre par nom commun (« Clients archivés (2 sur 5) » dès qu'un filtre est saisi), tri séparé ; cartes, « Masquer… », indicateurs et défilement sur le principal seulement (« Masquer… » ne vise plus les archivés). **Statut du suivi comptable cliquable** (`composants/statut_suivi.html` + `statuts_colonne`) : lien vers le Suivi comptable `?client=<id>`, qui signale la ligne (défilement, fond `--marine-soft` qui s'estompe, filtre vidé, carte « Tous ») ; cellule vide sans saisie comptable (règle avant l'archivage) ; archivé sans lien. Décisions de Gerson du 08 et du 10/12/2026 : compteur « 2 sur 5 » tableau ouvert ou replié ; titre des cartes Franchise et exonérés sur les actifs seulement. Pas concernés : Clients, Archives, Dossier permanent, Paie, Facturation sociale, Suivi comptable, tableau de bord, hub client.
   - **4.5c** (préparée le 10/12/2026, sans migration, aucune donnée ni aucun texte changé) : **icône propre au statut du suivi comptable**, un document au coin plié avec 3 lignes, sans coche (`.suivi-doc` + `{% icone_suivi %}`, un seul dessin ; À faire blanc, En cours jaune à lignes foncées, Terminé vert foncé à lignes blanches). Le rond avec une coche pouvait se lire « déclaration faite » et servait aussi au statut de la clôture. Appliquée partout où s'affiche le statut du suivi comptable : composant `composants/statut_suivi.html` (TVA CA3M, CA3T, CA12, Franchise et exonérés, URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes, archivés compris), page du Suivi comptable (colonne, palette, cartes), planche. Inchangés : Suivi Clôture, Juridique, ECF (rond `.status`, cartes comprises), pastilles `.dot`. Icône de la colonne Statut du Suivi comptable recentrée (elle était calée à droite). **La phase 4.5 est terminée.**
6. **4.6** Paie cabinet.
7. **4.7** Facturation sociale.
8. **4.8** Clients (liste, fiche, hub, archives, recherche). À regarder : `Client.module_cloture` n'est utilisé par aucune inscription de clôture (les inscriptions passent par `ClotureAnnee.clients`), relevé en 4.5a.
9. **4.9** Notes et Todo (à refaire).
10. **4.10** Portails client et partenaire.
11. **4.11** Administration et pages de connexion.
12. **4.12** Suppression de Bootstrap et des anciens CSS (`base.css`, `dashboard.css`, `base.html`…).
13. **Tableau de bord** en dernier, sur une maquette à part.

À inclure (décidé le 03/12/2026) :
- **Refonte des notes.** Constat au 03/12/2026 : une note client (`ClientNote`) n'est visible que par son auteur (liste filtrée sur `user=request.user`, consultation, modification et suppression aussi ; pas dans `/admin/`). Seuls les étiquettes et catégories d'un client sont communes. Le contenu est le HTML de l'éditeur Quill, enregistré tel quel et réaffiché avec `|safe` (6 templates de notes client et personnelles).

  Organisation confirmée par Gerson (03/12/2026, remplace la précédente) :
  - « Notes » : notes personnelles de chaque utilisateur.
  - « Notes client » : notes personnelles de chaque utilisateur sur un client (fiche client, suivi comptable).
  - Contenus partagés par tout le cabinet : le commentaire de la fiche client (`Client.commentaires`) et le commentaire du suivi comptable (`SuiviComptable.commentaire`). Ce sont des champs texte, échappés automatiquement par Django. Vérifié le 03/12/2026 : aucun `|safe` ne s'y applique, ni aucun filtre maison marqué sûr (`empty_dash`, `default`).

  Le nettoyage du HTML de l'éditeur (liste blanche de balises, à l'enregistrement et à l'affichage) est une **bonne pratique** pour la phase 4, plus une priorité : aucune note n'est vue par un autre que son auteur.

  **Point bloquant à vérifier avant la phase 4** : on ne sait pas si le serveur du prestataire installe les nouveaux paquets de `requirements.txt` au déploiement. Ne pas ajouter de dépendance sans l'accord de Gerson ; si besoin, prévoir une solution sans nouvelle dépendance (ex. nettoyage avec `html.parser` de la bibliothèque standard).
- **Tri des colonnes de tableau** : à prévoir comme composant commun du thème si utile (l'ancien `table-sort.js` n'a jamais été en production).
- **Tableau de bord** : supprimer le code mort `graph1|safe`, `graph2|safe`, `calendar|safe` de `dashboard/dashboard.html` (la vue ne fournit aucune de ces variables).

### Phase 5 · Modèles obsolètes
Suppression **un par un**, après vérification et accord de Gerson. Les 10 modèles vides sont traités en phase 2a.

Champs à supprimer (plus ni lus ni écrits) :
- `SuiviComptable.saisie_en_cours`, `saisie_terminee` (depuis la 4.1a).
- `SuiviComptable.periode_traitement` : jamais utilisé, vide partout (constaté en 4.4).
- `TVSDeclaration.soumis_tvs_n` (case plus affichée), `TVSVehicule.statut_tvs` (jamais enregistré par l'ancienne saisie, plus affiché), `DividendesDeclaration.statut_dividendes` (remis à vide à chaque enregistrement par l'ancienne saisie, plus affiché ni écrit) : depuis la 4.3c. `TVSDeclaration.commentaire_global` n'est plus affiché nulle part (vide en production au 04/12/2026).
- `ISDeclaration.total_is`, `CFEDeclaration.total_cfe`, `CVAEDeclaration.total_cvae` (depuis la 4.3b : le total est calculé). Au 04/12/2026, deux totaux CFE enregistrés différaient du calcul : « 416,00 € » pour un solde « 416+416 » (le calcul affiche 832) et « NaN € » pour un solde « ROLE SUPP EN 2027 » (vide). À regarder avant la suppression.

## Décisions prises

- **Kanban** supprimé : les pages en phase 1, les tables en phase 2a.
- **Todo** à refaire en phase 4.
- Le **tableau expérimental** de clôture est conservé et devient « Suivi Clôture » (phase 2c) ; le Juridique utilise le même moteur.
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
- **Tableau de bord** : les clients sans suivi comptable (`module_saisie` décoché) ne doivent pas être comptés dans ses données (décision de Gerson du 08/12/2026). À voir quand il sera refait.

### Repéré pendant la phase 0
- `cabinet_compta/context_processors.py` compare les groupes « Client » et « Partenaire » en respectant la casse, alors que `acces.py` l'ignore.
- `administration/views.py` : imports répétés et trois fonctions identiques pour vérifier le superutilisateur (`admin_required`, `is_admin`, `is_superadmin`).
- `CLAUDE.md` cite des fichiers `prompts/*.md` qui ne sont pas dans le dépôt.
- `cabinet_compta/settings_local.py` n'est pas commité : sans lui, les tests ne se lancent pas sur un autre poste.

### Repéré pendant la phase 4.1b
- **Liste de statuts `partials/statut_options.html`** : elle ne sert plus à la TVA (la saisie CA3M a sa liste, `tva/partials/statut_options_tva.html`, avec « Rejeté ») mais reste utilisée par 8 saisies fiscales : IS, CFE, CVAE, TVS, DES/DEB, URSSAF mensuel et trimestriel, Dividendes. Elle ne propose pas « Rejeté » (ROUGE), alors que les modèles URSSAF et Dividendes l'ont dans leurs choix : un statut « Rejeté » y repasse à « Blanc » si on réenregistre la saisie. À régler en 4.3 (même risque que celui corrigé ici pour CA3M). **Réglé pour l'URSSAF en 4.3a** et pour **IS, CFE, CVAE en 4.3b** (saisie dans le tableau, palette des 7 statuts) ; **réglé pour TVS, DES/DEB et Dividendes en 4.3c** : la liste est supprimée.
- Saisie CA3M : un montant à centimes (ancien) était effacé si l'on réenregistrait la page de saisie (`clean_int`). Décision du 03/12/2026 : euros entiers, la cellule refuse les centimes. **Réglé en 4.2a** : la page de saisie CA3M est supprimée.
- `ca3t.html`, `ca12.html` : gardent leur tri au clic et leur recherche ; à reprendre en 4.2b avec `filtres.js` et la cellule. **Réglé en 4.2b** (gabarit commun, filtre en direct, tri par échéance puis nom).

### Repéré pendant la phase 4.5a
- « Non commencé » s'affiche encore hors de la clôture : tableau de bord (`user_space/dashboard.html`, légende et graphique) et saisie du Dossier permanent (`dp/dp_saisie.html`). À passer en « À faire » avec leurs pages (tableau de bord en dernier, Dossier permanent en 4.8).
- L'ancien menu `base.html` (pages pas encore migrées) garde son lien « Inscriptions clôture » vers `cloture/create/`, qui mène maintenant à la page des années ; il n'a pas de lien ECF (le nouveau menu l'a).
- En local (SQLite), plusieurs enregistrements simultanés (collage d'une plage sur plusieurs lignes) peuvent échouer par « database is locked » ; la cellule revient à sa valeur et l'erreur est affichée. En production (PostgreSQL), les lignes sont verrouillées une par une : pas ce problème.
- Tabulator écrit un avertissement dans la console (« frozen columns … selectRange ») : déjà présent avant, sans effet constaté.

### Repéré pendant la phase 4.4
- Des « Dernier mois » anciens sont mal écrits (« 062026 », « 11/26 ») : affichés tels quels, Gerson les corrige à la main (une saisie les réécrit en « MM/AAAA »).
- Le CA actuel garde ses centimes en base ; seul l'affichage est arrondi à l'euro.

### Repéré pendant la phase 4.3d
- **La 4.3c n'était pas sur `origin/main`** au début de la 4.3d (origin s'arrêtait à la 4.3b, `29d4f5f`) : la branche `refonte-phase-4-3d` part de `refonte-phase-4-3c` et contient donc la 4.3c.
- Défilement automatique : quand la colonne visée est près de la fin du tableau (ex. novembre de la CA3M), le tableau défile au plus loin possible ; la colonne est visible mais pas collée aux colonnes fixes.
- Tri par nom de la TVA (ordre normal de la page) : toujours `nom.lower()` (voir 4.3a) ; le tri au clic, lui, ignore les accents.

### Repéré pendant la phase 4.3c
- **Hub client** : montant des Dividendes affiché brut (« 5000,00 ») et Total TVS tel qu'enregistré ; DES/DEB avec l'ancien badge `partials/statut_badge.html` (gardé pour lui seul). À reprendre en 4.8.
- **Page Dividendes, DES/DEB** : le tableau défile dans sa carte à 1366 px, menu déplié (comme la CA3M). La TVS tient sans défilement.
- `ancienne_saisie` (`fiscal_gestion.py`) : redirection commune des anciennes pages de saisie fiscales, paramètre `cm_id` (le middleware des archivés ne s'en mêle pas : la page de gestion est en lecture seule pour eux).

### Repéré pendant la phase 4.3b
- **Commentaire CVAE** (`commentaire_plus_1500`) : jamais affiché dans la gestion, saisi seulement dans l'ancienne page de saisie, vide en production au 04/12/2026. Plus modifiable depuis la 4.3b (rien n'est perdu). À ajouter comme sur l'IS si le besoin revient.
- `ColonneEnPlus` est propre à la fiscalité ; la CA12 garde sa construction (`_colonnes_ca12`, `_cellules_ca12`). À rapprocher si une autre page TVA en a besoin.

### Repéré pendant la phase 4.3a
- **Hub client, CA3T** : `client_hub.html` boucle sur `tva_ca3t.get_trimestres`, alors que `tva_ca3t` est une `TVADeclaration`, qui n'a jamais eu cette méthode (elle était sur `URSSAFTrimestrielle`) : la ligne T1 à T4 du hub est vide. Défaut antérieur, non corrigé (le hub sera repris en 4.8).
- **Tri par nom de la TVA** : `nom.lower()` range un nom accentué (« Ébénisterie ») après Z (CA3M, CA3T, CA12 à échéance égale, Franchise et exonérés). Non modifié (TVA identique). L'URSSAF trie sans les accents (`cle_alphabetique`) : à appliquer à la TVA, sur décision.

### Repéré pendant la phase 4.2b
- `clean_statut` (`dossiers/views/commun.py`) n'est plus appelé nulle part depuis la suppression des pages de détail CA3T et CA12. Gardé (hors de la liste des suppressions) : à retirer avec accord. **Supprimé en 4.2c**, avec `TVA_ALLOWED_STATUTS`.
- `TVADeclaration.get_trimestriels()` et `get_annuel()` ne sont appelés nulle part (`get_mensuels()` sert encore au hub client). Gardés, même raison. **Supprimés en 4.2c.**
- L'ancienne saisie CA12 enregistrait **0** pour une case vide (TVA N‑1, acomptes, solde) et un calcul N‑1 pris dans n'importe quelle déclaration de l'année précédente. Décision du 04/12/2026 : un 0 enregistré dans la TVA N‑1 vaut « pas de valeur » (le calcul s'affiche) ; acomptes et solde à 0 restent affichés « 0 ». Aucune donnée modifiée.
- `ClientArchiveMiddleware` reconnaît toujours `tva_client_annee_id`, alors qu'aucune route ne le porte plus : laissé tel quel pour une future route (le test des routes attend un ensemble vide).

### Repéré pendant la phase 2c
- **Corrigé (push 2)** : Suivi Clôture et Juridique insèraient le texte des cellules comme du HTML (faille : un texte contenant du code s'exécutait chez les collègues, vérifié dans Chromium). Tous les formatteurs Tabulator renvoient désormais un élément rempli par `textContent`.
- **Corrigé (push 2)**, puis **supprimé en 4.3b** (pages IS, CFE, CVAE au nouveau thème) : `seuil_style` (`dossiers/templatetags/dossiers_tags.py`) renvoyait via `mark_safe` un montant N-1/N-2 non numérique (champs texte `is_n_1`, `is_n_2`, `cfe_n_1`, `cvae_n_1`) : même faille, pages de gestion IS, CFE, CVAE. Désormais `format_html` / `conditional_escape` ; montants numériques et icône de seuil inchangés (test des sorties exactes).
- **Même risque ailleurs, non corrigé** (inventaire du 03/12/2026) :
  - Notes (`ClientNote`, `UserNote`) : `note.contenu|safe` dans 6 templates. Chaque note n'est visible que par son auteur : risque limité à lui-même. Nettoyage en phase 4, comme bonne pratique (voir ci-dessus).
  - `dashboard/dashboard.html` : `graph1|safe`, `graph2|safe`, `calendar|safe`, code mort. Suppression en phase 4.
  - `base.html` et `archives_clients.html` : la popup client insère par `innerHTML` une page rendue par Django (déjà échappée) : pas de risque tant que cette page échappe ses données.
  - Sans risque : `tbody.innerHTML = ""` (pages de gestion), lecture de `quill.root.innerHTML`, ligne modèle des véhicules TVS (`insertAdjacentHTML` d'une ligne vide), formulaire vide et texte fixe en facturation sociale.
- `ClientArchiveMiddleware` ne voit pas les paramètres hors de l'adresse (ex. `client_annee_id` de `tva_clients_module_supprimer`, corps JSON) : chaque vue concernée doit faire sa propre vérification.

### Repéré pendant la phase 2b
- `base.css` : `.table a { color: #000 !important }` met en noir tous les liens des tableaux, boutons compris. En attendant la phase 3, les boutons concernés ont `text-black`.
- Les deux affichages « None » (N-1 en gestion, commentaire du suivi comptable) sont corrigés (push B). Un « None » déjà **enregistré** comme texte dans un commentaire reste affiché : à effacer à la main.
- La colonne « N° client » des pages de gestion affiche « None » pour un client sans numéro (non corrigé).
- Routes en double gardées telles quelles : `suivi_comptable` a deux chemins, `clients/ajouter/` est déclaré deux fois.
- Les lignes vides créées par l'ancien fonctionnement restent en base (statut gris « — » dans les pages de gestion).

### Repéré pendant la phase 2a
- `tva_franchise` et `tva_exoneres` : aucune page n'y mène. **Supprimées en 4.2c.**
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
