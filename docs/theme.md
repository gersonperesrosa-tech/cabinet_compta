# Thème Gestion Expertea — la référence unique

Ce document décrit le thème de Gestion Expertea Provence. Toute page, existante ou nouvelle, n'utilise que ce qui est décrit ici. Les valeurs sont définies **une seule fois**, dans `static/css/theme.css` (variables en `:root`, puis composants). Le fichier est rangé dans `dossiers/static/css/theme.css` et les polices dans `dossiers/static/fonts/` : `static/` à la racine est le dossier de `collectstatic`, ignoré par git. Une page qui a besoin d'un nouvel élément l'ajoute d'abord comme composant commun, dans `theme.css` et dans ce document.

Interdits dans les templates : les couleurs en dur, les `style="…"` (sauf une valeur réellement dynamique passée par une variable CSS, ex. `style="--pct: 62%"`), les blocs `<style>`, un style de carte, de bouton, de badge ou de titre propre à une page, une autre police. Bootstrap n'est pas utilisé par les pages au nouveau thème.

Le thème est conçu pour un affichage correct à **100 % de zoom** dans Chrome sur un écran de bureau (1366 px de large et plus).

Maquette de référence (Claude Design) : planche « Composants » et pages Suivi Clôture, Suivi comptable, Fiche du suivi comptable, TVA mensuelle (CA3M), Facturation sociale, Gestion de la paie.

---

## 1. Police

- **Manrope**, hébergée dans le projet (`static/fonts/`, fichiers woff2 latin et latin-ext, poids 400 à 800, licence OFL jointe). Jamais Google Fonts ni un autre serveur.
- `@font-face` avec `font-display: swap` ; le fichier latin est préchargé dans le layout.
- Pile : `"Manrope", system-ui, -apple-system, "Segoe UI", sans-serif` (variable `--font`).

| Élément | Taille | Graisse | Autre |
| --- | --- | --- | --- |
| Titre de page | 26 px | 800 | letter-spacing -0.02em, couleur `--marine` |
| Surtitre (au-dessus du titre) | 11 px | 700 | MAJUSCULES, letter-spacing .08em, `--muted` |
| Titre de carte | 16 px | 800 | |
| Texte courant | 13 px | 500 | |
| Tableaux : texte et montants | 12,5 px | 500 (pas de gras) | `--table-font-size`, `--table-weight` |
| Tableaux : nom du client | 12,5 px | 600 | seul texte appuyé de la ligne, `--table-name-weight` (classe `.strong`) |
| Tableaux : initiales | 11 px | 500, italique | `--muted`, `--table-ini-size` (classe `.cell-ini`) |
| Tableaux : en-têtes | 11 px | 700 | `--muted` |
| Libellé de champ | 12 px | 600 | `--muted` |
| Grand chiffre d'indicateur | 24 à 26 px | 800 | |
| Badge, étiquette | 10 à 11 px | 700 à 800 | |

Montants : `font-variant-numeric: tabular-nums` (classe `.num`) ; format français (`1 240,50 €`) ; toujours avec les centimes dans les totaux et les indicateurs. Exception : **TVA et fiscalité, euros entiers** (`1 000`).

## 2. Couleurs (variables CSS)

### Base

| Variable | Valeur | Usage |
| --- | --- | --- |
| `--marine` | `#013363` | couleur de l'interface : bouton principal, titres de page, élément actif, liens |
| `--marine-hover` | `#0A4A8A` | survol du bouton principal et des liens |
| `--marine-soft` | `#EAF0F8` | menu actif, sélection, bouton « doux », badge d'information, colonne du mois en cours (en-tête) |
| `--marine-ring` | `0 0 0 3px #EAF0F8` | anneau de focus et de carte-filtre active |
| `--text` | `#14213D` | texte principal |
| `--text-2` | `#3D4A5C` | texte secondaire de tableau, menu |
| `--muted` | `#6B778A` | libellés, en-têtes de tableau, surtitres |
| `--faint` | `#8A94A6` | texte grisé (client archivé), jamais un texte important |
| `--page` | `#F4F6F9` | fond de page |
| `--card` | `#FFFFFF` | cartes, tableaux, menu, barre du haut |
| `--head` | `#F8FAFC` | en-tête de tableau |
| `--hover` | `#F7F9FC` | survol d'une ligne de tableau |
| `--current-col` | `#F5F8FC` | cellules de la colonne du mois en cours |
| `--line` | `#E3E8EF` | bordure des cartes, séparateurs forts |
| `--line-soft` | `#EDF1F5` | séparateurs de lignes |
| `--field-line` | `#D5DCE6` | bordure des champs et boutons secondaires |
| `--neutral-soft` | `#F1F4F8` | fond des choix segmentés, badge neutre |

