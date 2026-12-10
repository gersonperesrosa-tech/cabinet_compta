# CLAUDE.md : Gestion Expertea

Réponds toujours en français. Ce fichier donne le contexte du projet à chaque nouvelle conversation. Mets à jour le **Journal des décisions** (en bas) dès qu'une décision est prise.

Une **refonte** est en cours (nettoyage du code puis nouveau thème). Plan et décisions : `docs/refonte.md`. Ce qui a été fait à chaque session : `docs/journal-de-bord.md`.

**Langue** : interface, messages et documentation en français. Le code reste en français comme l'existant. **On ne renomme ni les modèles ni les champs.**

## Le logiciel

Gestion Expertea est le logiciel interne du cabinet d'expertise comptable **Expertea Provence**. C'est le premier logiciel de Gerson, construit avec plusieurs IA gratuites. Il est **en production depuis avril/mai 2026** et contient des données réelles qui ne doivent jamais être perdues.

Modules : gestion des clients, suivi comptable, suivi fiscal (TVA, IS, CFE, CVAE, TVS, DES/DEB, dividendes, DP, URSSAF), suivi social (paie, facturation sociale), clôture et juridique, plus des outils internes (notes, todo, notifications e-mail, journal d'audit).

Trois types de connexion (redirection dans `CustomLoginView`, `dossiers/views/comptes.py`) :
- **Personnel du cabinet** (`is_staff` / superuser) : accès à tout le logiciel.
- **Partenaires** (groupe Django « Partenaire ») : voient les clients qui ont de la paie et récupèrent les variables de paie (`paie/views_partenaire.py`, `base_partenaire.html`).
- **Clients** (groupe « Client ») : clients avec salariés, ils transmettent leurs variables de paie (`paie/views_client.py`, `base_paie_client.html`).

## Stack et structure

- Python, **Django 6.0**, PostgreSQL (psycopg2), gunicorn, whitenoise, dj-database-url, python-dotenv, django-widget-tweaks. Front : templates Django + JS natif ; nouveau thème maison (`docs/theme.md`, règle 11), Bootstrap seulement dans les pages pas encore migrées.
- Fichiers statiques : dans `dossiers/static/` (et `static/` de chaque app). Le `.gitignore` n'ignore que `/static/` à la racine (sortie de `collectstatic`). **Tout fichier statique d'une app doit apparaître dans `git status` avant le commit.**
- Langue `fr`, fuseau `Europe/Paris`.
- Apps :
  - `cabinet_compta/` : settings, urls racine, context processors (rôle utilisateur, dernière année de clôture).
  - `dossiers/` : le cœur (`views/` et `models/`, un fichier par domaine). Clients, comptable, fiscal, notes, todo, notifications, audit. Contient `base.html` (menu principal) et les CSS `static/css/base.css` et `dashboard.css`.
  - `paie/` : salariés, mois de paie, variables, vues séparées cabinet / client / partenaire.
  - `facturation_sociale/` : prestations sociales, prestataires, tarifs (montants figés en « snapshot » à la saisie).
  - `cloture/` : années de clôture, tableaux **Suivi Clôture**, **Juridique** et **ECF** (même moteur et même page, modèles `ClotureExperimentale*`). Les 7 anciens modules par client (Révision, Plaquettes/Liasse, CA12, IS/CI, Déclarations, Mission, ancien Juridique) sont supprimés, tables comprises (migration `cloture/0015`).
  - `administration/` : utilisateurs, groupes, logs e-mail (`/admin-panel/`).
- Templates globaux dans `templates/` (login, e-mails, reset de mot de passe).
- Middlewares maison : `ClientArchiveMiddleware` (bloque l'accès aux clients archivés) et `AuditMiddleware`.

## Déploiement

- **Un `git push` sur `main` met en production.** Le workflow `.github/workflows/deploy.yml` se connecte en SSH au serveur du prestataire et lance `/var/www/deploy_cabinet_compta.sh` (script côté serveur, non visible dans le dépôt). Gerson n'a accès qu'au dépôt GitHub.
- Il faut considérer que le script du serveur lance `migrate` (c'était le cas de l'ancien hébergement Render) : **toute migration poussée s'applique à la base de production**.
- Variables d'environnement : `DATABASE_URL`, `SECRET_KEY`, `DEBUG`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (fichier `.env` en local, jamais commité).

## Lancer en local

- Sans `DATABASE_URL`, Django n'a **aucune base** et ne démarre pas.
- Un fichier `db_local.sqlite3` existe, mais `DATABASE_URL=sqlite:///db_local.sqlite3` **échoue** car `settings.py` force `ssl_require=True` (option SSL refusée par SQLite). Les tests (`python manage.py test <app>`) ont le même problème.
- Pour travailler en local, il faut soit une base PostgreSQL locale dans `.env`, soit rendre `ssl_require` conditionnel (ex. uniquement si l'URL est PostgreSQL). Ce changement de settings touche la prod : **en discuter avec Gerson avant**.
- Ne jamais pointer `DATABASE_URL` locale vers la base de production.
- **Sur le PC de Gerson**, `cabinet_compta/settings_local.py` (SQLite, non commité) règle le problème. Partout où ce fichier parle de `python manage.py test` ou `makemigrations`, utiliser :
  - `venv\Scripts\python.exe manage.py test --settings=cabinet_compta.settings_local`
  - `venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=cabinet_compta.settings_local`

## Règles impératives

1. **Les données de production ne doivent jamais être perdues** (règle absolue n°1). Aucune suppression de données, aucun script qui modifie des lignes existantes sans accord explicite.
   - **Toute migration est signalée en tête du résumé final** : nom du fichier et ce qu'elle fait.
   - **Interdit sans l'accord explicite de Gerson, écrit dans la conversation** : `RemoveModel`, `RemoveField`, `DeleteModel`, renommage de champ, de modèle ou de table, changement de type ou de nullabilité sur un champ contenant des données, `RunPython` qui modifie ou supprime des données.
   - **Une migration RunPython n'importe jamais de code applicatif : elle contient sa propre copie figée de ce dont elle a besoin.**
   - **Le push déclenche `migrate` en production : une migration poussée est une migration exécutée.** Montrer le fichier de migration avant de continuer, et rappeler à Gerson de **sauvegarder la base de prod avant de pousser**.
2. **Discuter avant de coder.** Gerson aime parler du sujet d'abord. Pour un changement non trivial, propose un plan (mode plan) et attends sa validation.
3. **Accès** : le contrôle passe par `cabinet_compta/acces.py` (fermé par défaut). Toute nouvelle URL ouverte aux clients ou aux partenaires doit y être ajoutée, **avec un test**.
4. **Git** : tu peux faire le commit. **Tu ne pousses jamais.** Jamais de réécriture d'historique ni de `push --force` sur `main` (le serveur du prestataire se met à jour par git et Gerson n'y a pas accès).
5. Les suppressions dans l'interface se font en **POST + CSRF + confirmation**, jamais via un lien GET.
6. Pas de nouveau CSS global. Si besoin, un bloc `<style>` local au template avec des classes préfixées (ex. `fs-` pour la facturation sociale).
7. **Éviter les modales et les éléments superposés** (voir z-index plus bas). Préférer un panneau qui s'ouvre sous la ligne, et l'attribut HTML `title` pour les infobulles.
8. Ne travailler que sur l'app concernée par la demande, sauf accord.
9. **`settings.py`** : aucune modification concernant les fichiers statiques, `ALLOWED_HOSTS` ou la base de données sans la proposer d'abord.
10. Ne jamais ajouter de paquet à requirements.txt sans l'accord de Gerson : on ne sait pas si le serveur l'installe au déploiement.
11. **Thème unique.** Toute page migrée étend `templates/layout/app.html` et n'utilise **que** `docs/theme.md` et `theme.css` (`dossiers/static/css/theme.css`).
   - **Interdits** dans une page migrée (et ses includes) : couleurs en dur, `style="…"` (sauf une variable CSS dynamique, ex. `style="--pct: 62%"`), blocs `<style>`, styles propres à une page, Bootstrap (classes et fichiers). Un test les cherche : `cabinet_compta/test_theme.py`.
   - Un nouvel élément devient **d'abord un composant commun** : ajouté dans `theme.css` **et** décrit dans `docs/theme.md`.
   - Menu : une seule définition, `cabinet_compta/menu.py` (droits lus dans `acces.py`). Icônes : `{% icone "nom" %}` (`dossiers/templatetags/theme.py`), jamais d'emoji ni de bibliothèque d'icônes.
   - Vocabulaire des statuts, partout et exactement : **À faire / En cours / Terminé** (plus de « Non commencé » ; le statut « Blanc » s'affiche « À faire »).
   - Le lien de retour mène toujours à la **page parente nommée** (« Retour au suivi comptable »), jamais à l'historique du navigateur (`layout/retour.html`).
   - Là où il apparaît, le **statut du suivi comptable est la 1re colonne** du tableau, avec les icônes de statut.
   - Affichage correct à **100 % de zoom** (Chrome, écran de bureau de 1366 px de large et plus) : c'est ainsi que Gerson vérifie.
   - Les pages pas encore migrées gardent `base.html` et Bootstrap jusqu'à leur tour en phase 4.

## Problèmes connus (pour la refonte)

- Code décousu, fait avec plusieurs IA : **beaucoup de doublons** et de code obsolète.
- Dossier `staticfiles/` commité alors que `STATIC_ROOT` pointe vers `static/` (ignoré par git).
- **CSS énorme et conflictuel** (`base.css` ≈ 1 400 lignes, `dashboard.css`) : certaines pages s'affichent mal.
- **z-index de 9999 à 99999 un peu partout** : les modales, dropdowns et tooltips se chevauchent ou passent dessous. D'où la règle 7.
- **Anciens mots de passe dans `AuditLog`** : masqués par la migration `dossiers/0027` (phase 1). Après la mise en production, la page « État des données » doit en afficher 0. Les anciennes sauvegardes de la base les contiennent encore en clair.
- **`data/clients.csv`** (noms de clients) n'est plus suivi par git depuis la phase 1, mais reste dans l'historique.
- **`Client.user` est toujours en `on_delete=CASCADE`** (comme notes, todo) : seul le blocage de `cabinet_compta/suppression_utilisateur.py` empêche la perte du dossier client quand on supprime un compte. Ne pas le retirer tant que les `on_delete` ne sont pas revus (migration à décider avec Gerson).
- **Facturation sociale, coût standard à 0** : la migration `0002` (30/09/2026) a créé `cout_prestataire_standard_snapshot` avec la valeur 0 pour les lignes déjà existantes. En mode standard, `_appliquer_ligne_groupee` remplace le coût enregistré par ce snapshot : réenregistrer un ancien mois via la Saisie remet ces coûts à 0. L'écran de Saisie affiche un avertissement ⚠ sur ces lignes. Correction à décider avec Gerson (modification de données = accord explicite).

## Façon de travailler de Gerson

- Il code dans VS Code avec Claude Code.
- Avancer **phase par phase** selon `docs/refonte.md`, avec un plan court proposé avant chaque phase.
- **Toute nouvelle phase commence par mettre main à jour depuis origin.**
- Lancer les tests après chaque modification. `makemigrations --check` doit rester propre, sauf migration annoncée.
- **Fin de chaque session** : mettre à jour `docs/journal-de-bord.md`, faire le commit (message clair en français), puis donner les commandes de push, **chacune sur une seule ligne**. Gerson fait le `git push`.
- Résumés courts, en français, sans jargon inutile, qui finissent par les commandes git push.
- Il teste lui-même dans le navigateur : donne-lui la liste de ce qu'il doit vérifier à la main.

---

## Journal des décisions

Format : `AAAA-MM-JJ · sujet` puis la décision et ses règles. Ajouter les nouvelles entrées en haut.

### 2026-12-10 · Refonte phase 4.5c : icône propre au statut du suivi comptable
- **Deux statuts, deux dessins.** Statut du SUIVI COMPTABLE = document au coin plié, 3 lignes, **sans coche** (`.suivi-doc`) ; statut de la CLÔTURE (Suivi Clôture, Juridique, ECF) = rond `.status`, inchangé. Ne jamais remettre `.status` pour le suivi comptable ni modifier `.status` pour lui.
- **Un seul dessin** : `{% icone_suivi %}` (`DOCUMENT_SUIVI`, `dossiers/templatetags/theme.py`), SVG `aria-hidden="true" focusable="false"`, sans couleur ; couleurs par la classe d'état du parent (`theme.css` § 8, variables du thème). Nom accessible et `title` sur le parent. En cours : lignes foncées `--wait-text` (décision de Gerson).
- Mêmes classes d'état (`is-todo`, `is-doing`, `is-done`) : `cellule.js` ne change que la classe, le dessin suit. Dans une page : `composants/statut_suivi.html`.
- Cellule centrée à zone `.cell-content` (`td.cell-centre`) : contenu centré (colonne Statut du Suivi comptable).

### 2026-12-10 · Refonte phase 4.5b : clients archivés à part, statut cliquable (phase 4.5 terminée)
- **Clients archivés = second tableau replié** sous le principal, même carte : composant commun `gestion/_archives.html` (clôture : seconde instance Tabulator, même code `creerTableau`). Absent sans archivé. **Mêmes colonnes par le même gabarit** : chaque page a son en-tête et sa ligne en gabarits (`_entete.html`, `_ligne.html`), jamais de copie. Lignes séparées par `separer_archives` (`gestion_periodes.py`). Grisé, sans badge, nom non cliquable, lecture seule sauf clôture (`visible_en_cloture`).
- Filtre par nom commun ; titre « Clients archivés (2 sur 5) » **dès qu'un filtre est saisi, ouvert ou replié** (décision de Gerson). Tri séparé. Cartes, « Masquer… », indicateurs, défilement : principal seulement ; « Masquer… » ne vise plus les archivés. Franchise et exonérés : le titre des cartes compte **les actifs seulement** (décision de Gerson).
- Clôture : la palette agit sur le tableau où l'on a cliqué en dernier ; l'autre cache sa sélection (`.tab-inactif`) — Tabulator garde toujours une plage, on ne la retire pas.
- **Statut du suivi comptable cliquable** : un seul composant, `composants/statut_suivi.html` avec `client=` ; statut par `statuts_colonne` (`dossiers/statut_suivi.py`), **seule règle de « sans suivi comptable »** (`module_saisie` décoché → cellule vide, **avant** la règle d'archivage). Actif → lien `?client=<id>` ; archivé → sans lien. Suivi comptable `?client=` : ligne `data-signaler` (filtre vidé, carte « Tous », défilement, `.ligne-signalee`).
- Tableau de bord, hub client et `Client.module_cloture` : hors de la phase.

### 2026-12-08 · Refonte phase 4.5a : Clôture (Suivi Clôture, Juridique, ECF, années)
- Migration `cloture/0016` (accord de Gerson) : listes de choix seulement (`ecf` ; `non_commence` affiché « À faire »). Aucune donnée touchée.
- **Trois tableaux, un moteur, une page** : `TABLEAUX` (`cloture/views.py`) décrit titre, adresse, colonnes d'identité, colonnes de suivi (clé, en-tête, survol) et inscription ; page `cloture/suivi.html` + `static/js/suivi_cloture.js`. Un tableau de plus = une entrée.
- **Inscription Juridique / ECF = une ligne existe**, même code pour les deux ; jamais sans clôture ; retirer un client de l'année supprime ses lignes Juridique et ECF. Seuls les clients de `cloture.clients` sont affichés.
- **Tabulator** : composant commun « Tableau Tabulator » (`docs/theme.md` § 5), hébergé dans `static/vendor/tabulator/`, jamais de CDN ; seulement là où il faut une sélection de plage et le copier-coller. Infobulles par `title`, jamais la bulle de Tabulator. Collage : jamais dans une colonne d'identité, cases refusées signalées.
- `filtres.js` ne vise qu'un `<table>` ; case dépendante `data-coche-si`. Régime TVA d'un client : `dossiers/regime_tva.py`, une seule règle.
- Adresses : `/cloture/suivi/` (ancienne en 301), `/cloture/suivi-ecf/` ; l'adresse de sauvegarde des cellules ne change jamais.

### 2026-12-08 · Refonte phase 4.4 : Suivi comptable, page unique modifiable
- **Une seule page, plus de fiche** (`liste_suivi_comptable`, `suivi/liste.html`) ; anciennes adresses de la fiche en 301. Données du **dernier suivi** du client, sans sélecteur d'année ; la ligne n'est créée (année en cours) qu'au premier enregistrement qui change une valeur.
- **« Le dernier suivi » = une seule règle** : `derniers_suivis` / `dernier_suivi` (`dossiers/statut_suivi.py`). Le statut et le CA actuel se lisent toujours sur le dernier suivi, quelle que soit l'année de la page (TVA, fiscalité, Franchise et exonérés, hub, tableau de bord).
- Point d'entrée `suivi_cellule` (`CELLULES_SUIVI`). Nouveaux types de cellule : **`Mois`** (enregistré « MM/AAAA », anciennes valeurs affichées telles quelles), **`Case`** (un clic enregistre) ; option **`Montant(centimes=True)`** (centimes enregistrés, affichage en euros entiers) : la règle des euros entiers de la TVA et de la fiscalité ne change pas. « Saisi par » n'est jamais rempli automatiquement.
- **Cartes-filtres = composant commun** (`filtres.js`, `data-filtre-carte`), nombres par une seule fonction pour la page et la réponse ; à reprendre pour le Suivi Clôture. Tri : sorte `mois`.
- Statut modifiable : palette des 3 icônes, qui déborde sur le N° le temps du choix (`z-index: 2`, jamais plus).

### 2026-12-08 · Refonte phase 4.3d : finitions de la phase 4.3 (phase 4.3 terminée)
- **Dossier permanent** : section Clients du menu, sous Archives (ce n'est pas un module fiscal).
- **Tri des colonnes = composant commun** `tri.js` + `gestion/_tri.html` (`th[data-tri-type]`, cases `data-tri`). Une seule règle de valeur de tri : `valeur_tri` (`gestion_periodes.py`), recopiée dans `tri.js`. Simple clic (le double-clic reste à la saisie) ; **texte libre après les nombres et cases vides en dernier, dans les deux sens** (décision de Gerson) ; rien de mémorisé. Le statut du suivi comptable n'est jamais triable. Toute nouvelle page de gestion : `ajouter_tri` sur ses cellules et `tri` sur ses en-têtes.
- **« Masquer les déclarations traitées »** : `bouton_masquer_traitees` sur l'index des indicateurs de la page (jamais une autre règle de période) ; Télétransmis, Accepté, Non concerné + archivés. Gabarit commun `gestion/_masquer.html` (CFE comprise).
- **Défilement automatique** : `periode_defilement` → `th[data-defiler]` ; le tableau défile, jamais la page.
- `cellule.js` émet `cellule:enregistree` après un enregistrement réussi : les autres composants s'y abonnent, `cellule.js` reste sans règle métier.

### 2026-12-07 · Refonte phase 4.3c : TVS, DES/DEB, Dividendes (phase 4.3 terminée)
- **Pas d'indicateurs** sur ces 3 pages : `periode_indicateur=None` dans `GESTIONS_FISCALES`.
- **Cellule Date** (`Date`, `dossiers/cellule.py`) : jj/mm/aaaa, j/m/aaaa, jj/mm/aa → 20aa, vide permis. À réutiliser pour toute date saisie dans un tableau.
- **Détail sous la ligne** = composant commun `.ligne-detail` + `data-deplier` (`filtres.js`), jamais de modale. Ses cellules passent par le point d'entrée de la page avec `sous_ligne` ; une ligne de détail n'est **jamais recréée** par une saisie (`creer=False`) : elle se crée et se supprime par ses boutons (POST, confirmation `data-confirmer`, audit).
- **Total TVS saisi à la main** (décision de Gerson), pas calculé. N‑1 de la TVS = total TVS de N‑1, sans seuil.
- Dividendes : montant 0 = vide ; colonne Commentaire gardée (`commentaires`, 500 caractères).
- Champs plus affichés, à supprimer en phase 5 : `soumis_tvs_n`, `TVSVehicule.statut_tvs`, `statut_dividendes`.
- Plus aucun lien du menu ne porte l'année fiscale : les pages fiscales choisissent leur année (`?annee=`).

### 2026-12-07 · Refonte phase 4.3b : IS, CFE, CVAE
- **Montants enregistrés en texte = `MontantTexte`** (`dossiers/cellule.py`) : jamais de conversion ni de migration. Nombre ou calcul « + / − » = compté (euros entiers, 0,50 vers le haut) ; autre texte = affiché tel quel en gris italique, non compté. À réutiliser pour la TVS.
- **Total calculé, jamais enregistré** (`total_declaration`, aussi pour le hub client). `total_is`, `total_cfe`, `total_cvae` ne sont plus ni lus ni écrits : suppression en phase 5.
- **N‑1 / N‑2** : valeur saisie si non vide (« 0 » et texte compris), sinon total de l'année concernée en gris. Ouvrir la page n'écrit rien.
- **Seuil** : lu dans `SeuilFiscal` (code `N_1`), jamais en dur ; au-dessus → gras 800 + triangle d'alerte (icône `alerte`, `gestion/_seuil.html`, composant commun). Pas de seuil en base → rien.
- Colonnes hors périodes de la fiscalité : `ColonneEnPlus` dans `GESTIONS_FISCALES`, pas de code propre à une page. Commentaire IS et CFE : 500 caractères à la saisie, jamais tronqué à l'affichage.
- Bouton « Masquer… » : composant commun de `filtres.js` (`data-masquer-lignes`), règle relue au clic ou au changement de filtre.
- **Colonne Total = `.col-total`** (en-tête et cellules) : fond `--neutral-soft`, montant 700 marine, jamais de vert (réservé aux états). Pour toute colonne Total, y compris la CA12.

### 2026-12-07 · Refonte phase 4.3a : URSSAF mensuelle et trimestrielle
- Phase 4.3 : **simplifier, pas révolutionner** : mêmes informations, nouveau thème, saisie dans le tableau, pages de saisie supprimées.
- **Pages de gestion par périodes = une construction commune** à la TVA et à la fiscalité : `dossiers/gestion_periodes.py` + gabarits `gestion/_cellule.html`, `_indicateurs.html`, `_legende.html`, `_palette.html`. Ne pas recopier ces morceaux dans une page.
- **Fiscalité : un seul point d'entrée, `fiscal_cellule`.** Une ligne = un `ClientModuleFiscal` ; chaque module décrit une fois dans `GESTIONS_FISCALES` (`dossiers/views/fiscal_gestion.py`). Un module de plus = une entrée, pas une nouvelle vue.
- Pages fiscales : année en `?annee=<id AnneeFiscale>` ; sans paramètre, l'année en cours, sinon la dernière. Liens du menu sans année (comme la TVA).
- URSSAF : pas de Resp., pas d'initiales, pas d'échéance, pas de bouton de validation ; indicateurs sur la dernière période échue. Anciennes adresses en 301.
- **Tri par nom sans accents** (`cle_alphabetique`) pour les nouvelles pages. La TVA garde son tri actuel tant que Gerson n'a pas décidé.

### 2026-12-04 · Refonte phase 4.2c : Franchise et exonérés, TVA terminée
- **Une seule page** « Franchise et exonérés » (`tva_gestion_fr_exo`), purement informative. `tva/gestion/fr/` et `exo/` redirigent (301, `?annee=` gardé).
- **Des pages purement informatives proches peuvent être regroupées sur une seule page.**
- CA actuel : arrondi à l'euro **à l'affichage seulement** (0,50 vers le haut, `ROUND_HALF_UP`), base inchangée.
- Composants communs ajoutés : `.grid-cartes`, `.col-souple` ; un champ de filtre peut viser plusieurs tableaux.
- Suite : **4.3 Fiscal et URSSAF**.

### 2026-12-04 · Refonte phase 4.2b : TVA CA3T et CA12, gabarit commun
- Migration `dossiers/0031` (accord de Gerson) : 7 `AddField` d'initiales sur `TVADeclaration` (`user_t1` à `user_t4`, `user_acompte_1`, `user_acompte_2`, `user_solde`). Aucune donnée modifiée.
- **CA3M, CA3T, CA12 = une seule construction et un seul gabarit** : régime décrit dans `REGIMES_TVA` (`dossiers/views/tva_gestion.py`), page par `_page_gestion`, affichage `tva/gestion/gestion.html` + `_cellule.html`. Ne jamais recopier une page de régime : ajouter une entrée. La CA3M est rendue à l'identique (HTML et capture comparés).
- **Indicateurs** : « période échue » pour CA3M (dernier mois) et CA3T (dernier trimestre) ; « prochaine échéance, mois en cours compris » pour la CA12 (`prochaine_echeance_ca12`).
- **CA12** : TVA N‑1 = valeur enregistrée, sinon total CA12 (CA12 uniquement) de l'année précédente, en gris ; **un 0 enregistré vaut « pas de valeur »** (anciennes saisies) ; ouvrir la page n'enregistre jamais le calcul ; conflit contrôlé sur la valeur enregistrée. Total = acompte 1 + acompte 2 + solde, lecture seule. Commentaire : 500 caractères à la saisie, un ancien plus long reste lisible et remplaçable. Libellé « Si >1000€ » → « Commentaire ».
- Composant cellule : **valeurs dépendantes** (`enregistrer(..., dependants=…)`, `data-cell-dependant`), **montant avec valeur calculée** (`Montant(zero_vide=True)`, `data-cell-calcul`, `.cell-calcule`), colonnes à largeur imposée `.col-largeur`.
- Pages de détail `tva_saisie_ca3t` / `tva_saisie_ca12` supprimées : plus aucune page de détail TVA. Plus aucune route ne porte `tva_client_annee_id` (le middleware le reconnaît toujours) ; test « client archivé toujours bloqué » déplacé sur `tva_historique_client`.
- Suite : 4.2c Franchise + Exonérés.

### 2026-12-04 · Refonte phase 4.2a : TVA CA3M terminée, point d'entrée commun
- **Cellule texte** dans le composant commun (`cellule.js` + `cellule.py`) : même comportement que le montant (double-clic, Entrée, Échap, Tab, clic ailleurs = enregistrer, conflit, audit). Options par champ : longueur, majuscules, caractères permis, vide permis. Pas d'initiales.
- Types de cellule = **descriptions** `Montant`, `Statut`, `Texte` (`dossiers/cellule.py`). Une page déclare ses colonnes `{colonne: (libellé, {champ: description})}` ; tout ce qui n'est pas déclaré est refusé.
- **TVA : un seul point d'entrée, `tva_cellule`.** Régime lu dans le module de l'inscription ; colonnes par régime dans `CELLULES_TVA` (`dossiers/views/tva_gestion.py`). CA3T et CA12 s'y ajoutent en 4.2b, sans nouvelle vue.
- Responsable CA3M : 0 à 2 lettres, majuscules, vide permis. Champ en base inchangé (3 caractères), aucune migration.
- **Pas de page de détail quand tout tient dans le tableau. Le nom du client mène à la fiche client ; client archivé : nom non cliquable.** Page de détail CA3M supprimée. Les liens vers une page de gestion TVA passent l'**id de `TVAAnnee`** dans `?annee=`, jamais l'année en chiffres.
- Nouvel ordre : 4.2b CA3T + CA12, 4.2c Franchise + Exonérés, 4.3 Fiscal et URSSAF, 4.4 Suivi comptable.

### 2026-12-04 · Refonte phase 4.1c : largeur et tableaux
- **Deux largeurs** : listes et gestion sans largeur maximale ; formulaires seuls bornés à 1180 px, par le bloc `largeur` = `is-form`.
- Tableaux : 12,5 px, lignes de 34 px ; **seul le nom du client est appuyé** (600), initiales en italique. Valeurs dans les variables `--table-*` de `theme.css`, à ajuster là seulement.

### 2026-12-03 · Refonte phase 4.1b : page CA3M et cellule modifiable
- **Cellule modifiable** = un seul composant : `dossiers/static/js/cellule.js` (aucune règle métier, attributs `data-`) + `dossiers/cellule.py` (`enregistrer_cellule`) + un point d'entrée par page qui vérifie ce qui lui est propre. Mode d'emploi : `docs/theme.md` § 6. Une page de gestion à montants n'écrit pas son propre JS de saisie.
- **Conflit sans champ de version** : la page renvoie la valeur qu'elle affichait (« avant ») ; si la base a changé, refus 409 sans écraser. Seule la cellule modifiée est écrite (`update_fields`).
- **Montants de la TVA et de la fiscalité : euros entiers.** Les centimes sont refusés, jamais arrondis.
- Initiales enregistrées automatiquement : `initiales(user)` (comme la barre du haut).
- Statuts de TVA : codes en base inchangés ; affichage par `dossiers/tva_statuts.py`. BLANC, NONE et toute valeur inconnue = « À faire ».
- Indicateurs TVA : clients archivés exclus ; mois de référence = dernier mois échu.
- Chaque point d'entrée de cellule est une action : à ajouter à `cabinet_compta/test_actions_post.py`.

### 2026-12-03 · Refonte phase 4.1a : statut du suivi comptable mensuel
- Migration `dossiers/0030` (accord de Gerson) : `SuiviComptable.statut` (a_faire / en_cours / termine) et `statut_mois`. Les cases `saisie_en_cours` / `saisie_terminee` restent en base, **plus lues ni écrites** ; suppression plus tard, après vérification et accord.
- **Le statut ne vaut que pour le mois où il a été posé** : un statut posé un mois précédent s'affiche « À faire », quelle que soit l'année du suivi (en janvier, on continue parfois l'année précédente). Règle appliquée à la lecture, sans tâche programmée ni bouton.
- **Une seule règle** : `dossiers/statut_suivi.py` (`statut_suivi_comptable`, `statuts_suivi_comptable` en une requête, `compter_statuts`, `nouveau_statut`). Jamais de lecture directe de `statut` dans une page ; filtres `suivi_tags` et composant `templates/composants/statut_suivi.html`.
- Fiche : le statut est reposé pour le mois en cours seulement s'il diffère du statut **affiché**.
- « Réinitialiser le suivi comptable » supprimé (vue, route, boutons CA3M/CA3T/CA12).
- Phase 4.1 en deux push : 4.1a (ce statut), 4.1b (page CA3M et cellule modifiable). Montants TVA et fiscalité : **euros entiers**.

### 2026-12-03 · Refonte phase 3 : base du thème
- Référence : `docs/theme.md`. Tout passe par `dossiers/static/css/theme.css` (couleurs uniquement dans `:root`) et le layout `templates/layout/app.html`. Règle 11 « Thème unique ».
- Menu : une seule définition, `cabinet_compta/menu.py` (cabinet, client, partenaire). Un lien n'apparaît que si `acces.peut_ouvrir` l'autorise ; une nouvelle page du menu = une entrée `Lien`, avec les pages filles dans `actif_aussi`. Les pages qui vont ensemble forment un `Groupe` (sous-menu dépliable, une icône par groupe) ; une section de deux pages n'a pas besoin de groupe.
- `.gitignore` : seul `/static/` (racine) est ignoré. `table-sort.js` (chargé par `base.html`, jamais commité, donc jamais en production) et `table_filters.js` (inutilisé) sont supprimés, ainsi que la ligne qui chargeait `table-sort.js`.
- Dans le nouveau layout, la déconnexion se fait en POST (les anciennes pages gardent leur lien).
- Planche `/admin-panel/theme/` : superutilisateur uniquement ; à compléter à chaque nouveau composant.
- Plan de la phase 4 dans `docs/refonte.md` : une page ou un groupe de pages par push, TVA CA3M en pilote.

### 2026-12-03 · Refonte phase 2c, push 3 : anciens modèles de clôture supprimés
- Migration `cloture/0015` (accord de Gerson, irréversible) : uniquement des `DeleteModel` pour les 7 anciens modules, avec leurs données. Restent `ClotureAnnee`, `ClotureExperimentaleLigne`, `ClotureExperimentaleCellule`.
- Comme en 2a : le code d'abord (push 2), la migration ensuite (push 3).

### 2026-12-03 · Sécurité : jamais de texte saisi inséré comme HTML
- Un texte saisi s'affiche toujours comme du texte : pas de `|safe`, `mark_safe` ni `innerHTML` sur une donnée saisie.
- Tabulator (Suivi Clôture, Juridique) : un formatteur ne renvoie **jamais une chaîne** (Tabulator l'insère comme HTML), mais un élément rempli par `textContent` (`texteSeul`). Test : `test_texte_saisi_jamais_interprete_comme_html`.
- `seuil_style` corrigé aussi (`format_html` / `conditional_escape`). Notes : toutes personnelles ; seuls les commentaires de la fiche client et du suivi comptable sont partagés (texte échappé, jamais de `|safe`). Nettoyage du HTML de l'éditeur = bonne pratique de la phase 4 (voir `docs/refonte.md`). Code mort du tableau de bord supprimé en phase 4.
- Nouvelle règle n°10 : aucun paquet ajouté à `requirements.txt` sans l'accord de Gerson.

### 2026-12-03 · Refonte phase 2c, push 2 : anciens modules et middleware d'archivage
- Code des anciens modules de clôture supprimé (modèles gardés jusqu'à la migration du push 3). `/cloture/juridique/` redirige vers `suivi_juridique`.
- `ClientArchiveMiddleware` ne déduit le client que de `client_id` (Client), `tva_client_annee_id` (TVAClientAnnee) et `client_module_id` (ClientModuleFiscal), voir `CLIENT_PAR_PARAMETRE`. **Ces noms de paramètres ne désignent jamais autre chose.** Toute nouvelle route qui les utilise doit être ajoutée à `cabinet_compta/test_middleware_archive.py`. Un `module_id` ne désigne jamais un client.

### 2026-12-03 · Clients archivés et date d'archivage
- `Client.date_archivage` (migration `dossiers/0029`) : posée par `Client.save()` quand `archive` passe à vrai, vidée à la restauration. Jamais saisie (`editable=False`), affichée en lecture. Un `QuerySet.update(archive=...)` ne la met pas à jour : ne pas archiver par `update()`.
- Clients archivés avant le champ : date conventionnelle 03/12/2026.
- **Suivi Clôture et Juridique** : un client archivé reste visible jusqu'à l'année de son archivage incluse (`Client.visible_en_cloture`), grisé avec « Archivé », et **la saisie y reste autorisée** (exception à la lecture seule, vérifiée dans `sauvegarder_cellule_experimentale`). Partout ailleurs, un client archivé reste en lecture seule.

### 2026-12-03 · Refonte phase 2c, push 1 : Suivi Clôture et Juridique
- Le « tableau expérimental » s'appelle **Suivi Clôture** à l'écran. Les noms de modèles (`ClotureExperimentale*`), de tables et d'URL ne changent pas.
- **Un seul moteur pour deux tableaux** : champ `tableau` (« cloture » / « juridique ») sur `ClotureExperimentaleLigne`, migration `cloture/0014`. Colonnes de chaque tableau dans `TABLEAUX` (`cloture/views.py`). Un nouveau tableau du même genre = une entrée dans `TABLEAUX`, pas un nouveau moteur.
- **Inscrit au juridique = une ligne « juridique » existe**, créée par « Ajouter le juridique » (page d'une année). Le tableau Juridique n'affiche que ces lignes. Jamais de juridique sans clôture. Retirer le client de l'année supprime sa ligne Juridique, pas sa ligne Suivi Clôture.
- Ancien Juridique (`ModuleJuridique`) : 5 fiches non reprises (Gerson ressaisit). Plus lu ni créé ; table supprimée au push 3.
- La sauvegarde de cellule refuse un client archivé (le middleware ne lit pas le corps JSON). Remplacé le même jour : voir « Clients archivés et date d'archivage ».

### 2026-12-03 · Refonte phase 2b : découpage en packages
- Une nouvelle vue ou un nouveau modèle va dans le fichier de son domaine, **et doit être réexporté** dans le `__init__.py` du package.
- `dossiers/models/__init__.py` : l'ordre des imports compte (`Client` avant `notifications`, qui importe `paie.models`).
- Fonctions partagées entre vues de `dossiers` : `dossiers/views/commun.py`.
- URL sans namespace dans `dossiers/urls.py` ; l'ordre des routes compte.

### 2026-12-01 · Refonte phase 2b : actions en POST
- Toute action qui modifie la base est en `require_POST`, avec un formulaire. **Toute nouvelle action doit être ajoutée à `cabinet_compta/test_actions_post.py`.**
- **Ouvrir une page ne crée rien en base.** Saisie : `ligne_ou_brouillon` ; gestion : `declaration_vide` (`dossiers/brouillon.py`). Une page de gestion affiche tous les clients inscrits, même sans déclaration (`cabinet_compta/test_ouverture_sans_ecriture.py`).
- `ClientArchiveMiddleware` bloque tout POST sur un client archivé, sauf `restaurer_client`.
- Un client ne se supprime pas depuis l'interface : il s'archive (case « Archivé » de la fiche).
- Valider un mois déjà validé ne fait rien. Le journal des consultations et la déconnexion par lien restent en GET.
- **Clôture** : seuls le tableau expérimental (futur « Suivi Clôture ») et le Juridique restent. Le reste sera supprimé en phase 2c, voir `docs/refonte.md`. Ne pas découper `cloture/views.py`.

### 2026-12-01 · Refonte phase 2a : modèles vides
- Les 10 modèles vides (ancienne TVA, IS, ancienne clôture, Kanban) sont supprimés par la migration `dossiers/0028` (accord de Gerson, irréversible). Perte acceptée : 2 étiquettes Kanban. Détail dans `docs/refonte.md`.
- **Deux push** : d'abord le code qui n'utilise plus ces modèles, puis la migration. À refaire pour toute suppression de table : en un seul push, l'ancien code encore en mémoire plante entre `migrate` et le redémarrage.
- L'export de sauvegarde retire les permissions portant sur un modèle supprimé (fichier seulement, pas la base).
- `tva_ca3t_popup` et `tva_ca3t_save` supprimées : elles écrivaient dans le système actuel sur un simple GET.
- Phase 2b : commencer par lister les vues qui modifient la base sur un GET.

### 2026-12-01 · Refonte phase 1 : nettoyage sûr
- Migration `dossiers/0027` : masque les mots de passe et jetons CSRF des anciennes lignes `AuditLog` (accord de Gerson). Irréversible.
- Une migration `RunPython` garde sa propre copie figée du code ; le code applicatif a pour source `dossiers/audit_masquage.py`.
- Kanban : pages supprimées, modèles et données conservés jusqu'à la phase 5.
- Pages `/tva/ca3m/`, `/tva/ca3t/`, `/tva/ca12/` supprimées (elles plantaient en créant des lignes TVA).
- `data/clients.csv` et `periodicite.csv` retirés du dépôt. **L'historique n'est pas réécrit** : jamais de `push --force` sur `main`.
- « État des données » : lien dans le tableau de bord d'administration, plus dans le menu.

### 2026-11-30 · Refonte phase 0 : état des données et sauvegarde
- Page `/admin-panel/etat-donnees/` et export `expertea-sauvegarde-*.json.gz` : **superutilisateur uniquement**, vérifié dans la vue en plus du middleware. Export en POST, tracé dans `AuditLog`.
- Dans le fichier exporté, les mots de passe du journal d'audit sont **masqués** ; la base n'est pas modifiée.
- La page n'affiche que des nombres sur les mots de passe du journal, jamais de valeur ni de nom.
- La liste des apps exportées est dans `administration/etat_donnees.py` (`APPS_DU_PROJET`) : toute nouvelle app avec des modèles doit y être ajoutée.

### 2026-11-30 · Un utilisateur lié à des données ne se supprime pas
- `cabinet_compta/suppression_utilisateur.py` : la suppression est refusée dès qu'une donnée est liée au compte (fiche client, notes, kanban, todo, notifications lues, ancienne clôture, journal d'audit, historique `/admin/`). Le message invite à **désactiver** le compte. Seuls les groupes et permissions ne bloquent pas.
- Le journal d'audit bloque aussi, car la suppression ferait perdre « qui a fait quoi ». **Un compte déjà utilisé se désactive donc, il ne se supprime pas.**
- Vaut pour la page Utilisateurs, la fiche et l'action groupée de `/admin/` (`administration/admin.py`), et partout ailleurs grâce à un signal `pre_delete` (`cabinet_compta/signals.py`). En action groupée, un seul compte lié bloque toute la sélection.
- Les liens sont lus dans les modèles : un nouveau champ vers `User` est bloqué automatiquement, et un test demande de l'ajouter à `cabinet_compta/test_suppression_utilisateur.py`.
- Aucun `on_delete` changé, aucune migration.

### 2026-11-30 · Sécurité : tout est fermé par défaut
- `cabinet_compta/acces.py` (`AccesMiddleware`) contrôle toutes les URL. **Une nouvelle URL est réservée au cabinet** (`is_staff` ou superuser) tant que son nom n'est pas ajouté dans une des listes en haut du fichier : publiques, connectés, clients, partenaires. Toute page ouverte à un client doit aussi filtrer par `client=request.user.client`.
- Le middleware reste **après `MessageMiddleware` et avant `ClientArchiveMiddleware`**. `/admin/` garde son propre contrôle.
- Sans droit : retour à son propre accueil avec un message. Compte sans rôle : déconnecté. Toute personne du cabinet doit donc avoir le statut staff.
- Le groupe « Utilisateur » ne donne plus aucun accès particulier dans `paie/views_client.py`.
- Inscription `/dossiers/register/` supprimée. Seuils, e-mails de notification, suppression et activation de comptes : POST uniquement.
- Mots de passe et jeton CSRF masqués dans le journal d'audit.
- Tests : `cabinet_compta/tests.py` parcourt toutes les URL. En local : `python manage.py test --settings=cabinet_compta.settings_local`.
- Mise en production prévue en **un seul push** : `securite-acces` puis `separer-cloture-juridique`, à la demande de Gerson.

### 2026-11-27 · Facturation sociale réservée au personnel du cabinet
- Toute l'app exige un utilisateur connecté **et** `is_staff` ou `is_superuser` (décorateur `acces_cabinet`, `facturation_sociale/decorators.py`). Les groupes Client et Partenaire n'y ont pas accès.
- Toute nouvelle vue de l'app doit porter ce décorateur (un test parcourt `urls.py`).

### 2026-11-27 · Saisie unique en facturation sociale
- Pages « Nouvelle prestation » et « Modifier » supprimées ; leurs URL redirigent vers la Saisie. Suppression individuelle d'une prestation retirée (elle se fait dans la Saisie).
- **Client archivé** : Saisie accessible seulement s'il a déjà des prestations sur la période. Modification et suppression possibles, **aucune nouvelle ligne**.

### 2026-11-27 · Refonte des écrans de facturation sociale
- Une seule page de **Saisie** (« Prestations par client ») pour toutes les prestations d'un client sur un mois. Les pages « Nouvelle prestation » et « Modifier » redirigent vers elle (noms d'URL conservés, alias `saisie/`). Menu : Gestion · Saisie · Configurations.
- La page **Gestion** devient la liste de travail du mois : Total / Déjà facturé / Reste à facturer, filtre « seulement les clients avec un reste », lecture seule.
- Tarifs et coûts exceptionnels : affichés en texte avec une icône ⓘ et une infobulle via l'**attribut `title` natif** (pas de tooltip Bootstrap, pas de z-index).
- Modification du tarif, du coût et suppression d'une ligne dans un **panneau sous la ligne** (une deuxième `<tr>`), **pas de modale**.
- La **colonne Coût reste visible** dans le tableau de saisie.
- Aucune migration, aucun changement de modèle. Logique serveur et noms des champs du formset inchangés.
- Prompts : `prompts/refonte-facturation-sociale.md` (3 prompts à lancer dans l'ordre).

### 2026-11-27 · Champ « déjà facturée » sur les prestations sociales
- Ajout de `deja_facturee` (BooleanField, défaut False) sur `PrestationSociale`, migration `0003` qui ajoute seulement la colonne.
- Une prestation déjà facturée hors facturation mensuelle n'entre pas dans le « à facturer », mais reste comptée dans le coût et la marge.

### 2026-11-27 · Séparation de l'inscription Clôture et Juridique
- Tous les clients en clôture n'ont pas de juridique. **Un client ne peut jamais avoir de juridique sans clôture.**
- « Inscrit au juridique » = une fiche `ModuleJuridique` existe pour (clôture, client). **Aucun changement de base.**
- Aucune suppression automatique : les clients déjà inscrits gardent leur fiche Juridique. **Gerson retire lui-même les clients N/A.**
- Tout retrait (juridique seul, ou client entier) passe en POST avec confirmation. Le message signale si la fiche contient déjà des informations.
- Menu : « Modules de clôture » devient « Inscriptions clôture / juridique ».
- Prompt : `prompts/separer-cloture-juridique.md`.