Le **rouge du logo (#E4003A) n'apparaît que dans le logo**. Il n'est jamais utilisé dans l'interface : il ferait penser à une erreur.

### États (uniquement pour un statut)

| Nom | Texte | Fond pâle | Fort | Exemples |
| --- | --- | --- | --- | --- |
| ok | `#1E6B42` | `#DDF1E4` | `#2E7A4E` | terminé, vérifié, accepté, tout facturé |
| attente | `#6B4E00` | `#FBEFC4` | `#E8B931` | en cours, attente client, à facturer, à vérifier |
| relance | `#7A3300` | `#FBDCBD` | `#F2A65A` | à relancer, à envoyer |
| bloqué | `#8F1D14` | `#F7D4D0` | `#D64545` | rejeté, erreur |
| neutre | `#5B6678` | `#EEF1F5` | `#C3CAD5` | archivé, non concerné |

## 3. Vocabulaire

- Les trois statuts d'avancement sont, partout et exactement : **À faire**, **En cours**, **Terminé**. Le mot « Non commencé » ne s'emploie plus nulle part.
- Le statut « Blanc » des déclarations s'affiche « À faire ».

## 4. Mise en page

- **Menu latéral** : 240 px, fond blanc, bordure droite `--line`. Logo complet en haut. Sections avec surtitre (COMPTABILITÉ, CLIENTS, FISCAL, SOCIAL, CLÔTURE, GESTION). Élément : 38 px de haut, icône 18 px + libellé 13/600 ; actif : fond `--marine-soft`, texte `--marine`, 700. **Rétractable** : bouton « Réduire le menu » en bas ; replié = 68 px, icônes seules, nom au survol (`title`), demi-étoile du logo en haut. L'état replié est mémorisé dans le navigateur (localStorage, avec try/catch).
- **Sous-menus dépliables** (`<details class="nav-group">`) pour les pages qui vont ensemble : chaque groupe a sa propre icône et un chevron ; ses liens n'ont pas d'icône (34 px, alignés sur le libellé du groupe). Le groupe qui contient la page active est **ouvert automatiquement** (côté serveur) et son en-tête est marine. Menu replié : seules les icônes des groupes restent ; celle du groupe actif a le fond `--marine-soft` ; **un clic sur l'icône d'un groupe déplie le menu et ouvre ce groupe**. Une section de deux pages (Clôture) n'a pas de groupe.
- Menu du cabinet :

  | Section | Contenu |
  | --- | --- |
  | (sans titre) | Tableau de bord |
  | COMPTABILITÉ | Suivi comptable |
  | CLIENTS | Clients, Archives |
  | FISCAL | **Déclarations TVA** (CA3 mensuelle, CA3 trimestrielle, CA12, Franchise et exonérés) ; **Fiscalité** (IS, CFE, CVAE, TVS, DES/DEB, Dividendes, Dossier permanent) ; **URSSAF** (Mensuel, Trimestriel) |
  | SOCIAL | **Paie** (Clients paie, Gestion de la paie) ; **Facturation** (Gestion, Saisie, Configurations) |
  | CLÔTURE | Suivi Clôture, Juridique, ECF |
  | GESTION | **Gestion annuelle** (Modules TVA, Modules fiscaux, Inscriptions clôture) ; Administration (superutilisateur) |

  Le menu est défini **une seule fois**, dans `cabinet_compta/menu.py` (sections, groupes, liens, droits lus dans `acces.py`).
- **Barre du haut** : blanche, bordure basse `--line`, 68 px. Recherche client (40 px, fond `#F8FAFC`), puis à droite Notes, Tâches (avec compteur marine), utilisateur (initiales dans un rond `--marine-soft` + nom + rôle), déconnexion (icône).
- **Contenu** : padding 28 px, espacement vertical 20 px.
- **Deux largeurs**, choisies par le bloc `largeur` du layout, jamais par un style dans la page :
  - page de **liste ou de gestion** (bloc vide, cas par défaut) : **aucune largeur maximale** ; le contenu occupe toute la largeur disponible et s'élargit quand le menu est replié ;
  - page de **formulaire** (`{% block largeur %}is-form{% endblock %}`) : largeur maximale **1180 px** (`--content-max-form`).
- **En-tête de page** : à gauche surtitre + titre ; à droite les actions et les sélecteurs (année, période). Le lien de retour, s'il existe, est au-dessus.
- **Lien de retour** : « ‹ Retour à … », 13/700 marine, au-dessus du titre. Il **nomme sa destination et mène à la page parente** (URL explicite), jamais à « la page précédente » de l'historique.
- Portails client et partenaire : même thème et même barre du haut, menu latéral réduit à leurs pages.

## 5. Composants

### Carte — `.card`
Blanche, bordure 1 px `--line`, coins 14 px, sans ombre. `.card-pad` : padding 22 px. `.card-head` : barre d'outils en tête de carte (padding 12-14 px 16 px, séparateur `--line-soft`). `.card-foot` : pied de carte (texte 12 px `--muted`).

### Cartes côte à côte — `.grid-cartes`
Deux cartes en deux colonnes, **alignées en haut, chacune sa hauteur** ; quand la largeur ne permet plus deux colonnes de 460 px, elles passent l'une sous l'autre. (`.grid-2`, lui, garde toujours deux colonnes de même hauteur.)

### Boutons — `.btn`
40 px de haut, padding 0 16 px, coins 10 px, 13/700.
- `.btn-primary` : fond marine, texte blanc. Un seul bouton principal par zone.
- `.btn-secondary` : fond blanc, bordure `--field-line`, texte marine.
- `.btn-soft` : fond `--marine-soft`, texte marine.
- `.btn-danger` : fond blanc, bordure `#F0C6C1`, texte `#A1261B`.
- `.btn-sm` : 32 px, padding 0 12 px, coins 8 px, 12 px.

### Indicateurs
- `.kpi` (indicateur simple) : carte 12 px de coins, padding 15 px 17 px ; libellé 12/600 muted, chiffre 24-26/800, précision 12 px muted.
- `.kpi-main` (mis en avant, **au plus un par page**) : fond marine, textes blancs et `#C9D6E8`.
- `.kpi-filter` (carte-filtre, `<button>`) : icône dans un carré 40 px coins 10 px au fond pâle de l'état, chiffre 24/800, libellé. Cliquer filtre le tableau. Active : bordure 2 px marine + `--marine-ring`, `aria-pressed="true"`.
- Rangée de 4 indicateurs en grille, espacement 12 px.

### Cartes-filtres — `button.kpi.kpi-filter[data-filtre-carte]` (4.4, `filtres.js`)
Rangée de 4 cartes au-dessus d'un tableau (Suivi comptable ; Suivi Clôture, Juridique et ECF depuis la 4.5a, même HTML, filtrage par Tabulator) : Tous / Terminés / En cours / À faire, chacune avec son nombre.
- HTML : `<button type="button" class="kpi kpi-filter" data-filtre-carte="id-tableau" data-filtre-colonne="statut" data-filtre-valeur="termine" aria-pressed="false">` → `<span class="kpi-icon ok">` (icône de l'état : document `.suivi-doc` au Suivi comptable, rond `.status` en clôture ; « Tous » : `kpi-icon info` + icône `utilisateurs`) puis `<span><span class="kpi-value num" data-indicateur="termine">12</span><span class="kpi-label">Terminés</span></span>`. « Tous » : `data-filtre-valeur=""`, active à l'ouverture (`aria-pressed="true"`).
- Les cartes d'un même tableau forment un groupe : **une seule active** (`aria-pressed`, bordure marine + `--marine-ring`). Active, une carte garde les lignes dont l'élément `[data-cell-statut]` de la colonne `td[data-colonne="statut"]` a cette valeur. Se combine avec le filtre par nom et le tri.
- La valeur est **relue au clic** (ou au changement du filtre par nom) : une ligne dont le statut change reste visible jusqu'au clic suivant (comme « Masquer… »).
- Nombres : `data-indicateur`, mis à jour par `cellule.js` après chaque enregistrement (réponse `"indicateurs"`). **Une seule fonction de calcul** pour la page et la réponse (Suivi comptable : `indicateurs_suivi`).
- Nombre de lignes affichées en pied de carte : `<span data-filtre-compte="id-tableau">` (mis à jour par `filtres.js` à chaque filtrage).

### Icônes de statut — deux dessins, deux usages (4.5c)
Deux statuts différents, deux icônes différentes, avec les mêmes états (`.is-todo`, `.is-doing`, `.is-done`) et le même vocabulaire. Toujours avec un nom accessible (`aria-label`) et le libellé au survol (`title`) **sur l'élément qui porte la classe** (ou sur le lien, le bouton qui le contient).

**Statut du SUIVI COMPTABLE — document `.suivi-doc`** (16 px, 18 px dans les cartes-filtres) : petit document au coin plié, 3 lignes de texte, **sans coche** (une coche se lirait « déclaration faite »).
- À faire : document blanc (`--card`), contour, pli et lignes gris (`--empty-line`, `#B8C1CE`).
- En cours : document jaune (`--wait-strong`, `#E8B931`), contour et pli `--doing-line` (`#D9A21B`), **lignes foncées** `--wait-text` (`#6B4E00`, le blanc se lit mal sur ce jaune).
- Terminé : document vert foncé (`--ok-strong`, `#2E7A4E`), pli `--ok-text`, lignes blanches.
- **Un seul dessin** : `{% icone_suivi %}` (`dossiers/templatetags/theme.py`, `DOCUMENT_SUIVI`), SVG en ligne `aria-hidden="true" focusable="false"`, sans couleur : les couleurs viennent de la classe du parent (`theme.css` § 8). HTML : `<span class="suivi-doc is-doing" role="img" aria-label="Suivi comptable : En cours" title="Suivi comptable : En cours">{% icone_suivi %}</span>` ; dans une page, passer par `composants/statut_suivi.html`. Bouton modifiable (Suivi comptable) : `<button class="suivi-doc cell-status is-doing" …>{% icone_suivi %}</button>` ; `cellule.js` ne change que la classe d'état, le dessin suit.
- Dans une cellule centrée à zone `.cell-content` (`td.cell-centre`), l'icône est au milieu de la colonne de 44 px.

**Statut de la CLÔTURE — rond `.status`** (Suivi Clôture, Juridique, ECF : colonne Statut et cartes-filtres ; 16 px, 18 px dans les cartes-filtres) :
- À faire : blanc, bordure 2 px `#B8C1CE`.
- En cours : moitié gauche jaune `#E8B931`, moitié droite blanche, bordure 2 px `#D9A21B`.
- Terminé : plein vert `#2E7A4E` avec une coche blanche.
`.status` ne sert plus au suivi comptable ; ne pas le modifier pour lui.

**Règle** : sur toute page qui affiche le statut du suivi comptable d'un client (suivi comptable, TVA, URSSAF, fiscal), ce statut est la **première colonne** du tableau, avec le document `.suivi-doc`. En clôture, la 1re colonne est le statut de la clôture (rond `.status`).

Le statut du suivi comptable est **mensuel** : posé un mois précédent, il s'affiche « À faire ». Il se lit toujours par `dossiers/statut_suivi.py` (`statut_suivi_comptable`, `statuts_suivi_comptable` pour un tableau), jamais dans les champs du modèle, sur le **dernier suivi** du client (année la plus récente, `derniers_suivis`, depuis la 4.4). Icône : `{% include "composants/statut_suivi.html" with statut=… %}`.

**Statut cliquable (4.5b)** — un seul composant, `composants/statut_suivi.html` avec `client=…`, sur la 1re colonne des pages TVA (CA3M, CA3T, CA12, Franchise et exonérés), URSSAF et fiscalité (IS, CFE, CVAE, TVS, DES/DEB, Dividendes). Statut par `statuts_colonne(clients)` (`dossiers/statut_suivi.py`, une seule requête), seule règle pour « sans suivi comptable » :
- case « Saisie comptable » (`Client.module_saisie`) décochée → `None` : cellule vide (`.status-absent`, 16 px invisible), « Pas de suivi comptable » au survol, pas de lien. **Cette règle passe avant l'archivage** ;
- client actif → l'icône (document `.suivi-doc`) est un lien `.status-lien` (20 px, la place d'une colonne de 44 px, fond `--marine-soft` au survol, contour marine au clavier) vers le Suivi comptable `?client=<id>`, « Suivi comptable : En cours — ouvrir » au survol ; sans suivi enregistré : « À faire », cliquable ;
- client archivé (tableau des archivés) → icône sans lien ; sans `client` (cartes-filtres du Suivi comptable) → icône seule.
La colonne n'est ni triable ni modifiable depuis ces pages.

### Ligne signalée — `tr[data-signaler]` + `.ligne-signalee` (4.5b, `filtres.js`)
À l'ouverture, la ligne qui porte `data-signaler` (posé par le serveur) est rendue visible : filtre par nom vidé (les cartes-filtres sont sur « Tous » à l'ouverture), la page défile jusqu'à elle (centrée), puis ses cellules passent de `--marine-soft` au fond normal en 4 s (`@keyframes ligne-signalee`). Sert au Suivi comptable ouvert par `?client=<id>` ; client inconnu, absent de la page ou paramètre invalide : rien de particulier.

### Badges — `.badge` (+ `.ok`, `.wait`, `.warn`, `.bad`, `.info`, `.neutral`)
Pilule 11/700, padding 3 px 9 px, fond pâle + texte de l'état.

### Pastilles de déclaration (TVA…) — `.dot` (+ un modificateur par statut)
Rond de 10-12 px : À faire = blanc cerclé `#B8C1CE` ; À envoyer client = `#F2A65A` ; Envoyé client = `#E8B931` ; Télétransmis = `#8BCB9F` ; Accepté = `#2E7A4E` ; Rejeté = `#D64545` ; Non concerné = `#C3CAD5`. Légende en pied de tableau.

### Étiquettes de paie — `.tag-paie` (+ `.cl`, `.bv`, `.bav`, `.bs`, `.dsn`)
10/800, padding 3 px 6 px, coins 5 px. CL : `#E3F6F2` / `#0F7A6C` ; BV : `#DDF1E4` / `#1E6B42` ; BAV : `#FBEFC4` / `#6B4E00` ; BS : `#EAF0F8` / `#013363` ; DSN : `#F1ECFE` / `#6B46C1`. Une étiquette n'apparaît que si l'étape est faite ; « — » `#B8C1CE` si aucune.

### Cellules colorées (Suivi Clôture, Juridique, ECF) — `.cell-color` (+ modificateur)
Vide `#FFFFFF` ; Gris `#E6EAF0` / `#4A5568` ; Jaune `#FBEFC4` / `#6B4E00` ; Orange `#FBDCBD` / `#7A3300` ; Vert clair `#D3ECDC` / `#1C5532` ; Vert foncé `#2E7A4E` / `#FFFFFF` ; Rouge `#F7D4D0` / `#8F1D14`. Cellule 34 px, texte 11/600 centré, séparation 1 px blanche. Palette de couleurs : carrés de 26 px, coins 6 px, sans libellé (nom au survol).

### Tableau — `.table`
- En-tête : fond `--head`, 11/700 `--muted`, bordure basse `--line`.
- Texte : voir § 1 ; tailles et graisses sont des variables de la section 2 de `theme.css`, à ajuster à cet endroit seulement.
- Lignes : **34 px** de haut, bordure comprise (`--table-row-h`), séparateur `--line-soft`, survol `--hover` sur toute la ligne. Un contenu de cellule ne dépasse pas **29 px** (padding vertical 2 px) : pastille, badge, champ de saisie (24 px) et palette (28 px) y tiennent.
- Client archivé : texte `--faint` + badge neutre « Archivé » (pages qui gardent les archivés dans leur liste). Pages de gestion et clôture : tableau à part, sans badge (« Clients archivés », 4.5b).
- Colonne du mois en cours : en-tête `--marine-soft` 800 marine, cellules `--current-col`.
- **Colonnes fixes** (identification) : `position: sticky`, fond opaque, **largeur imposée** (width = min-width = max-width, box-sizing border-box, texte coupé par « … »), `left` = somme exacte des largeurs précédentes, bordure droite `--line` sur la dernière. Aucun espace entre colonnes fixes : rien ne doit transparaître au défilement.
- Le tableau défile horizontalement dans sa carte (`overflow-x: auto`), jamais la page.

### Colonne souple — `.col-souple`
La colonne (en-tête et cellules) prend la place restante et son texte est coupé par « … » (texte complet dans `title`) : pour un tableau dans une carte étroite. Avec `style="--w: 240px"`, la colonne a cette largeur minimum : à utiliser dans un tableau dont toutes les autres colonnes ont une largeur imposée (ex. Véhicules de la TVS), sinon la place en trop élargit aussi les colonnes fixes. Un badge qui doit rester visible à côté d'un nom coupé : `<span class="nom-badge"><span class="nom-badge-nom">Nom</span><span class="badge neutral">Archivé</span></span>`.

### Champs — `.field`
Libellé au-dessus (12/600 muted), champ 40 px, bordure `--field-line`, coins 8 px, 13/500. Focus : bordure marine + `--marine-ring`. Montant : aligné à droite, unité « € » dans le champ. Case à cocher : 18 px, `accent-color` marine.

### Sélecteur compact, filtre de tableau — `.select-inline`, `.field-filtre`, `.table-empty`
- `.select-inline` : liste déroulante de 40 px pour l'en-tête de page (année, période), texte marine 13/700. Avec `data-envoi-auto`, elle envoie son formulaire dès qu'on change la valeur.
- `.field.field-filtre` (320 px) en tête de carte : `<input class="field-input" data-filtre-lignes="id-du-tableau">` filtre en direct les lignes `<tr data-recherche="nom n°">`, sans accents ni majuscules. `<p class="table-empty" data-filtre-vide="id-du-tableau" hidden>` s'affiche quand rien ne correspond.
- **Un champ pour plusieurs tableaux** : identifiants séparés par des espaces (`data-filtre-lignes="tableau-fr tableau-exo"`) ; chaque tableau garde son propre message `data-filtre-vide`.
- Comportement : `dossiers/static/js/filtres.js`, à charger dans le bloc `scripts`.

### Choix segmenté — `.seg`
Fond `--neutral-soft`, padding 3 px, coins 10 px ; options 34 px, 12/700 ; option active : fond blanc, ombre légère, texte marine. Sert aux statuts (À faire / En cours / Terminé) et aux filtres simples.

### Messages — `.notice` (+ `.ok`, `.wait`, `.warn`, `.bad`, `.info` par défaut)
Bandeau en tête de contenu pour les messages Django : padding 12 px 16 px, coins 10 px, 13/600, fond pâle + texte de l'état. Le layout les affiche lui-même.

### Icônes — `.icon` et `{% icone "nom" %}`
SVG en ligne, trait simple (`stroke: currentColor`, 1,8 px), 18 px par défaut. Une icône = un nom, définie une seule fois dans `dossiers/templatetags/theme.py`. Jamais d'emoji ni de bibliothèque d'icônes. Une icône seule (sans texte) porte un `aria-label` ou un `title`.

### Colonnes fixes — mode d'emploi
Chaque cellule fixe porte `class="col-fixe"` et `style="--w: 90px; --left: 40px"` (seule exception admise à l'interdiction de `style`, car ce sont des variables). `--left` est la somme exacte des `--w` précédentes ; la dernière colonne fixe porte aussi `col-fixe-fin`. Le tableau est dans un `.table-wrap` à l'intérieur de sa carte.

### Colonne à largeur imposée — `.col-largeur`
Hors colonnes fixes, une colonne dont la largeur est décidée (ex. CA12) porte `class="col-largeur" style="--w: 110px"` sur l'en-tête **et** sur chaque cellule : width = min-width = max-width, texte coupé par « … ». Sans cette classe, une colonne prend la largeur de son contenu (ex. mois de la CA3M, 124 px minimum pour une cellule modifiable).

### Cellule modifiable — `.cell-edit` (composant JS commun, voir § 6)

### Colonne Total — `.col-total` (4.3b)
Une colonne Total (calculée, jamais saisie) se distingue des montants saisis : classe `col-total` sur **l'en-tête et toutes les cellules** de la colonne.
- fond `--neutral-soft` (en-tête et cellules), montant en graisse **700**, couleur `--marine` ; **pas de vert** (réservé aux états) ;
- le survol de ligne reste visible (`--hover` sur la cellule Total aussi) ; client archivé : texte grisé (`--faint`) ;
- un total vide reste vide ; la mise à jour immédiate (`data-cell-dependant`) ne change que le texte, le style reste.

Appliquée à toutes les colonnes Total : IS, CFE, CVAE (`_colonnes_page`, `gestion/_cellule.html` type « total ») et « Total TVA année » de la CA12. Une nouvelle colonne Total = type « total » + classe `col-total` sur l'en-tête.

### Texte libre dans une colonne de montants — `.cell-libre` (4.3b)
Montant enregistré en texte qui n'est pas un nombre (« N/A », « ROLE SUPP EN 2027 ») : affiché tel quel, **gris italique** (`--muted`), coupé par « … » au-delà de 120 px, texte complet au survol (`title`). Jamais compté dans un total.

### Marque de seuil — `.is-seuil` + `.seuil` (4.3b)
Une valeur au-dessus d'un seuil (N‑1 et N‑2 de l'IS, de la CFE, de la CVAE) ne doit pas passer inaperçue :
- la valeur passe **en gras 800** (`.cell-montant.is-seuil`), pas 600 ni 700 qui se confondent avec le texte des tableaux ; une valeur calculée garde son gris (`--muted`), en 800 aussi ;
- elle est **précédée d'un triangle d'alerte plein** de 14 px, couleur « relance » forte (`--warn-strong`), point d'exclamation blanc : icône `alerte` du système d'icônes (`{% icone "alerte" "icon-seuil" %}`, la classe `.icon-seuil` remplit le triangle), marge de 4 px avant le montant, alignée sur le texte ;
- message au survol et nom accessible : `<span class="seuil" role="img" title="Au-dessus du seuil de 3 000 € : acomptes obligatoires" aria-label="…">`. Gabarit commun : `gestion/_seuil.html`.

Dans une cellule modifiable, la marque est toujours présente dans la zone du montant (`data-cell-seuil`, `hidden` quand la valeur ne dépasse pas) : `cellule.js` l'affiche ou la cache après chaque saisie ; elle est masquée pendant l'édition. Seuils lus en base (`SeuilFiscal`, code `N_1`), jamais écrits en dur ; pas de seuil en base = ni gras ni icône.

### Texte + pastille dans une cellule (4.3b)
Une cellule texte peut porter une pastille de statut (ex. 1447C de la CFE) : `<td class="cell-edit is-texte col-largeur">` → `<span class="cell-content">` avec la zone texte (`.cell-texte`, prend la place restante, coupée par « … ») puis le `<button class="dot cell-dot">`. Même comportement que les autres cellules (§ 6).

### Bouton « Masquer les lignes » — `data-masquer-lignes` (4.3b, `filtres.js`)
Gabarit commun `gestion/_masquer.html` (variables `masquer` et `tableau`), depuis la 4.3d. Bouton secondaire (`.btn.btn-secondary.btn-sm`) en tête de carte, à côté du filtre par nom : `<button data-masquer-lignes="id-tableau" data-masquer-colonne="solde" data-masquer-valeurs="VERT_FONCE NA" data-libelle-actif="Afficher toutes les CFE" aria-pressed="false">Masquer les CFE acceptées</button>`. Actif, il masque les lignes dont la pastille de la colonne (`td[data-colonne] [data-cell-statut]`) a l'une de ces valeurs (les clients archivés sont dans leur propre tableau depuis la 4.5b, le bouton ne les vise plus) ; son libellé devient `data-libelle-actif`. Il se combine avec le filtre par nom. La règle est relue à chaque clic ou changement du filtre : une ligne qui change pendant qu'on travaille ne disparaît pas sous le curseur.

### Bouton « Masquer les déclarations traitées » (4.3d)
Le bouton « Masquer… » ci-dessus, réglé par `bouton_masquer_traitees(periodes, index)` (`dossiers/gestion_periodes.py`) sur **la période des indicateurs de la page** (même index, même fonction côté serveur) : CA3M, CA3T, CA12, URSSAF mensuel et trimestriel, IS, CVAE (`masquer_traitees=True` dans `REGIMES_TVA` / `GESTIONS_FISCALES`).
- Libellé « Masquer les déclarations traitées (novembre) » : nom du mois en minuscules, sinon l'étiquette de la période (T4, Acompte 1, Solde) ; actif : « Afficher toutes les déclarations ».
- Masque les lignes dont la pastille de cette période est Télétransmis, Accepté ou Non concerné (`tva_statuts.TRAITE`). Une ligne qui devient traitée pendant qu'on travaille reste visible jusqu'au prochain clic ou changement de filtre.
- Sans période d'indicateurs (année future, janvier pour un mois échu) : pas de bouton. La CFE garde son propre bouton (`masquer` de sa `GestionFiscale`).

### Tri des colonnes — `th[data-tri-type]` + `.th-tri` (4.3d, `tri.js`)
Un **simple clic** sur l'en-tête trie (1er clic croissant, 2e décroissant) ; le double-clic reste réservé à la modification des cases.
- En-tête : `<th data-tri-type="nombre|date|mois|texte">{% include "gestion/_tri.html" with libelle="N°" %}</th>` → `<button type="button" class="th-tri">N°<span class="tri-fleche" aria-hidden="true"></span></button>`. Le bouton a l'apparence du texte d'en-tête (marine au survol), il se commande au clavier ; l'en-tête trié porte `aria-sort` et sa flèche ▲ / ▼ (CSS, marine, 8 px) est posée dans la marge droite de l'en-tête : elle ne prend pas de place et ne coupe pas le libellé (« Resp. » à 56 px).
- Cases : `data-tri` = valeur de tri, calculée par le serveur d'après ce qui est affiché, par **une seule règle** : `valeur_tri` (`gestion_periodes.py`), recopiée dans `tri.js` (`valeurDeTri`). Nombre : « 1 240 » → `1240` ; date : AAAA-MM-JJ, date de clôture « 31/12 » → `12-31` ; texte : tel quel. Les pages de gestion posent la valeur sur chaque cellule par `ajouter_tri` (selon le type de cellule) ; les colonnes fixes l'écrivent dans le gabarit.
- Ordre : nombres comme nombres ; dates par date ; textes en ordre alphabétique français sans accents ni majuscules (`Intl.Collator("fr")`, chiffres comme nombres). **Un texte libre dans une colonne de montants (« N/A ») vient après les nombres, dans les deux sens ; les cases vides sont toujours en dernier.** À égalité, l'ordre normal de la page est gardé. Une valeur calculée affichée (N‑1 en gris, Total) est triée sur ce qui est affiché.
- Seules les lignes `tr[data-recherche]` sont déplacées ; les lignes qui les suivent (détail TVS) restent dessous. Les lignes masquées (filtre, « Masquer… ») le restent : le tri se combine avec eux. Rien n'est mémorisé : au rechargement, l'ordre normal revient (TVA : échéance puis nom ; autres : nom).
- Après un enregistrement, `cellule.js` émet l'événement `cellule:enregistree` ; `tri.js` recalcule alors la valeur de tri des cases modifiables et calculées (`data-cell`, `data-cell-dependant`) de la ligne d'après leur affichage. **La ligne ne bouge pas** tant qu'on ne retrie pas.
- Non triables : la colonne du statut du suivi comptable, les en-têtes du détail déplié (TVS).
- Pages : TVA (CA3M, CA3T, CA12, Franchise et exonérés), URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes, Suivi comptable (4.4 ; sorte `mois` : « 10/2026 » → `2026-10`, un texte comme « 11/26 » après les mois). Charger `js/tri.js` après `filtres.js`.

### Défilement vers la période en cours — `th[data-defiler]` (4.3d, `tri.js`)
À l'ouverture, si le tableau est plus large que sa carte et que la colonne `th[data-defiler]` n'est pas visible, le tableau (`.table-wrap`) défile horizontalement pour qu'elle apparaisse juste après les colonnes fixes (au plus loin possible quand elle est près de la fin du tableau). Rien ne bouge si le tableau tient dans la carte ou si la colonne est déjà visible ; la page elle-même ne défile pas. Colonne : `periode_defilement` de `REGIMES_TVA` / `GESTIONS_FISCALES` (CA3M, URSSAF mensuel, DES/DEB : dernier mois échu ; CA3T, URSSAF trimestriel : dernier trimestre échu) → `colonnes_periodes(…, defiler=index)`.

### Ligne de détail dépliable — `.ligne-detail` + `data-deplier` (4.3c, `filtres.js`)
Détail d'un client sous sa ligne (ex. véhicules de la TVS), jamais de modale :
- dans la ligne, un résumé coupé par « … » (complet au survol) et un bouton `<button class="btn-deplier" data-deplier="detail-12" aria-controls="detail-12" aria-expanded="false">Détail{% icone "chevron" "icon-deplier" %}</button>` (24 px, tient dans la ligne ; ouvert : fond `--marine-soft`, chevron tourné) ;
- juste dessous, `<tr class="ligne-detail" id="detail-12" hidden><td colspan="…"><div class="detail-contenu">` avec un petit tableau `.table.table-detail` (cellules modifiables comme ailleurs) et ses boutons ;
- le fond du détail est `--head`, sans effet de survol ; le contenu reste calé à gauche quand le tableau défile ;
- quand le filtre par nom masque la ligne, son détail est masqué aussi, et revient ouvert avec elle ;
- ouvert à l'affichage si la page le demande (TVS : `?detail=<id>` après un ajout ou une suppression).

### Bouton icône — `.btn-icone` (+ `.is-danger`) (4.3c)
Bouton de 24 px sans texte (ex. croix de suppression d'un véhicule, icône `croix`), toujours avec `title` et `aria-label`. Survol : bordure et fond pâles ; `.is-danger` : rouge (`--danger-text`, `--bad-soft`).

### Formulaire à confirmer — `form[data-confirmer="…"]` (4.3c, `filtres.js`)
Une suppression (POST + CSRF) demande confirmation par la fenêtre du navigateur avant l'envoi : `<form method="post" action="…" data-confirmer="Supprimer le véhicule AB-123-CD de … ?">`. Pas de modale.

### Case dépendante — `input[data-coche-si="id-case"]` (4.5a, `filtres.js`)
Case à cocher utilisable seulement quand la case `id-case` est cochée ; décocher celle-ci décoche et désactive la case dépendante (ex. Juridique et ECF sous Clôture, page d'ajout de clients). Le serveur refait toujours la vérification.

### Champ court d'une année — `.field-input.field-annee` (4.5a)
Champ de 110 px à côté de son bouton, dans une `.row` (création d'une année de clôture).

### Tableau Tabulator — `.tab-cadre` (4.5a)
Pour un tableau où l'on sélectionne une **plage** de cellules et copie-colle (Ctrl+C / Ctrl+V) comme dans un tableur : Suivi Clôture, Juridique, ECF. Partout ailleurs, `.table` et la cellule modifiable (§ 6).
- **Fichiers** : Tabulator 6.6.1 hébergé dans le projet, `dossiers/static/vendor/tabulator/` (JS, CSS de base, licence MIT, `LISEZMOI.txt`). Jamais d'appel à un site extérieur. Le CSS de base est chargé dans le bloc `head` de la page, le JS dans `scripts`. Le script de la page est un fichier statique (`static/js/suivi_cloture.js`) ; seules les données passent par `json_script`.
- **HTML** : `<div class="tab-cadre"><div id="…"></div></div>` dans une `.card` ; en tête de carte, la palette (`.palette` + `.palette-swatch`), l'aide (`.tab-aide`, une phrase), le badge d'enregistrement (`.badge`, `hidden` tant que rien n'est enregistré) et le filtre (`.field-filtre`) ; en pied, « Clients affichés : n ».
- **Apparence** (`theme.css` § 21, valeurs du tableau du thème) : en-têtes `--head` 11/700 `--muted`, flèche de tri discrète dans la marge (marine sur la colonne triée) ; lignes de **34 px bordure comprise**, sans alternance ; survol `--hover` sur les cellules sans couleur ; colonnes fixes opaques, bordure `--line` sur la dernière ; nom du client 600 ; client archivé `--faint`, dans le tableau des archivés (4.5b, sans badge) ; cellules de suivi aux couleurs `.cell-color` **posées par classes** (jamais de style) ; sélection : cadre marine (2 px sur la cellule active), plage en voile `--marine-soft` qui laisse voir la couleur.
- **Texte** : une seule ligne, coupée par « … », **texte complet au survol** (attribut `title`, comme les en-têtes : jamais la bulle flottante de Tabulator). Un texte sur plusieurs lignes est gardé tel quel en base. Édition au double-clic : Entrée enregistre, Maj+Entrée va à la ligne, Échap annule.
- **Défilement** : le tableau défile dans sa carte (horizontalement, et verticalement au-delà de `--tab-hauteur-max`), jamais la page, à 1366 px menu déplié ou replié.
- **Sécurité** : un formatteur ne renvoie **jamais une chaîne** (Tabulator l'insérerait comme HTML) mais un élément rempli par `textContent`.
- **Collage** : seules les cellules modifiables sont écrites ; une case refusée (colonne d'identité, au-delà de la dernière ligne ou de la dernière colonne) est **comptée et signalée** dans le badge (« Enregistré · 2 cases non collées… », badge `warn`), jamais ignorée en silence.
- **Tri** au clic de Tabulator, mêmes règles que `tri.js` (§ 5 Tri des colonnes) : N° en nombre ; noms sans accents (`Intl.Collator("fr")`) ; Clôture « 31/12 » par mois puis jour ; couleurs dans l'ordre de la palette, **blancs en dernier dans les deux sens** ; cases vides en dernier. Valeurs de tri fournies par le serveur (`valeur_tri`). Statut non triable. Ordre par défaut : nom sans accents.
- **Cartes-filtres et filtre par nom** : même HTML qu'ailleurs ; `filtres.js` les ignore (il ne vise qu'un `<table>`) et le script de la page filtre par Tabulator. Le filtre est figé au clic : une ligne qui change de statut reste visible jusqu'au clic suivant.
- Tabulator écrit dans la console un avertissement (« frozen columns … selectRange ») : connu, sans effet constaté (sélection vérifiée après défilement horizontal, 4.5a).

### Clients archivés — `details.archives` (4.5b, `gestion/_archives.html`)
Les clients archivés quittent le tableau principal pour un **second tableau, sous lui, dans la même carte**, replié à chaque ouverture de la page (`<details>`, rien n'est mémorisé) :
- titre `.archives-titre` (40 px, 12/700 `--muted`, chevron tourné à l'ouverture, marine au survol) : « Clients archivés (5) » ; dès qu'un filtre par nom est saisi, « Clients archivés (2 sur 5) » (« 0 sur 5 » : aucune correspondance), tableau ouvert ou replié, sans qu'il s'ouvre tout seul (`<span data-archives-compte="id" data-total="5">`, `filtres.js`) ;
- **absent s'il n'y a aucun archivé** ;
- **mêmes colonnes, même code** : la page découpe son en-tête et sa ligne en gabarits (`tva/gestion/_entete.html` + `_ligne.html`, `fiscal/gestion/_entete.html` + `_ligne.html`, `tva/gestion/_liste_entete.html` + `_liste_ligne.html`) et les passe au composant (`gabarit_entete`, `gabarit_ligne`, `archives`, `tableau` = id du tableau, `<id du principal>-archives`). Lignes séparées par une seule fonction côté serveur, `separer_archives` (`gestion_periodes.py`), dans l'ordre normal de la page ;
- lignes grisées (`tr.is-archived`), **sans badge « Archivé »** (le titre le dit), nom non cliquable, cellules en lecture seule (le serveur refuse toujours la saisie) ; TVA : l'échéance s'affiche (plus de badge à sa place) ; TVS : le détail des véhicules se déplie, en lecture seule (ni ajout ni suppression) ;
- filtre par nom commun (`data-filtre-lignes="tableau-ca3m tableau-ca3m-archives"`) ; **tri séparé** (`tri.js`, chaque tableau) ; cartes-filtres, boutons « Masquer… », indicateurs et défilement vers la période en cours : **tableau principal seulement** (leurs nombres excluaient déjà les archivés) ;
- Franchise et exonérés : chaque carte a ses propres archivés en dessous ; le titre de la carte ne compte que les actifs ;
- **Clôture (Tabulator)** : même composant (`details.archives#archives-cloture`, `.tab-cadre`), seconde instance Tabulator créée **par le même code** (`creerTableau`, `suivi_cloture.js`) à la première ouverture, redessinée à chaque ouverture suivante (un tableau créé caché a une largeur de 0) ; mêmes protections (`textContent`, version, file d'enregistrement) ; **saisie permise** tant que le client est visible (`visible_en_cloture`). La palette agit sur le tableau où l'on a cliqué en dernier, et cliquer dans un tableau efface la sélection de l'autre : jamais de couleur ni de collage d'un tableau à l'autre. Cartes-filtres et « Clients affichés » : tableau principal seulement.
- Pages : CA3M, CA3T, CA12, Franchise et exonérés, URSSAF mensuel et trimestriel, IS, CFE, CVAE, TVS, DES/DEB, Dividendes, Suivi Clôture, Juridique, ECF. **Pas** : Clients, Archives, Dossier permanent, Paie, Facturation sociale, Suivi comptable (qui n'affiche pas les archivés).

### Pastilles de TVA : codes en base
`dossiers/tva_statuts.py` fait le lien entre les codes enregistrés (inchangés) et l'affichage : BLANC (et NONE, ou toute valeur inconnue) = À faire ; ORANGE = À envoyer client ; JAUNE = Envoyé client ; VERT_CLAIR = Télétransmis ; VERT_FONCE = Accepté ; ROUGE = Rejeté ; NA = Non concerné. Même ordre pour la palette et la légende.

## 6. Cellule modifiable (saisie directe dans les tableaux de gestion)

Un seul composant pour toutes les pages de gestion : TVA (CA3M, CA3T, CA12), URSSAF, IS, CFE, CVAE, DES/DEB, Dividendes, et toute autre page de gestion à montants. En service depuis la phase 4.1b sur la TVA mensuelle (CA3M), qui sert de modèle ; cellule texte depuis la 4.2a (responsable CA3M) ; CA3T et CA12, montant seul, valeur calculée et valeurs dépendantes depuis la 4.2b ; URSSAF mensuelle et trimestrielle (montant + pastille, sans initiales) depuis la 4.3a ; montant enregistré en texte, marque de seuil, texte + pastille depuis la 4.3b (IS, CFE, CVAE).

**Trois types de cellule**
- **Montant** (+ pastille + initiales) : montant en euros entiers, pastille de statut, initiales de la dernière saisie.
- **Pastille** : statut choisi dans une palette de couleurs.
- **Montant seul** : sans pastille ni initiales (ex. TVA N‑1 de la CA12). Peut afficher une **valeur calculée** quand rien n'est enregistré (voir plus bas).
- **Texte** : texte court sur une ligne (ex. responsable, commentaire CA12). Coupé par « … » s'il est trop long, texte complet au survol (`title`). Options côté serveur, par champ : longueur maximum, mise en majuscules, caractères permis, vide permis. Pas d'initiales enregistrées (sauf décision contraire).
- **Montant enregistré en texte** (`MontantTexte`, 4.3b) : voir plus bas.
- **Date** (`Date`, 4.3c) : voir plus bas.
- **Mois** (`Mois`, 4.4) et **Case à cocher** (`Case`, 4.4) : voir plus bas.
- **Valeur dépendante** (lecture seule) : valeur calculée de la ligne, recalculée par le serveur après chaque enregistrement de la ligne (ex. Total TVA année de la CA12).

**Fichiers**
- Navigateur : `dossiers/static/js/cellule.js`. Générique : aucune règle métier, tout vient des attributs `data-` (modèle complet en tête du fichier et dans `tva/gestion/ca3m.html`).
- Serveur : `dossiers/cellule.py` : lecture du JSON, montants en euros entiers, conflit, création, initiales, audit, et les **descriptions de champ** `Montant`, `MontantTexte`, `Statut`, `Texte`. Chaque page déclare ses colonnes : `{colonne: (libellé pour l'audit, {champ: description})}` ; `description_declaree` refuse toute colonne ou tout champ non déclaré, `enregistrer` fait le reste.
- **Point d'entrée** : un par famille de pages, qui vérifie ce qui lui est propre puis appelle `enregistrer`. **TVA : un seul point d'entrée, `tva_cellule`** (`tva/gestion/cellule/`, `dossiers/views/tva_gestion.py`). Il reconnaît le régime par le module de l'inscription (`TVAClientAnnee.module.type`) et n'accepte que les colonnes déclarées pour ce régime dans `CELLULES_TVA` (CA3M, CA3T, CA12 depuis la 4.2b). Une colonne d'un autre régime est refusée (« Colonne inconnue »).
- **Fiscalité et URSSAF : un seul point d'entrée, `fiscal_cellule`** (`fiscal/gestion/cellule/`, `dossiers/views/fiscal_gestion.py`, depuis la 4.3a). Une ligne = un `ClientModuleFiscal` (`"ligne"` = son id). Le module est reconnu par son nom (`ModuleFiscal.nom`) ; chaque module est décrit une fois dans `GESTIONS_FISCALES` (modèle de déclaration, périodes, indicateur, textes) et ses colonnes modifiables en découlent (`CELLULES_FISCAL`). Un module non déclaré est refusé (« Saisie directe impossible pour ce module »), une colonne d'un autre module aussi. La déclaration (`URSSAFMensuelle`…) est créée au premier enregistrement, liée par `client_module`. **Un module de plus (IS, CFE…) = une entrée dans `GESTIONS_FISCALES`, pas un nouveau point d'entrée.** Le middleware des clients archivés ne lit pas le JSON : le refus est fait dans la vue (testé).
- **Pages de gestion par périodes : construction commune** (4.3a). `dossiers/gestion_periodes.py` : périodes (`Periode`, `periodes_mensuelles`, `periodes_trimestrielles` ; champ d'initiales à `None` quand la déclaration n'en a pas), période mise en avant et règles d'indicateur (`index_mois_en_cours`, `index_mois_echu`…, `dernier_mois_echu`, `dernier_trimestre_echu`), cellules (`cellules_periodes`), indicateurs (`indicateurs_periodes`), colonnes modifiables (`cellules_modifiables`), tri par nom sans accents (`cle_alphabetique`). Gabarits communs : `gestion/_cellule.html` (adresse du point d'entrée par la variable `url_cellule`, id de palette par `palette`, `ligne_id`), `gestion/_indicateurs.html`, `gestion/_legende.html`, `gestion/_palette.html`. Utilisés par la TVA (`tva/gestion/gestion.html`, rendu inchangé) et la fiscalité (`fiscal/gestion/periodes.html`).
- **Valeurs dépendantes** : `enregistrer(..., dependants=fonction(ligne))`, où `fonction` reçoit la ligne enregistrée (ou `None`) et renvoie `{nom: {"valeur", "affichage"}}`. La réponse JSON contient alors `"dependants"` ; `cellule.js` met à jour, **dans la même ligne du tableau**, chaque élément `data-cell-dependant="nom"`. Rien de propre à la TVA : à réutiliser pour la fiscalité. TVA : `DEPENDANTS_TVA` (CA12 : total).
- **Indicateurs mis à jour aussitôt** (4.3a) : après chaque enregistrement réussi (montant, pastille, texte), `tva_cellule` et `fiscal_cellule` ajoutent à leur réponse `"indicateurs": {"clients", "periode", "acceptees", "attente_client", "a_faire"}` de la page (même année, même régime ou module, même période). Ils sont relus en base par `indicateurs_tva` / `indicateurs_fiscaux`, qui appellent **la même règle que l'affichage** (`indicateurs_periodes`, clients archivés exclus) ; la page, elle, calcule ses indicateurs avec les lignes déjà chargées, sans lecture de plus. Dans `gestion/_indicateurs.html`, chaque chiffre porte `data-indicateur="clients"` (`acceptees`, `attente_client`, `a_faire`) ; `cellule.js` (`majIndicateurs`) remplace le texte de ces éléments. Rien en cas d'erreur ou de conflit. Sans période d'indicateurs, les « — » n'ont pas d'attribut et ne bougent pas.
- **Montant enregistré en texte : `MontantTexte(champ, seuil=…)`** (4.3b, IS, CFE, CVAE ; servira à la TVS). Pour les champs `CharField` où des textes ont été saisis volontairement (« 391+413 », « ROLE SUPP EN 2027 ») : **aucune conversion, aucune migration**.
  - Enregistrement : le texte tel que tapé, espaces de début et de fin retirés, 255 caractères au plus, vide permis (""). Le conflit se contrôle sur le **texte enregistré** ; en édition, le champ montre ce texte (`data-saisie="texte"`, `data-valeur` = le texte), et tout caractère visible ouvre le champ.
  - Lecture (`lire_montant_texte`, `apparence_montant_texte`) : « € » et espaces (insécables compris) ignorés, virgule ou point décimal. **Nombre** (« 1240 », « 1 234,00 € ») → euros entiers, 0,50 vers le haut, compté ; **calcul** (« 391+413 », « 416-16 ») → le résultat en euros entiers, « Saisi : 391+413 » au survol, compté ; **tout autre texte** → affiché tel quel en `.cell-libre`, non compté.
  - Réponse JSON : `valeur` (le texte), `affichage`, `titre` (texte au survol propre à la valeur, vide sinon : la page garde son indication `data-titre-saisie`), `libre`, `seuil`. `seuil` = fonction sans argument → seuil lu en base au moment de la réponse ; `cellule.js` met à jour `.cell-libre`, `.is-seuil` et la marque `data-cell-seuil` de la cellule.
  - Totaux : `somme_montants_texte` (montants chiffrés seulement ; aucun → vide), **arrondis cellule par cellule** (le total est la somme de ce qu'on voit).
- **Colonnes hors périodes de la fiscalité** (4.3b) : `ColonneEnPlus` dans `GESTIONS_FISCALES` (`avant` : avant les périodes, `apres` : après le Total) : `cloture` (date de clôture du client, lecture seule), `precedente` (N‑1, N‑2 : valeur saisie, sinon Total de la même déclaration il y a `recul` ans, en gris, avec marque de seuil ; `data-calcul-seuil="1"` quand le calcul dépasse), `texte` (Texte, longueur à la saisie), `texte_statut` (texte + pastille). `total` ajoute la colonne Total (valeur dépendante `total`, `DEPENDANTS_FISCAL`), `masquer` le bouton « Masquer… ». Les colonnes modifiables en découlent (`CELLULES_FISCAL`).
- **Date : `Date(champ)`** (4.3c, Dividendes, véhicules de la TVS). Zone texte avec `data-saisie="date"` : `data-valeur` = la date au format machine (AAAA-MM-JJ, vide sans date), sert au contrôle de conflit ; affichage jj/mm/aaaa, au survol aussi. Saisie acceptée : « 15/03/2026 », « 5/3/2026 », « 15/03/26 » (→ 2026) ; vide = effacée ; tout le reste refusé (« Date invalide : jj/mm/aaaa (ex. 15/03/2026). »), date inexistante comprise (31/02). Un chiffre tapé ouvre le champ. Champ envoyé : `"date"`. Date + pastille : même HTML que texte + pastille.
- **Mois : `Mois(champ)`** (4.4, Dernier mois du suivi comptable). Zone texte avec `data-saisie="mois"`, `data-valeur` = **le texte enregistré** (sert au contrôle de conflit). Saisie acceptée : « 10/2026 », « 10/26 », « 1/2026 », « 102026 », « 10-2026 », « 10.2026 », « 10-26 », « 10.26 » ; toujours **enregistré « MM/AAAA »** ; mois impossible refusé (« Mois invalide : mm/aaaa (ex. 10/2026). ») ; vide = effacé. Une ancienne valeur écrite autrement (« 062026 », « 11/26 ») s'affiche et se compare telle quelle. Un chiffre tapé ouvre le champ. Champ envoyé : `"mois"`. Tri : sorte `mois` (`data-tri-type="mois"`) : « 10/2026 » → `2026-10`, tout autre texte après les mois, dans les deux sens.
- **Case à cocher : `Case(champ)`** (4.4, Vérif. du suivi comptable). `<td class="cell-edit cell-centre col-largeur" data-cell …>` → `<input type="checkbox" class="cell-case" data-cell-case data-cell-nav data-valeur="1" checked aria-label title>` : case 18 px, `accent-color` marine. **Un clic (ou Espace, Entrée) enregistre** ; champ envoyé `"case"`, valeur `"1"` (cochée) ou `""`, « avant » = `data-valeur`. En cas d'erreur, la case revient à son état. Pas de croix rouge.
- **Élément des flèches et de Tab : `data-cell-nav`** (4.4). Une case à cocher ou une icône de statut qui porte cet attribut est une étape des flèches et de Tab de la ligne, comme les zones de saisie. Les pastilles de la TVA et de la fiscalité ne le portent pas (comportement inchangé).
- **Montant avec centimes : `Montant(champ, centimes=True)`** (4.4, CA actuel du suivi comptable). Saisie à la française avec centimes (« 12 345,50 », 2 décimales au plus), **enregistrée telle quelle** ; affichage en **euros entiers**, 0,50 vers le haut ; `data-valeur` garde les centimes (conflit). Le journal d'audit garde la valeur exacte. Sans l'option (TVA, fiscalité), la règle des euros entiers ne change pas.
- **Valeur lue autrement que le champ : `lire_ligne` / `ecrire_ligne`** (4.4). Une description peut lire la valeur comparée à « avant » (`lire_ligne(ligne ou None)`) et l'écrire (`ecrire_ligne(ligne, valeur)` → champs modifiés). Statut du suivi comptable (`StatutSuivi`, `dossiers/views/suivi.py`) : comparé au **statut affiché** (règle mensuelle), écrit par `nouveau_statut` (statut + `statut_mois`). Conflit, création et audit restent dans `enregistrer_cellule`.
- **Statut du suivi comptable modifiable** (4.4) : `<button class="status cell-status is-done" data-cell-statut data-cell-nav data-palette="palette-suivi" data-classe="is-done" data-valeur="termine" data-prefixe="Suivi comptable">` dans une `td.cell-edit.cell-centre` ; palette des 3 icônes `.status` (nom au survol), même mécanisme que les pastilles. Un choix identique au statut affiché n'envoie rien. La cellule (44 px) est plus étroite que la palette : ouverte, la palette déborde à droite sur la colonne N° le temps du choix (`td.cell-centre`, `z-index: 2` comme les en-têtes des colonnes fixes, jamais plus) ; elle se ferme au choix, à Échap ou au clic ailleurs.
- **Ligne d'un détail déplié** (4.3c, véhicules de la TVS) : la cellule porte `data-sous-ligne="<id>"`, envoyé en `"sous_ligne"`. `fiscal_cellule` vérifie que la ligne appartient à l'inscription et l'enregistre avec `creer=False` : une ligne supprimée entre-temps est refusée (404), **jamais recréée**. Colonnes du détail : `DetailFiscal` dans `GESTIONS_FISCALES`, descriptions dans `CELLULES_DETAIL`. Les flèches restent dans le tableau de la cellule. Une valeur dépendante hors de la ligne porte `data-dependant-ligne="<data-ligne>"` (ex. résumé des véhicules) ; `"titre"` de la réponse devient son texte au survol.
- **Montant avec valeur calculée** : `Montant(champ, zero_vide=True)` traite un 0 enregistré comme « pas de valeur » (affiché vide, égal à vide pour le conflit). Dans la page, la zone porte `data-valeur` = la valeur **enregistrée** (vide s'il n'y en a pas : c'est elle qui sert au contrôle de conflit), `data-cell-calcul` = le calcul affiché, `data-titre-calcul` et `data-titre-saisie` = les textes au survol, et la classe `.cell-calcule` (gris `--muted`) tant que le calcul est affiché. Effacer la valeur saisie fait réapparaître le calcul. **Ouvrir la page n'enregistre jamais le calcul.**
- Styles : `theme.css` § 18 (`.cell-edit`, `.cell-content`, `.cell-montant`, `.cell-calcule`, `.cell-texte`, `.cell-dot`, `.cell-ini`, `.cell-input`, `.cell-palette`, `.cell-palette-choix`, `.cell-annonce`, modificateur `.is-texte` sur la cellule et le champ, états `.is-saving`, `.is-saved`, `.is-error`) et § 13 (`.col-largeur`). Exemples sur la planche du thème.

**HTML d'une cellule montant**
```html
<td class="cell-edit" data-cell data-url="{{ url_cellule }}" data-ligne="{{ ligne_id }}" data-colonne="janvier">
  <span class="cell-content">
    <span class="cell-montant num" data-cell-montant data-valeur="1240" tabindex="0" title="…"><span data-cell-texte>1 240</span></span>
    <button type="button" class="dot cell-dot accepte" data-cell-statut data-valeur="VERT_FONCE" data-classe="accepte"
            data-palette="palette-tva" data-prefixe="Statut de janvier" title="Accepté" aria-label="Statut de janvier : Accepté"></button>
    <span class="cell-ini" data-cell-initiales>MD</span>
  </span>
</td>
```
**HTML d'une cellule texte** (ici dans une colonne fixe : la cellule garde la largeur `--w` de la colonne)
```html
<td class="col-fixe cell-edit is-texte" style="--w: 56px; --left: 44px" data-cell data-url="{% url 'tva_cellule' %}" data-ligne="{{ tca.pk }}" data-colonne="responsable">
  <span class="cell-texte" data-cell-texte-zone data-valeur="JB" data-indication="Responsable de la déclaration : double-clic ou Entrée pour modifier"
        tabindex="0" title="JB"><span data-cell-texte>JB</span></span>
</td>
```
`title` = le texte complet, ou l'indication si la cellule est vide.

La palette est un modèle caché dans la page (`<div class="cell-palette" id="palette-tva" hidden>` avec un `<button class="cell-palette-choix" data-valeur data-classe title aria-label>` par couleur), recopié dans la cellule à l'ouverture. Le message de la dernière saisie s'affiche dans `<p class="cell-annonce" data-cell-annonce role="status">` en tête de carte. Une cellule en lecture seule (client archivé) n'a ni `data-cell`, ni `tabindex`, ni bouton.

**Comportement**
- **Montant et texte** (même comportement) : double-clic, Entrée (ou F2), ou un caractère tapé (chiffre pour un montant, lettre pour un texte) → champ. Entrée enregistre, Échap annule, Tab enregistre et passe à la cellule suivante (Maj+Tab : précédente), un clic ailleurs enregistre. Rien n'est envoyé si le champ n'a pas été modifié (comparaison avec sa valeur de départ : un ancien texte sur plusieurs lignes n'est pas renvoyé sans ses retours à la ligne). Flèches : se déplacer entre les cellules modifiables (montants et textes, dans l'ordre de la ligne). Une cellule atteinte au clavier n'est jamais laissée sous les colonnes fixes.
- **Texte** : espaces de début et de fin retirés ; refus avec un message clair si la règle du champ n'est pas respectée (ex. responsable : « 2 lettres maximum (ex. JB) », « lettres uniquement (ex. JB) »).
- **Montants de la TVA et de la fiscalité : euros entiers.** Accepté : « 1 240 », « 1240 », « 1 240 € », « -350 » ; vide = effacé. Toute décimale est refusée sans arrondi (« Montant en euros entiers »). Affichage « 1 240 » (un ancien montant à centimes s'affiche « 1 240,50 »).
- **Pastille** : clic (ou Entrée) → palette des couleurs seules, nom au survol (`title`) et pour les lecteurs d'écran (`aria-label`) ; flèches pour choisir, Entrée ou clic pour enregistrer, Échap pour fermer.
- Envoi immédiat en POST, JSON `{ligne, colonne, champ, valeur, avant}`, jeton CSRF dans l'en-tête `X-CSRFToken`. Pendant l'envoi : cellule estompée (`.is-saving`) ; puis fond vert pâle qui s'efface (`.is-saved`) et « Enregistré. » ; en cas d'erreur : fond rouge pâle (`.is-error`), message lisible dans l'annonce et au survol, **valeur précédente rétablie**.
- **Conflit** : « avant » est la valeur affichée par la page. Si la base a changé depuis (autre onglet, collègue), refus 409 « modifiée par quelqu'un d'autre… Rechargez la page », sans rien écraser. Pas de champ de version en base.
- Les **initiales** de l'utilisateur (`initiales(user)`, comme la barre du haut) sont enregistrées avec un montant ou une pastille d'une période (pas avec un texte, ni avec un montant seul comme la TVA N‑1).
- Refus : client archivé (lecture seule, comme partout), utilisateur hors cabinet, client non inscrit au module de l'année, régime ou module non déclaré, valeur, colonne ou champ inconnus.
- Chaque modification est inscrite dans le journal d'audit : « TVA CA3M 2026, janvier, montant : 1 000 → 2 500 », « IS 2026, acompte 1, montant : (vide) → 391+413 », « CFE 2026, commentaire : … », « URSSAF Mensuel 2026, mars, statut : À faire → Rejeté », « TVA CA3T 2026, T2, montant : … », « TVA CA12 2026, acompte 2, statut : … », « TVA CA3M 2026, responsable : JB → MD », avec l'ancienne et la nouvelle valeur dans les données.
- Aucune ligne n'est créée en base avant un enregistrement ; seule la cellule modifiée est écrite (les autres mois ne sont pas touchés).

**Pages de détail et nom du client** (règle depuis la 4.2a)
- **Pas de page de détail quand tout tient dans le tableau** : la saisie se fait dans les cellules. Une page de détail n'est gardée que si la déclaration a des champs qui ne tiennent pas dans le tableau.
- Le **nom du client mène à la fiche client** (`fiche_client`).
- **Client archivé : nom non cliquable**, texte grisé, cellules en lecture seule ; dans le tableau des archivés, sans badge (4.5b).

## 7. Décisions par page (pour la phase 4)

- **Pages informatives** : des pages purement informatives et proches (rien n'y est saisi) peuvent être regroupées sur une seule page.
- **Franchise et exonérés (4.2c)** : une seule page (`tva_gestion_fr_exo`), ni indicateurs ni bouton, sélecteur d'année, un filtre commun aux deux listes. Deux cartes `.grid-cartes` : Franchise (statut du suivi comptable, N°, Client, CA actuel) et Exonérés (statut, N°, Client), titre avec le nombre de clients actifs (4.5b ; les archivés de chaque carte sont dessous, repliés). Tri par nom. CA actuel de l'année affichée en euros entiers, **arrondi à l'affichage seulement, 0,50 vers le haut** (page informative : la base garde les centimes) ; vide s'il n'y en a pas. Nom → fiche client ; archivé : grisé, non cliquable. Les anciennes adresses `tva/gestion/fr/` et `exo/` redirigent (301, `?annee=` gardé).
- **TVA (CA3M, CA3T, CA12)** : 1re colonne = statut du suivi comptable ; colonnes fixes : statut, Resp., N°, Client, Échéance. Cellules blanches : montant + pastille + initiales. Tri : **jour d'échéance, puis ordre alphabétique** (sans échéance en dernier). Indicateurs simples (clients, acceptées, attente client, à faire, sur une période). Cellule modifiable.
  - **Une seule construction, un seul gabarit** (4.2b) : chaque régime est décrit une fois dans `REGIMES_TVA` (`dossiers/views/tva_gestion.py` : périodes, période mise en avant, règle d'indicateur, textes, colonnes en plus) ; `_page_gestion` construit la page, `tva/gestion/gestion.html` (+ `_cellule.html`) l'affiche. Un régime de plus = une entrée dans `REGIMES_TVA`.
  - **Règle d'indicateur** : deux sortes, à choisir par page. **Période échue** (CA3M : dernier mois échu ; CA3T : dernier trimestre échu) : la déclaration se fait après la période ; aucune période échue (début d'année, année future) = « — ». **Prochaine échéance, mois en cours compris** (CA12) : la déclaration se prépare à l'avance ; il y a toujours une échéance. Fonctions testées : `dernier_mois_echu`, `dernier_trimestre_echu`, `prochaine_echeance_ca12`.
  - **CA3M (4.1b, terminée en 4.2a)** :
  - colonnes fixes 44 / 56 / 64 / 230 / 90 px ; colonne du mois en cours seulement pour l'année en cours ; clients archivés dans le tableau des archivés (4.5b), grisés, échéance affichée, lecture seule ;
  - indicateurs, **clients archivés exclus** : nombre de clients ; pour le **dernier mois échu** (mois précédent pour l'année en cours, décembre pour une année passée, aucun en janvier ou pour une année future, « — ») : Acceptées (VERT_FONCE), En attente client (ORANGE + JAUNE), À faire (BLANC, NONE, sans déclaration). Télétransmis, Rejeté et Non concerné ne sont comptés dans aucun ;
  - filtre en direct (nom ou n°) ; le nom du client mène à la fiche client (4.2a) ; plus de page de détail CA3M ;
  - **Resp.** : cellule texte modifiable (`responsable_declaration`), 0 à 2 lettres mises en majuscules, vide permis ; une ancienne valeur de 3 lettres s'affiche telle quelle (champ en base : 3 caractères, aucune migration).
  - **CA3T (4.2b)** : colonnes T1 à T4 (montant + pastille + initiales), **pas de colonne Total** ; trimestre en cours mis en avant (année en cours) ; indicateurs sur le **dernier trimestre échu** (le 04/12/2026 : T3 ; année passée : T4 ; janvier à mars ou année future : « — »).
  - **CA12 (4.2b)** : colonnes TVA N‑1 (110 px), Acompte 1, Acompte 2, Solde en N+1 (124 px, montant + pastille + initiales), Total TVA année (110 px), Commentaire (260 px). Pas de colonne mise en avant.
    - **TVA N‑1** : valeur enregistrée (`tva_n_1`) si elle existe (un 0 enregistré vaut « pas de valeur ») ; sinon le calcul acompte 1 + acompte 2 + solde de la **déclaration CA12** du même client l'année précédente, en gris, « Calculé : total CA12 <année-1> » au survol ; sans CA12 l'année précédente (autre régime ou non inscrit), case vide. Une saisie remplace le calcul ; effacer y revient. Conflit contrôlé sur la valeur enregistrée.
    - **Total TVA année** = acompte 1 + acompte 2 + solde, lecture seule, mis à jour dès qu'un enregistrement de la ligne revient du serveur (valeur dépendante).
    - **Commentaire** (`commentaire_tva_plus_1000`, ancien libellé « Si >1000€ ») : cellule texte, 500 caractères maximum à la saisie, vide permis, pas de majuscules forcées, pas d'initiales. Un ancien commentaire plus long reste affiché en entier au survol et peut être remplacé.
    - Indicateurs sur la **prochaine échéance, mois en cours compris** : année N de janvier à juillet N → Acompte 1 ; d'août à décembre N → Acompte 2 ; à partir de janvier N+1 (et toute année plus ancienne) → Solde ; année future → Acompte 1.
  - **Pages de détail CA3T et CA12 supprimées** (4.2b) : tout se saisit dans le tableau. Les liens (fiche client / hub, Modules TVA) mènent à la page de gestion du régime avec l'id de `TVAAnnee` dans `?annee=`.
- **Suivi comptable (4.4)** : **une seule page, tableau modifiable, plus de fiche** (`liste_suivi_comptable`, `suivi/liste.html`, `dossiers/views/suivi.py`). Pleine largeur, densité 4.1c.
  - Clients non archivés avec le module « saisie comptable » (`module_saisie`). Données du **dernier suivi** du client (année la plus récente, `derniers_suivis`), sans sélecteur d'année ; toute modification porte sur cette ligne. Client sans suivi : ligne vide ; la ligne `SuiviComptable` est créée **pour l'année en cours au premier enregistrement** d'une cellule (rien n'est créé si la valeur ne change pas, ni à l'ouverture).
  - Colonnes : Statut (icône document `.suivi-doc`, palette des 3 documents, 1re colonne, centrée depuis la 4.5c) | N° | Client (→ fiche client) — fixes 44 / 64 / 260 px — | Périodicité (libellé) | Forme jur. | Clôture | Régime TVA (dernier `TVAClientAnnee` : Mensuel, Trimestriel, Annuel, Franchise, Exo) | Éch. TVA | MAJ compta (Date) | Dernier mois (Mois) | Saisi par (texte 100, **jamais rempli avec l'utilisateur connecté**) | Vérif. (Case) | CA actuel (montant, centimes permis, euros entiers à l'affichage) | Commentaire (texte 500, coupé par « … », complet au survol ; visible par tout le cabinet) | Notes (icône vers `client_notes`, « Notes privées du client »). Plus de badge de statut en fin de ligne.
  - Nombre de requêtes fixe (clients, derniers suivis, derniers régimes TVA). Tri par défaut : nom sans accents ni majuscules ; tri au clic sur toutes les colonnes sauf Statut, Vérif. et Notes (Dernier mois et MAJ compta comme des dates, CA comme un nombre). Filtre par nom ou n°.
  - 4 cartes-filtres (§ 5) Tous / Terminés / En cours / À faire, sur le statut **affiché** (règle mensuelle) ; nombres mis à jour aussitôt ; « Clients affichés : n » en pied de carte.
  - Point d'entrée unique `suivi_cellule` (`suivi-comptable/cellule/`, `data-ligne` = id du client), colonnes dans `CELLULES_SUIVI`. Réservé au cabinet ; client archivé ou sans module refusé ; audit « Suivi comptable 2026, dernier mois : 10/2026 → 11/2026 ».
  - Anciennes adresses de la fiche (`suivi-comptable/<id>/<année>/`, `client/<id>/suivi-comptable/<année>/`) → 301 vers la page. Liens du hub et de la fiche client → la page.
- **Statut et CA lus sur le dernier suivi (4.4)** : le statut du suivi comptable (TVA, fiscalité, hub, tableau de bord) et le CA actuel (Franchise et exonérés, hub) se lisent sur le **dernier suivi** du client, quelle que soit l'année de la page (`dossiers/statut_suivi.py`).
- **Suivi Clôture, Juridique, ECF (4.5a)** : **une seule page pour les trois tableaux** (`cloture/suivi.html`, `_afficher_tableau`, `static/js/suivi_cloture.js`), composant Tableau Tabulator (§ 5). Chaque tableau est décrit une fois dans `TABLEAUX` (`cloture/views.py`) : titre, adresse, colonnes d'identité, colonnes de suivi (clé, en-tête court, texte au survol), inscription.
  - En-tête : surtitre « Clôture · 2026 », titre, sélecteur d'année (`?annee=2026`), bouton « Ajouter des clients » (page d'ajout de l'année affichée). Sans année : message, pas de tableau.
  - Cartes-filtres Tous / Terminés / En cours / À faire (archivés exclus des nombres, mis à jour après chaque enregistrement), palette de 7 carrés avec une aide courte, badge d'enregistrement, filtre par nom ou n°.
  - Colonnes fixes : Statut (rond `.status` du statut de la clôture, **pas** le document du suivi comptable, 44 px, non triable) | N° (64) | Client (260, → fiche client) | Forme (90) | Clôture (80), et Régime TVA (110) pour l'ECF ; puis les colonnes du tableau. Plus de colonne ni de liste « Statut général », plus de bouton « Masquer les terminés ».
  - **Statut** (même règle pour les trois) : tout blanc = À faire ; tout gris ou vert foncé = Terminé ; sinon En cours. Code `non_commence` en base, affiché « À faire ».
  - **Clients affichés** : seuls ceux de l'année (`cloture.clients`) ; Juridique et ECF : seuls les inscrits (une ligne existe). La ligne d'un client retiré reste en base et revient s'il est réinscrit. Client archivé : visible jusqu'à l'année de son archivage, dans le tableau des archivés (4.5b), grisé, nom non cliquable, **saisie permise**.
  - **ECF** : colonnes 1 Format FEC … 10 Except. / TVA, Compte rendu (texte complet au survol) ; Régime TVA lu comme au Suivi comptable (`dossiers/regime_tva.py`).
  - Adresses : `/cloture/suivi/` (l'ancienne `tableau-experimental/` redirige en 301, année gardée), `/cloture/suivi-juridique/`, `/cloture/suivi-ecf/` ; sauvegarde inchangée (`tableau-experimental/sauvegarder-cellule/`).
- **Années de clôture (4.5a)** : une seule page (`cloture_home`) : liste des années (clients, Juridique, ECF) et formulaire de création (4 chiffres ; une année existante est refusée par un message). `cloture/create/` ouvert par un lien mène à cette page.
  - **Page d'une année** : « ‹ Retour aux années de clôture », titre « Clôture 2026 », boutons vers ses trois tableaux et « Ajouter des clients » ; tableau N° | Client | Juridique | ECF (badge Oui/Non + Ajouter / Retirer) | Retirer de l'année ; filtre par nom ; actions en POST, retraits confirmés (`data-confirmer`), avec avertissement si des données seront supprimées. Retirer un client de l'année supprime ses lignes Juridique et ECF, pas sa ligne du Suivi Clôture.
  - **Ajout de clients** : clients actifs non inscrits, filtre par nom, cases Clôture / Juridique / ECF (Juridique et ECF cochables seulement avec Clôture, `data-coche-si`) ; les lignes masquées par le filtre restent cochées et envoyées.
- **Gestion de la paie** : mêmes informations qu'aujourd'hui, sans indicateurs ; étiquettes CL, BV/BAV, BS, DSN de couleurs distinctes ; légende en tête de carte. (Page appelée à disparaître début 2027.)
- **Facturation sociale (gestion)** : navigation par mois ; « Reste à facturer » en indicateur mis en avant + 3 indicateurs simples ; tableau par client (Total, Déjà facturé, Reste, Coût, Marge, Statut, Actions) ; « Détail » déplie les prestations du client ; case « Seulement les clients avec un reste à facturer ».
- **Facturation sociale (saisie)** : la liste des clients se filtre en tapant le nom ; « Client paie uniquement » coché par défaut.
- **URSSAF mensuelle et trimestrielle (4.3a)** : mêmes informations qu'avant, au nouveau thème, saisie dans le tableau ; **plus de page de saisie**. Une construction et un gabarit pour les deux (`GESTIONS_FISCALES`, `page_gestion_fiscale`, `fiscal/gestion/periodes.html`).
  - Adresses `urssaf/mensuel/` et `urssaf/trimestriel/`, année en `?annee=<id AnneeFiscale>` ; sans paramètre : année en cours, sinon la dernière ; aucune année : message. Anciennes adresses `urssaf/…/<annee_id>/` et `urssaf/…/saisie/<cm_id>/` → 301 vers la page (404 si l'inscription n'existe pas ou n'est pas à ce module). Menu : liens sans année (comme la TVA), groupe URSSAF affiché même sans année fiscale.
  - En-tête : surtitre « Fiscal · URSSAF · année », titre, sélecteur d'année ; **pas de bouton de validation**.
  - Indicateurs (clients archivés exclus) : clients, acceptées, attente client, à faire sur la **dernière période échue** (mensuel : dernier mois échu ; trimestriel : dernier trimestre échu ; aucune : « — »), mêmes règles que CA3M / CA3T.
  - Colonnes fixes 44 / 64 / 260 px : statut du suivi comptable, N°, Client ; puis Janvier à Décembre ou T1 à T4 (montant + pastille, **sans initiales**), période en cours mise en avant (année en cours). **Pas de Resp., pas d'Échéance.**
  - Pastilles : les 7 de la TVA, « Rejeté » compris ; légende en pied de tableau. Montants en euros entiers.
  - **Tri alphabétique par nom, accents ignorés.** Filtre par nom ou n°, tableau des archivés compris.
  - Nom → fiche client ; archivé : tableau des archivés (4.5b), grisé, non cliquable, lecture seule.
- **IS, CFE, CVAE (4.3b)** : mêmes informations qu'avant, au nouveau thème, saisie dans le tableau ; **plus de page de saisie**. Mêmes construction et gabarit que l'URSSAF (`GESTIONS_FISCALES`, `fiscal/gestion/periodes.html`, `fiscal_cellule`).
  - Adresses `fiscal/is/gestion/`, `cfe/gestion/`, `cvae/gestion/` avec `?annee=<id AnneeFiscale>` (mêmes règles que l'URSSAF). Anciennes adresses avec année et de saisie → 301 (404 si l'inscription n'existe pas ou est à un autre module). Menu sans année ; « Modules fiscaux » mène à la page de l'année.
  - Pas de Resp., pas d'initiales, pas d'échéance, pas de bouton de validation. Colonnes fixes 44 / 64 / 260 px (statut du suivi comptable, N°, Client). Pastilles : les 7 de la TVA. Tri par nom sans accents.
  - **IS** : Clôture (90 px, lecture seule), IS N‑2, IS N‑1 (120 px), Acompte 1 à 4 et Solde (montant texte + pastille), Total (110 px), Commentaire (240 px, `commentaire_plus_3000`).
  - **CFE** : CFE N‑1, Acompte, Solde, Total, Mode de paiement (texte, 100 caractères), Dégrèvement (255), 1447C (texte 255 + pastille `statut_1447c`, 170 px), Commentaire (`commentaire_plus_3000`). Bouton « Masquer les CFE acceptées » : solde « Accepté » ou « Non concerné » (§ 5).
  - **CVAE** : CVAE N‑1, Acompte 1, Acompte 2, Solde, Total. (Le commentaire `commentaire_plus_1500` n'était pas affiché et reste vide en production.)
  - **Commentaires** (IS, CFE) : texte sur une ligne coupé par « … », complet au survol ; **500 caractères à la saisie**, un commentaire existant plus long reste lisible et remplaçable (jamais tronqué).
  - **Total** = somme des montants chiffrés des acomptes et du solde ; vide s'il n'y en a aucun. Calculé, jamais enregistré, mis à jour aussitôt (valeur dépendante). Les champs `total_is`, `total_cfe`, `total_cvae` ne sont plus ni lus ni écrits (hub client compris : même calcul, `total_affiche`).
  - **N‑1 et N‑2** : la valeur enregistrée si elle n'est pas vide (chiffre ou texte, « 0 » compris) ; sinon le Total calculé de la même déclaration du même client l'année concernée, en gris, « Calculé : total IS 2025 » au survol ; vide s'il n'y a rien. Effacer la valeur fait revenir le calcul. Ouvrir la page n'écrit rien.
  - **Seuil** (`SeuilFiscal`, code `N_1` du module ; IS N‑2 comparé au seuil N_1 de l'IS) : valeur strictement au-dessus → gras 800 + triangle d'alerte (§ 5), valeur saisie comme calculée.
  - **Indicateurs** (clients archivés exclus) sur la **prochaine échéance, mois en cours compris** (clôture au 31/12) : IS : janvier-mars → Acompte 1, avril-juin → Acompte 2, juillet-septembre → Acompte 3, octobre-décembre → Acompte 4 ; CFE : janvier-juin → Acompte, juillet-décembre → Solde ; CVAE : janvier-juin → Acompte 1, juillet-septembre → Acompte 2, octobre-décembre → Solde. Année passée → Solde ; année future → première échéance. Libellé « Acceptées · Acompte 4 ». La pastille 1447C n'entre pas dans les indicateurs. Fonctions `prochaine_echeance_is`, `_cfe`, `_cvae`.
- **TVS, DES/DEB, Dividendes (4.3c)** : mêmes informations qu'avant, au nouveau thème, saisie dans le tableau, **plus de page de saisie**. Mêmes construction et gabarit que l'IS (`GESTIONS_FISCALES`, `fiscal/gestion/periodes.html`, `fiscal_cellule`). **Pas d'indicateurs** (très peu de clients), pas de Resp. 2 lettres, pas d'initiales, pas de bouton de validation. Colonnes fixes 44 / 64 / 260 px (statut du suivi comptable, N°, Client). Pastilles : les 7 de la TVA. Tri par nom sans accents. Adresses `tvs/gestion/`, `desdeb/gestion/`, `dividendes/gestion/` avec `?annee=` ; anciennes adresses (avec année, de saisie) → 301 (404 si l'inscription n'existe pas ou est à un autre module). Menu sans année ; « Modules fiscaux » mène à la page de l'année.
  - **TVS** : TVS N‑1 (120 px, `MontantTexte` : valeur saisie, sinon Total TVS de l'année précédente en gris ; pas de seuil), Véhicules (colonne souple, 240 px minimum : « 2 véhicules · AB-123-CD, EF-456-GH », complet au survol, bouton « Détail »), Formulaire (texte 255, 160 px), **Total TVS** (150 px, **saisi à la main**, `MontantTexte` sur `total_tvs` + pastille `statut_tvs`, `.col-total`). Détail déplié (§ 5) : Marque, Modèle (texte 255), Immatriculation (texte 50), Date d'achat, Date de cession (Date), Puissance fiscale (texte 50), Montant (`MontantTexte`), Commentaire (500 caractères à la saisie), croix de suppression ; bouton « Ajouter un véhicule » (crée la déclaration au besoin). Ajout et suppression : POST, confirmation pour la suppression, refusés pour un client archivé, au journal d'audit. Archivé : détail en lecture seule. « Soumis TVS N », statut par véhicule et commentaire global ne sont plus affichés.
  - **DES/DEB** : Responsable (texte libre 255, 140 px), Retour client (texte 255, 180 px), puis Janvier à Décembre (130 px : référence + pastille, `texte_periodes`) ; mois en cours mis en avant (année en cours).
  - **Dividendes** : Nom (texte), Montant (euros entiers ; **0 = vide**, effacer enregistre 0), Date de paiement (Date), Année (texte 10, `annee_versement`), 2777D et 2561 (Date + pastille), Commentaire (`commentaires`, 500 caractères à la saisie). `statut_dividendes` n'est plus ni affiché ni écrit.
- **Finitions de la phase 4.3 (4.3d)** :
  - **Menu** : le Dossier permanent n'est pas un module fiscal : lien « Dossier permanent » (icône `dossier`) dans la section **Clients**, sous « Archives » (actif aussi sur `dp_saisie`). Dans l'ancien menu (`base.html`), il était déjà dans Clients.
  - **Tri des colonnes** (§ 5) sur toutes les pages TVA, URSSAF et fiscales : N°, Client, Resp., Échéance, Date de clôture, tous les montants (N‑1, N‑2, Total compris), dates, textes, Véhicules (nombre). Pas sur le statut du suivi comptable.
  - **« Masquer les déclarations traitées »** (§ 5) : CA3M, CA3T, CA12, URSSAF mensuel et trimestriel, IS, CVAE, sur la période des indicateurs (ex. le 08/12/2026 : CA3M novembre, CA3T T3, CA12 Acompte 2, IS Acompte 4, CVAE Solde). CFE inchangée.
  - **Défilement automatique** (§ 5) : CA3M, CA3T, URSSAF mensuel et trimestriel, DES/DEB.
- **Tableau de bord** : refait en dernier, sur une maquette à part.
- **Clients archivés et statut cliquable (4.5b)** : sur toutes les pages TVA, URSSAF, fiscales et de clôture, les archivés sont dans un second tableau replié (§ 5 « Clients archivés ») ; sur les pages TVA, URSSAF et fiscales, le statut du suivi comptable de la 1re colonne mène au Suivi comptable (§ 5 « Statut cliquable »), qui signale la ligne du client (`?client=<id>`, § 5 « Ligne signalée »). Tableau de bord, hub client et `Client.module_cloture` : hors de cette phase.
