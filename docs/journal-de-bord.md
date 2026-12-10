# Journal de bord

Ce qui a été fait à chaque session, la plus récente en haut. Les décisions et règles sont dans `CLAUDE.md`.

## 2026-12-10 · Refonte, phase 4.5c (icône du statut du suivi comptable)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée ni aucun texte modifié. `settings.py` inchangé.

**Fait** (branche `refonte-phase-4-5c`, partie de `refonte-phase-4-5b` : la 4.4, la 4.5a et la 4.5b ne sont pas encore sur `origin/main`)
1. **Nouvelle icône du statut du SUIVI COMPTABLE** : document au coin plié, 3 lignes, sans coche. Un seul dessin, `{% icone_suivi %}` (`DOCUMENT_SUIVI`, `dossiers/templatetags/theme.py`), SVG `aria-hidden="true" focusable="false"` sans couleur ; variante `.suivi-doc` dans `theme.css` § 8 (variables existantes : À faire `--card` / `--empty-line` ; En cours `--wait-strong`, contour et pli `--doing-line`, lignes `--wait-text` foncées, choix de Gerson ; Terminé `--ok-strong`, pli `--ok-text`, lignes blanches), 18 px dans `.kpi-icon`. Mêmes classes d'état (`is-todo`, `is-doing`, `is-done`) : `CLASSES_ICONE`, `cellule.js` et `filtres.js` inchangés (aucun sélecteur ne vise `.status` ; la palette et les cartes passent par `data-cell-statut`, `data-classe`, `data-valeur`).
2. Appliquée par `composants/statut_suivi.html` (TVA CA3M, CA3T, CA12, Franchise et exonérés, URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes, avec et sans lien, archivés compris) et sur la page du Suivi comptable (bouton de la colonne Statut, palette des 3 choix, 3 cartes-filtres). Nom accessible et texte au survol inchangés, sur l'élément parent. Hub client (statut en texte) et tableau de bord (pas d'icône) : rien à changer.
3. **Inchangés** : rond `.status` du statut de la clôture (Suivi Clôture, Juridique, ECF, cartes comprises, `suivi_cloture.js`), pastilles `.dot`, cellule vide `.status-absent`.
4. **Trouvé pendant l'essai** : dans la colonne Statut du Suivi comptable, l'icône était calée à droite (décalage de 8 px, déjà là avec le rond depuis la 4.4, à cause de `.cell-content` qui aligne les montants à droite). Corrigé dans le composant : `td.cell-centre > .cell-content` centré.
5. Planche du thème : section 5 avec les deux icônes côte à côte (16 et 18 px) ; exemples du suivi comptable passés au document. `docs/theme.md` § 5 (deux dessins, deux usages) et § 7 ; `docs/refonte.md` (4.5c, phase 4.5 terminée) ; `CLAUDE.md` (décision).
6. Tests : `dossiers/test_icone_suivi.py` (SVG caché et sans couleur, nom sur le parent, pas de coche, cellule vide inchangée, dessin défini une seule fois dans le projet, couleurs par variables, Suivi comptable colonne / palette / cartes, clôture : ronds gardés et aucun document, `suivi_cloture.js` inchangé) ; assertions `status is-…` du suivi comptable passées à `suivi-doc is-…` dans 5 fichiers de tests ; planche dans `test_theme.py`. **616 tests, tous passés** ; `check` et `makemigrations --check` propres.
7. **Avant / après** (HTML des 17 pages, même base) : Suivi Clôture, Juridique, ECF **identiques** ; TVA, URSSAF, fiscalité, Suivi comptable identiques une fois l'icône remise (seule l'icône change) ; planche modifiée volontairement.
8. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable de la 4.5b) : 68 vérifications, toutes bonnes, aucune erreur JavaScript. Icônes de 16 px (18 dans les cartes), centrées dans la cellule de 44 px (écart < 1 px), sans débordement, couleurs de chaque état ; les 3 états sur CA3M ; palette ouverte (3 documents), choix Terminé : document vert, « Terminé » au survol, Terminés +1 et À faire −1 aussitôt, enregistré au rechargement ; choix En cours puis carte « En cours » ; tri par Client ; lien du statut vers le Suivi comptable `?client=` avec ligne signalée ; cellule vide « Pas de suivi comptable » ; Suivi Clôture, Juridique, ECF : ronds gardés (cellules et 3 cartes), aucun document.

**Suite** : 4.6 Paie cabinet.

## 2026-12-10 · Refonte, phase 4.5b (clients archivés à part, statut du suivi comptable cliquable)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée modifiée. `settings.py` inchangé.

**Fait** (branche `refonte-phase-4-5b`, partie de `refonte-phase-4-5a` : la 4.4 et la 4.5a ne sont pas encore sur `origin/main`)
1. **Tableau des clients archivés** (composant commun `gestion/_archives.html`, CSS `theme.css` § 22) : second tableau replié sous le principal, même carte, absent sans archivé. En-tête et ligne de chaque page sortis en gabarits communs aux deux tableaux (`tva/gestion/_entete.html` + `_ligne.html`, `fiscal/gestion/_entete.html` + `_ligne.html`, `tva/gestion/_liste_entete.html` + `_liste_ligne.html`) ; lignes séparées par `separer_archives`. Lignes grisées sans badge, nom non cliquable, lecture seule (TVA : échéance affichée ; TVS : détail déplié en lecture seule). Pages : CA3M, CA3T, CA12, Franchise et exonérés (une par carte, titre sur les actifs), URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes.
2. **`filtres.js`** : compteur « Clients archivés (2 sur 5) » dès qu'un filtre est saisi ; « Masquer… » ne vise plus les archivés ; ligne signalée `tr[data-signaler]` (filtre vidé, défilement, `.ligne-signalee`). Tri séparé par tableau (`tri.js` inchangé) ; défilement vers la période sur le principal seulement.
3. **Clôture** : archivés dans `donnees.archives` ; `suivi_cloture.js` réorganisé (`creerTableau` : une instance par tableau, mêmes colonnes, formatteurs, version, file, collage) ; tableau des archivés créé à la première ouverture puis redessiné ; palette sur le tableau actif, sélection de l'autre cachée (`.tab-inactif`) ; cartes et « Clients affichés » sur le principal ; saisie permise.
4. **Statut cliquable** : `statuts_colonne` (`dossiers/statut_suivi.py`, une requête) et `composants/statut_suivi.html` (`client=`) : lien `.status-lien` vers `/suivi-comptable/?client=<id>` ; sans saisie comptable : cellule vide `.status-absent` (avant la règle d'archivage) ; archivé : sans lien. Suivi comptable : `data-signaler` sur la ligne du client (inconnu ou absent : rien).
5. Planche du thème : section 17. `docs/theme.md` § 5 (Clients archivés, Statut cliquable, Ligne signalée ; Masquer, Tabulator, tableau) et § 7 ; `docs/refonte.md` (4.5b faite, phase 4.5 terminée) ; `CLAUDE.md` (décisions).
6. Tests : `dossiers/test_archives_statut.py` (24 tests : archivés à part sur chaque page, absent sans archivé, mêmes en-têtes, lecture seule et refus serveur, indicateurs inchangés, TVS, Franchise, clôture, statut lien / vide / sans lien, règle en une requête, `?client=`, ouverture sans écriture) ; tests CA3M, CA3T/CA12, Franchise, URSSAF, IS/CFE/CVAE, TVS/DES-DEB/Dividendes et clôture adaptés. **609 tests, tous passés** ; `check` et `makemigrations --check` propres.
7. **Pages inchangées hors de la demande** : HTML des 20 pages (concernées et non concernées) comparé avant/après sur la même base : identique, hors du bloc des archivés, de la colonne Statut, du titre des cartes Franchise et de « Clients affichés » de la clôture (principal seulement). Données JSON de la clôture identiques, réparties entre principal et archivés.
8. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients dont archivés et sans saisie comptable) : 114 vérifications, toutes bonnes, aucune erreur JavaScript. Trouvé et corrigé : lien du statut de 24 px qui faisait apparaître « … » dans la colonne de 44 px (ramené à 20 px) ; Tabulator recrée une plage quand on retire la dernière (remplacé par `.tab-inactif`).

**Suite** : 4.6 Paie cabinet.

## 2026-12-08 · Refonte, phase 4.5a (Clôture : Suivi Clôture, Juridique, ECF, années)

**Migration** : `cloture/0016_tableau_ecf.py`, deux `AlterField` qui ne changent que des listes de choix (SQL : « no-op ») : choix `ecf` du champ `tableau`, libellé « À faire » du code `non_commence`. Aucune donnée, aucune colonne touchée. Aucun paquet Python.

**Fait** (branche `refonte-phase-4-5a`, partie de `refonte-phase-4-4` : la 4.4 n'est pas encore sur `origin/main`)
1. **Onglet ECF** : 11 colonnes (1 Format FEC … 10 Except. / TVA, Compte rendu), texte complet au survol ; colonne d'identité Régime TVA (dernier `TVAClientAnnee`, règle déplacée dans `dossiers/regime_tva.py`, le Suivi comptable l'importe). `TABLEAUX` décrit aussi les colonnes d'identité et l'inscription.
2. **Inscription Juridique / ECF par le même code** (`_lignes_inscrites`, `_inscrire`, vues `cloture_ajouter_inscription` / `cloture_retirer_inscription`, adresses `cloture_add_juridique`, `cloture_remove_juridique`, `cloture_add_ecf`, `cloture_remove_ecf`). Pas de saisie sans inscription (404 + message). Retirer un client de l'année supprime ses lignes Juridique et ECF (confirmation qui prévient des données), pas sa ligne du Suivi Clôture.
3. **Seuls les clients de l'année sont affichés** : la ligne d'un client retiré reste en base et revient s'il est réinscrit (avant : affichée, mais la saisie échouait).
4. **Une page commune aux trois tableaux** (`cloture/suivi.html`, `dossiers/static/js/suivi_cloture.js`), au nouveau thème, sans `<style>` ni style inline. **Tabulator 6.6.1 hébergé** (`dossiers/static/vendor/tabulator/`, licence MIT, ligne `sourceMappingURL` retirée), plus d'appel à unpkg. Apparence dans `theme.css` § 21. Cartes-filtres (archivés exclus, nombres renvoyés par la sauvegarde : `indicateurs_tableau`, même fonction que la page), filtre par nom ou n°, tri (règles de `tri.js`, couleurs dans l'ordre de la palette, blancs et vides en dernier dans les deux sens), palette appliquée à toute la plage sélectionnée, édition Entrée / Maj+Entrée / Échap, texte coupé par « … » et complet au survol (attribut `title`, pas de bulle Tabulator). **Collage contrôlé** : analyse et collage écrits pour la page (`lirePressePapiers`, `collerPlage`) ; jamais d'écriture dans les colonnes d'identité ; cases refusées comptées et signalées (« Enregistré · 1 case non collée… »). Protections gardées : `textContent`, version anti-conflit, file par ligne, retour arrière.
5. **`filtres.js`** : ne vise plus qu'un `<table>` (les cartes et le filtre d'un tableau Tabulator sont ignorés) ; nouvelle case dépendante `data-coche-si`. Toutes les cibles existantes sont des `<table>`.
6. **Pages des années** au nouveau thème : page unique « Années de clôture » (liste + création, année à 4 chiffres, année existante refusée par un message ; `cloture/create/` ouvert par un lien y mène), page d'une année (retour, liens vers les 3 tableaux, Juridique et ECF Oui/Non + Ajouter / Retirer, retrait de l'année, filtre), ajout de clients (cases Clôture / Juridique / ECF dépendantes, filtre ; lignes masquées envoyées).
7. Adresses : `/cloture/suivi/` (l'ancienne `tableau-experimental/` en 301, année gardée), `/cloture/suivi-ecf/` ; sauvegarde inchangée. Menu : Suivi Clôture, Juridique, ECF (`bouclier`) ; « Inscriptions clôture » → `cloture_home`.
8. **Supprimés** : `tableau_experimental.html`, `create.html`, colonne et liste « Statut général », bouton « Masquer les terminés », anciens noms `EXPERIMENTAL_COLUMNS`, `JURIDIQUE_COLUMNS`, `_experimental_status`.
9. Planche du thème : section 16 (palette + aide + badges, champ année, cases dépendantes). `docs/theme.md` § 5 (Tableau Tabulator, case dépendante, champ année) et § 7 ; `docs/refonte.md` (4.5a, 4.5b annoncée, `Client.module_cloture` pour la 4.8, repéré).
10. Tests : `cloture/test_phase_4_5a.py` (33 tests : colonnes et identité ECF, régime TVA, inscription, saisie refusée sans inscription, retrait avec le client, confirmations, année en double, année invalide, création ouverte par un lien, 301, adresses, page commune, sans année, statut « À faire », indicateurs, archivé, tri, ordre sans accents, menu, Tabulator hébergé, `filtres.js`, collage) ; `cloture/tests.py`, `test_actions_post.py` (actions de clôture ajoutées), `test_middleware_archive.py` (routes ECF), `test_ouverture_sans_ecriture.py` (ECF et pages des années), `tests.py` adaptés. **585 tests, tous passés** ; `check` et `makemigrations --check` propres.
11. **Pages inchangées hors de la demande** : HTML des 13 pages TVA, URSSAF, fiscalité et Suivi comptable comparé avant/après (même base) : identique hors du menu. Tableau de bord : seul le lien vers le Suivi Clôture change d'adresse.
12. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 78 vérifications, toutes bonnes, aucune erreur JavaScript. Palette (classe posée, aucun style, statut et cartes aussitôt), texte (double-clic, Entrée, Maj+Entrée, Échap, `<b>` affiché tel quel), rechargement, Ctrl+C d'une plage, Ctrl+V d'une plage 2×2, collage commencé sur Clôture (identité intacte, case signalée), collage au-delà de la dernière ligne (signalé), cartes (ligne gardée jusqu'au clic suivant, nombres), filtre sans accents et par n°, tri (nom, N°, Clôture dans les deux sens, couleurs), archivé (badge, non cliquable, saisie permise, exclu des nombres), sélection d'une plage après défilement horizontal, colonnes fixes opaques, lignes de 34 px, page sans débordement ni défilement, ECF (inscrits, régime, saisie, survol des en-têtes), Juridique, conflit entre deux onglets (ligne actualisée, rien écrasé), 301 ; années (création, doublon refusé, ajout avec cases dépendantes et filtre, Ajouter / Retirer avec confirmation annulée puis acceptée, avertissement de données, menu ECF actif). Trouvé et corrigé pendant l'essai : ligne de 35 px, libellé « Clôture » coupé par la flèche, badge vide visible, bulle flottante de Tabulator sur les en-têtes, message des cases refusées effacé par « Enregistré ».

**À vérifier à la main** : voir le résumé de session (liste donnée à Gerson).

**Suite** : 4.5b, clients archivés dans un second tableau replié (toute l'application).

## 2026-12-08 · Refonte, phase 4.4 (Suivi comptable)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée modifiée.

**Fait** (branche `refonte-phase-4-4`)
1. **Une seule page en tableau modifiable** (`liste_suivi_comptable`, `suivi/liste.html`, `dossiers/views/suivi.py`), nouveau thème, pleine largeur. Clients non archivés avec `module_saisie` ; valeurs du **dernier suivi** du client ; client sans suivi = ligne vide, la ligne `SuiviComptable` n'est créée (année en cours) qu'au premier enregistrement qui change une valeur. Colonnes : Statut | N° | Client (fixes 44/64/260) | Périodicité (libellé) | Forme jur. | Clôture | Régime TVA | Éch. TVA | MAJ compta | Dernier mois | Saisi par | Vérif. | CA actuel | Commentaire | Notes. Nombre de requêtes fixe (3 lectures : clients, derniers suivis, derniers régimes TVA ; avant : environ 2 par client).
2. **Point d'entrée `suivi_cellule`** (`suivi-comptable/cellule/`, `CELLULES_SUIVI`), mêmes contrôles que `fiscal_cellule` (cabinet seulement, client archivé refusé, conflit, audit) + client sans module refusé. Statut par palette des 3 icônes (`StatutSuivi` : comparé au statut affiché, écrit par `nouveau_statut`) ; MAJ compta (Date) ; Dernier mois (**nouveau type `Mois`** : 10/2026, 10/26, 102026, 1/2026, 10-2026, 10.2026, 10-26, 10.26 → « MM/AAAA ») ; Saisi par (texte 100, jamais rempli automatiquement) ; Vérif. (**nouveau type `Case`**, case 18 px marine, un clic enregistre) ; CA actuel (**option `centimes` de `Montant`** : « 12 345,50 » enregistré tel quel, affiché 12 346) ; Commentaire (texte 500).
3. Composant cellule : accroches `lire_ligne` / `ecrire_ligne` (`enregistrer_cellule`), attribut `data-cell-nav` (case et statut dans les flèches et Tab ; TVA et fiscalité inchangées), retours à la ligne Windows comparés comme ceux de la page (`Texte.normaliser` : plus de faux conflit sur un ancien commentaire sur plusieurs lignes).
4. **Cartes-filtres** (composant commun `filtres.js` : `data-filtre-carte`, `data-filtre-compte`) : Tous / Terminés / En cours / À faire, nombres mis à jour aussitôt (`indicateurs_suivi`, même fonction pour la page et la réponse), une ligne modifiée reste visible jusqu'au clic suivant.
5. **Tri** : nouvelle sorte `mois` (`valeur_tri`, `tri.js`) : « 10/2026 » → 2026-10, « 062026 » ou « 11/26 » après les mois dans les deux sens (l'essai a montré que « 11/26 » trié comme date passait pour un 26/11).
6. **Statut et CA lus sur le dernier suivi** (`derniers_suivis`, `dernier_suivi` dans `dossiers/statut_suivi.py`) : TVA, fiscalité, Franchise et exonérés (CA), hub client, tableau de bord (2 compteurs). `statut_suivi_comptable` et `statuts_suivi_comptable` n'ont plus de paramètre d'année.
7. **Supprimés** : vue `suivi_comptable`, `dossiers/suivi_comptable.html`, `SuiviComptableForm`, ancien gabarit de liste et ses 3 scripts, `dict_extras`. Anciennes adresses de la fiche → 301 vers la page. Liens du hub, de la fiche client et du menu vers la page. `periode_traitement` ajouté à la liste de la phase 5.
8. Palette ouverte dans la colonne Statut (44 px) : elle déborde sur le N° le temps du choix (`td.cell-centre`, `z-index: 2`), seule façon de la garder entière sans élargir la colonne.
9. Planche du thème : statut modifiable, mois, case à cocher, palette des statuts. `docs/theme.md` § 5, § 6, § 7 ; `docs/refonte.md`.
10. Tests : `dossiers/test_suivi_comptable.py` (31 tests : page, colonnes, dernier suivi, requêtes fixes, ouverture sans écriture, cartes, tri, chaque type de cellule, conflit, refus, hors cabinet, création au premier enregistrement seulement, rien de créé quand la valeur ne change pas, TVA, IS, hub, Franchise, tableau de bord, 301) ; `test_statut_suivi.py`, `test_ouverture_sans_ecriture.py`, `test_actions_post.py`, `test_theme.py`, `test_tva_franchise_exoneres.py`, `dossiers/tests.py` adaptés. **551 tests, tous passés** ; `check` et `makemigrations --check` propres.
11. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 74 vérifications + 6 pour la palette, toutes bonnes, aucune erreur JavaScript. Lignes de 34 px, colonnes fixes 44/64/260, page sans débordement, cartes sur une rangée ; ordre sans accents ; valeurs (périodicité en libellé, régime du dernier TVA, CA arrondi, dernier suivi 2025, valeurs mal écrites telles quelles) ; cartes (filtre, marquage, nombres aussitôt, ligne gardée jusqu'au clic suivant, filtre par nom combiné, pied) ; statut (souris, clavier, « À faire » sur « À faire » sans envoi, client sans suivi) ; chaque type de cellule (formats de mois, refus et valeur rétablie, centimes, 501 caractères, ancien commentaire sur 2 lignes) ; flèches et Tab sur la ligne ; rechargement ; tri (Dernier mois, CA, MAJ, Client, saisie sans déplacer la ligne) ; CA3M et IS : statut lu sur le dernier suivi.

**Suite** : 4.5 Clôture (Suivi Clôture, Juridique, années) : les cartes-filtres y resserviront.

## 2026-12-08 · Refonte, phase 4.3d (finitions de la phase 4.3)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée modifiée.

**Fait** (branche `refonte-phase-4-3d`, partie de `refonte-phase-4-3c` : la 4.3c n'était pas encore sur `origin/main`)
1. **Menu** : « Dossier permanent » quitte Fiscal > Fiscalité pour la section Clients, sous Archives (icône `dossier`, actif aussi sur `dp_saisie`). Ancien menu : le lien y était déjà dans Clients, état actif ajouté pour `dp_saisie`.
2. **Tri des colonnes** (nouveau composant commun `dossiers/static/js/tri.js`, gabarit `gestion/_tri.html`, CSS `.th-tri` / `.tri-fleche`) : simple clic, croissant puis décroissant, `aria-sort`, flèche ▲ / ▼, clavier. Valeur de tri `data-tri` posée par le serveur (`valeur_tri`, `ajouter_tri`, `dossiers/gestion_periodes.py`), recalculée après chaque enregistrement (événement `cellule:enregistree` de `cellule.js`) sans déplacer la ligne. Texte libre après les nombres et vides en dernier dans les deux sens (décision de Gerson). Le détail TVS suit sa ligne. Pages : CA3M, CA3T, CA12, Franchise et exonérés, URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes.
3. **« Masquer les déclarations traitées »** (`bouton_masquer_traitees`, gabarit commun `gestion/_masquer.html`, `tva_statuts.TRAITE`) : CA3M, CA3T, CA12, URSSAF mensuel et trimestriel, IS, CVAE ; période = celle des indicateurs (même index) ; masque Télétransmis, Accepté, Non concerné et archivés ; absent sans période. CFE : même bouton qu'avant (gabarit commun, HTML identique).
4. **Défilement automatique** (`data-defiler`, `periode_defilement`) : CA3M, CA3T, URSSAF mensuel et trimestriel, DES/DEB.
5. Planche du thème : tableau § 10 triable. `docs/theme.md` § 5 et § 7.
6. Tests : `dossiers/test_tri_masquer.py` (20 tests : règle de tri, libellés à date fixée 08/12, 15/07, 15/01, absence sans période, sortes et valeurs de tri, défilement) ; `test_theme.py` (menu) et 11 assertions d'en-tête adaptées (`test_impots`, `test_tva_ca3m`, `test_tva_ca3t_ca12`, `test_urssaf`, `test_tvs_desdeb_dividendes`). **523 tests, tous passés** ; `makemigrations --check` propre.
7. **Pages inchangées hors de la demande** : HTML des 12 pages (TVA, Franchise et exonérés, URSSAF, IS, CFE, CVAE, TVS, DES/DEB, Dividendes ; toutes les années de la base locale, 28 pages) comparé avant/après en retirant les seuls ajouts demandés (`data-tri`, `data-tri-type`, `data-defiler`, bouton de tri, `tri.js`, bouton « Masquer les déclarations traitées ») : seule autre différence, le lien Dossier permanent du menu.
8. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients, serveurs au 08/12/2026 et au 15/07/2026) : 122 vérifications, toutes bonnes, aucune erreur JavaScript. Tri croissant / décroissant sur N°, Client (accents : alpha, Bravo, …, Ébénisterie, Écho, Éclair, …, Zèbre), Échéance, Resp. (vides en dernier), montants (Janv., Acompte 1 de l'IS avec « N/A » et « ROLE » après les nombres), dates (Clôture, Date de paiement), textes (Commentaire, Responsable, références DES/DEB), Véhicules, Total CA12 ; tri au clavier ; saisie puis valeur de tri mise à jour sans déplacer la ligne (et total CA12) ; tri + filtre + masquer ensemble ; bons libellés et bonnes lignes masquées (CA3M, CA3T, CA12, URSSAF, IS, CVAE ; CFE inchangée) ; défilement de la CA3M vers novembre au 08/12 et vers juin au 15/07 ; détail TVS qui suit sa ligne ; page jamais défilée ni débordante.

**À vérifier à la main** : voir le résumé de session (liste donnée à Gerson).

**Suite** : 4.4 Suivi comptable.

## 2026-12-07 · Refonte, phase 4.3c (TVS, DES/DEB, Dividendes)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée modifiée. Les codes de `DIVIDEND_STATUTS` contiennent déjà ROUGE et NA.

**Fait** (branche `refonte-phase-4-3c`)
1. **TVS, DES/DEB, Dividendes dans `GESTIONS_FISCALES`** : même gabarit que l'IS, sans indicateurs (`periode_indicateur=None`), saisie par `fiscal_cellule`. Nouvelles sortes de `ColonneEnPlus` : `montant`, `montant_texte`, `montant_statut`, `date`, `date_statut`, `vehicules` ; périodes en texte + pastille (`texte_periodes`, DES/DEB) ; N‑1 calculé sur un total saisi (`total_champ`, TVS) ; seuil désactivable (`seuil=False`).
2. **Cellule Date** (`Date`, `analyser_date` dans `dossiers/cellule.py` ; `data-saisie="date"` dans `cellule.js`) : jj/mm/aaaa, j/m/aaaa, jj/mm/aa → 20aa ; vide permis ; date invalide refusée.
3. **TVS** : TVS N‑1 (saisi, sinon Total TVS de N‑1 en gris), Véhicules (résumé + « Détail »), Formulaire, Total TVS (saisi + pastille `statut_tvs`, `.col-total`). Détail déplié : un véhicule par ligne, 8 cellules modifiables (`sous_ligne`, `creer=False` : jamais recréé), résumé mis à jour aussitôt ; « Ajouter un véhicule » (crée la déclaration au besoin) et croix de suppression avec confirmation (`tvs_vehicule_ajouter`, `tvs_vehicule_supprimer`, POST, audit avec les données du véhicule supprimé) ; archivé en lecture seule. Plus de suppression/recréation de tous les véhicules.
4. **DES/DEB** : Responsable et Retour client (texte libre 255), Janvier à Décembre (référence + pastille), mois en cours mis en avant.
5. **Dividendes** : Nom, Montant (0 = vide ; effacer enregistre 0), Date de paiement, Année, 2777D et 2561 (date + pastille), **Commentaire** (décision de Gerson : 2 commentaires remplis dans la sauvegarde du 04/12). `statut_dividendes` ni affiché ni écrit.
6. **Adresses** : `tvs/gestion/`, `desdeb/gestion/`, `dividendes/gestion/` (`?annee=`) ; anciennes adresses de gestion et de saisie en 301 (404 si inconnue ou d'un autre module). Menu, ancien menu, « Modules fiscaux » mis à jour. Plus aucune route ne porte `client_module_id`.
7. **Composants communs** : ligne de détail dépliable (`.ligne-detail`, `.btn-deplier`, `data-deplier`), bouton icône `.btn-icone` (+ icône `croix`), formulaire à confirmer (`data-confirmer`), colonne souple avec largeur minimum (`.col-souple` + `--w`) ; `cellule.js` : flèches limitées au tableau de la cellule, valeur dépendante hors de la ligne (`data-dependant-ligne`).
8. **Supprimés** : 6 vues et 6 gabarits (saisie et gestion TVS, DES/DEB, Dividendes), `partials/statut_options.html` ; `partials/statut_badge.html` gardé (hub client). Paramètre d'année fiscale des liens du menu (`menu.py`), plus utilisé.
9. Tests : `dossiers/test_tvs_desdeb_dividendes.py` (38 tests) ; `test_ouverture_sans_ecriture.py`, `test_actions_post.py`, `test_middleware_archive.py`, `test_theme.py`, `test_urssaf.py` adaptés. **502 tests, tous passés** ; `check` et `makemigrations --check` propres.
10. **IS, CFE, CVAE, URSSAF, TVA inchangées** : HTML de 19 pages (IS, CFE, CVAE, URSSAF mensuel et trimestriel, CA3M, CA3T, CA12, Franchise et exonérés, toutes les années de la base locale) comparé avant/après : seule différence, les 3 liens TVS, DES/DEB, Dividendes du menu.
11. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 71 vérifications, toutes bonnes, aucune erreur JavaScript. TVS (N‑1 calculé, détail ouvert/fermé, double-clic, chiffre tapé, F2, Tab, Échap, flèches restant dans le détail, date 5/3/26, date invalide refusée et rétablie, montant « 150+250 », résumé mis à jour, Total « 391+413 » + pastille, filtre qui masque aussi le détail, ajout, suppression annulée puis confirmée, archivé en lecture seule, tableau sans défilement menu déplié), DES/DEB (responsable, référence + pastille au clavier, décembre mis en avant), Dividendes (0 vide, centimes refusés, 2777D date + pastille, commentaire) ; lignes de 34 px, colonnes fixes 44/64/260.

**Suite** : 4.4 Suivi comptable.

## 2026-12-07 · Refonte, phase 4.3b (IS, CFE, CVAE)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet. Aucune donnée modifiée.

**Fait** (branche `refonte-phase-4-3b`)
1. **`MontantTexte`** (`dossiers/cellule.py`) : montants des champs texte enregistrés tels que tapés (255 caractères, vide permis, conflit sur le texte). Lecture : nombre (« 1 234,00 € » → 1 234), calcul (« 391+413 » → 804, texte saisi au survol), texte libre (« N/A », « ROLE SUPP EN 2027 » : gris italique, non compté). Arrondi 0,50 vers le haut. Servira à la TVS.
2. **IS, CFE, CVAE dans `GESTIONS_FISCALES`** (`dossiers/views/fiscal_gestion.py`) : acomptes et solde = périodes (montant texte + pastille, sans initiales) ; colonnes en plus (`ColonneEnPlus`) : date de clôture, N‑1 / N‑2, textes, 1447C (texte + pastille), Commentaire (IS et CFE, 500 caractères) ; Total calculé, mis à jour aussitôt ; indicateurs sur la prochaine échéance (« Acceptées · Acompte 4 »). Même gabarit que l'URSSAF.
3. **N‑1 / N‑2** : valeur saisie (« 0 » et texte compris), sinon total calculé de l'année concernée, en gris ; effacer fait revenir le calcul. **Marque de seuil** : montant en gras 800 précédé d'un triangle d'alerte orange (seuils lus dans `SeuilFiscal`), saisie ou calcul.
4. **CFE** : bouton « Masquer les CFE acceptées » (composant commun de `filtres.js`), liste « statut du solde » retirée.
5. **Adresses** : `fiscal/is/gestion/`, `cfe/gestion/`, `cvae/gestion/` (`?annee=`) ; anciennes adresses et pages de saisie en 301 (404 si inconnue ou d'un autre module). Menu, ancien menu, « Modules fiscaux » et totaux du hub client (même calcul) mis à jour.
6. **Supprimés** : vues et 6 gabarits de saisie et de gestion IS, CFE, CVAE ; tags `seuil_style` et `seuil_depasse`. `total_is`, `total_cfe`, `total_cvae` ne sont plus ni lus ni écrits (suppression en phase 5).
7. **Composants communs** : `.cell-libre`, `.is-seuil` + `.seuil` (icône `alerte`, `gestion/_seuil.html`), texte + pastille, bouton `data-masquer-lignes` (`theme.css`, `docs/theme.md` § 5 et § 6, planche du thème).
8. Tests : `dossiers/test_impots.py` (47 tests) ; `test_urssaf.py`, `test_ouverture_sans_ecriture.py`, `test_middleware_archive.py`, `test_theme.py`, `dossiers/tests.py` adaptés. **467 tests, tous passés** ; `check` et `makemigrations --check` propres.
9. **TVA et URSSAF inchangées** : HTML de CA3M, CA3T, CA12, Franchise et exonérés, URSSAF mensuel et trimestriel (2 années) comparé avant/après : seule différence, les 3 liens IS, CFE, CVAE du menu.
10. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 79 vérifications, toutes bonnes, aucune erreur JavaScript. IS (« 391+413 », texte ouvert par une lettre, « 1 234,00 € », total et indicateurs aussitôt, N‑1 calculé puis remplacé puis effacé, marque de seuil saisie et calculée, 0 saisi, commentaire, archivé), CFE (« 416+416 » → 832, Masquer combiné au filtre, ligne acceptée qui ne disparaît pas sous le curseur, 1447C, commentaire long), CVAE (seuil 1 500, arrondi), URSSAF et CA3M (saisie inchangée) ; lignes de 34 px, colonnes fixes 44/64/260, page sans débordement.
11. **Retour de Gerson** (même push) : la pastille texte « SEUIL » devient une icône (triangle d'alerte plein 14 px, `--warn-strong`, point d'exclamation blanc), placée devant le montant ; montant en gras 800, calcul compris (gris). Essai Chrome refait : 81 vérifications, toutes bonnes (icône 14 px orange devant le montant, centrée sur le texte, gras 800 saisi et calculé, icône masquée pendant la saisie). Un client archivé n’affiche plus l’indication « double-clic » au survol.
12. **Colonne Total mise en évidence** (demande de Gerson, même push) : composant commun `.col-total` (fond `--neutral-soft` sur l'en-tête et les cellules, montant 700 marine, pas de vert ; survol de ligne visible, archivé grisé, total vide reste vide) sur IS, CFE, CVAE et « Total TVA année » de la CA12 (seule modification de la TVA : 2 classes dans le HTML de la CA12). Essai Chrome : 93 vérifications, toutes bonnes (mise à jour immédiate du total : style gardé). **468 tests, tous passés.**

**À savoir**
- Deux totaux CFE changent à l'écran : solde « 416+416 » → total 832 (416 € était enregistré) ; solde « ROLE SUPP EN 2027 » → total vide (« NaN € » était enregistré). Les anciens totaux restent en base.
- Commentaire CVAE : plus modifiable (jamais affiché, vide en production).

**Suite** : TVS, puis DES/DEB, Dividendes.

## 2026-12-07 · Refonte, phase 4.3a (URSSAF mensuelle et trimestrielle)

**Migration** : aucune (`makemigrations --check` : « No changes detected »). Aucun paquet.

**Fait** (branche `refonte-phase-4-3a`)
1. **Construction commune avec la TVA** : `dossiers/gestion_periodes.py` (périodes, période en cours, dernière période échue, cellules, indicateurs, colonnes modifiables, tri sans accents) et gabarits `gestion/_cellule.html` (déplacé de `tva/gestion/`), `_indicateurs.html`, `_legende.html`, `_palette.html`. `tva_gestion.py` et `tva/gestion/gestion.html` les utilisent.
2. **TVA identique** : HTML de CA3M, CA3T, CA12 et Franchise et exonérés (jeton CSRF mis à part) identique octet pour octet avant/après ; captures PNG de CA3M, CA3T, CA12 (1366 px, menu déplié et replié) identiques. Tests TVA inchangés et passés.
3. **Fiscalité** : `dossiers/views/fiscal_gestion.py` : `GESTIONS_FISCALES` (URSSAF Mensuel, URSSAF Trimestriel), `page_gestion_fiscale`, point d'entrée unique `fiscal_cellule` (`fiscal/gestion/cellule/`, réservé au cabinet par `acces.py`, client archivé refusé dans la vue). Gabarit `fiscal/gestion/periodes.html`.
4. **Pages URSSAF** : `urssaf/mensuel/` et `urssaf/trimestriel/` (`?annee=<id AnneeFiscale>`, année en cours par défaut sinon la dernière). Indicateurs sur la dernière période échue ; statut du suivi comptable, N°, Client ; montant + pastille par période, sans initiales ; 7 pastilles dont « Rejeté » ; tri par nom sans accents ; filtre.
5. **Anciennes adresses** (301) : `urssaf/…/<annee_id>/` → `?annee=` ; `urssaf/…/saisie/<cm_id>/` → page de l'année de l'inscription (404 si inconnue ou d'un autre module). Menu (`menu.py` et `base.html`) : liens sans année.
6. **Supprimés** : vues de saisie URSSAF et leur code (ajout de clients mort, `clients_disponibles`), les 4 gabarits `urssaf/*.html`, `URSSAFMensuelle.get_mensuels()`, `URSSAFTrimestrielle.get_trimestres()`. `TVADeclaration.get_mensuels()` gardée (hub client).
7. Tests : `dossiers/test_urssaf.py` (39 tests) ; `test_ouverture_sans_ecriture.py`, `test_actions_post.py`, `test_theme.py`, `test_middleware_archive.py` (commentaire) mis à jour. **422 tests, tous passés** (après le point 9) ; `check` et `makemigrations --check` propres.
8. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 32 vérifications, toutes bonnes, aucune erreur JavaScript. URSSAF mensuel (double-clic, Entrée, chiffre tapé, Tab, flèches dans la ligne et entre les lignes, Échap, centimes refusés et valeur rétablie, pastille à la souris et au clavier, rechargement) ; trimestriel (archivé en lecture seule, filtre sans accents, client archivé trouvé par le filtre, T4 saisi) ; CA3M et CA3T (saisie, initiales, pastille) ; lignes de 34 px, colonnes fixes 44/64/260 px, page sans débordement.

9. **Indicateurs mis à jour aussitôt** (demande de Gerson, même push) : sur l'URSSAF trimestriel, une pastille orange puis « Accepté » sur T3 ne changeait pas les indicateurs avant rechargement. Vérifié d'abord : **après rechargement, les chiffres étaient justes** (orange : attente +1, à faire -1 ; accepté : acceptées +1), donc pas de bogue de calcul. Désormais `tva_cellule` et `fiscal_cellule` renvoient les indicateurs de la page (`indicateurs_tva`, `indicateurs_fiscaux`, même règle `indicateurs_periodes`), et `cellule.js` met à jour les éléments `data-indicateur`. La page réutilise ses lignes déjà chargées (aucune lecture de plus à l'affichage) ; seuls les enregistrements relisent les inscriptions de l'année. HTML TVA : seule différence, les 4 attributs `data-indicateur`. Tests : `dossiers/test_indicateurs_immediats.py` (CA3M, CA3T, CA12, URSSAF mensuel et trimestriel : réponse = page rechargée, période des indicateurs, autre période, montant, refus et conflit sans indicateurs) ; 8 tests qui comparaient la réponse JSON entière retirent maintenant la clé `indicateurs` avant de comparer (`sans_indicateurs`). Essai Chrome (1366 px) sur CA3M, CA12 et URSSAF trimestriel : 13 vérifications bonnes, chiffres changés aussitôt et identiques après rechargement, aucune erreur JavaScript.

**À savoir**
- Pages URSSAF ouvertes au moment de la mise en production : l'ancien lien de saisie redirige vers la nouvelle page. Rien n'est perdu.
- Repéré, non corrigé (noté dans `docs/refonte.md`) : ligne CA3T vide dans le hub client (défaut antérieur) ; tri par nom de la TVA qui range les noms accentués après Z.

**Suite** : IS, CFE, CVAE, puis TVS, DES/DEB, Dividendes.

## 2026-12-04 · Refonte, phase 4.2c (Franchise et exonérés) : TVA terminée

**Migration** : aucune. Aucun paquet.

**Fait** (branche `refonte-phase-4-2c`)
1. Page unique « Franchise et exonérés » (`tva/gestion/franchise-exoneres/`) : deux cartes côte à côte, filtre commun, statut du suivi comptable et CA actuel lus en un nombre fixe de requêtes.
2. Composants communs : `.grid-cartes`, `.col-souple` / `.nom-badge` ; `filtres.js` accepte plusieurs tableaux pour un champ.
3. Menu (`menu.py` et ancien menu de `base.html`) : un seul lien, « Franchise et exonérés ». `tva/gestion/fr/` et `exo/` redirigent (301, `?annee=` gardé).
4. Supprimés : `tva_franchise`, `tva_exoneres`, `tva_gestion_fr`, `tva_gestion_exo`, leurs templates, `tva/partials/pastille_suivi.html` et son test, `clean_statut`, `TVA_ALLOWED_STATUTS`, `get_trimestriels`, `get_annuel`.
5. Tests : `dossiers/test_tva_franchise_exoneres.py` ; **376 tests, tous passés** ; `check` et `makemigrations --check` propres.
6. Essai dans Chrome sans interface (1366 px menu déplié et replié, puis 1000 px ; base jetable, faux clients) : cartes côte à côte sans défilement (l'une sous l'autre à 1000 px), filtre commun, filtres CA3M, CA3T et CA12 inchangés, libellé du menu sur une ligne, aucune erreur JavaScript.

**Suite** : 4.3 Fiscal et URSSAF.

## 2026-12-04 · Refonte, phase 4.2b (TVA CA3T et CA12, gabarit commun)

**Migration** : `dossiers/0031_tvadeclaration_initiales` (validée par Gerson). 7 `AddField` sur `TVADeclaration` : `user_t1` à `user_t4`, `user_acompte_1`, `user_acompte_2`, `user_solde` (CharField 3, vides). Rien d'autre : aucune donnée modifiée, rien de supprimé ni renommé.

**Fait** (branche `refonte-phase-4-2b`)
1. **Une seule construction pour CA3M, CA3T, CA12** : `REGIMES_TVA` (périodes, période mise en avant, règle d'indicateur, textes, colonnes en plus), `_page_gestion`, gabarit `tva/gestion/gestion.html` + `_cellule.html`. `ca3m.html`, `ca3t.html`, `ca12.html` remplacés. Validations « Valider les télétransmissions » par une fonction commune, comportement inchangé.
2. **CA3M identique** : HTML de la page (jeton CSRF mis à part) et captures PNG comparés avant/après, menu déplié et replié : identiques.
3. **CA3T** : T1 à T4 (montant + pastille + initiales), plus de colonne Total, trimestre en cours mis en avant, indicateurs sur le dernier trimestre échu (`dernier_trimestre_echu`).
4. **CA12** : TVA N‑1 (enregistrée, sinon calcul CA12 de l'année précédente en gris, 0 enregistré = pas de valeur), Acompte 1, Acompte 2, Solde en N+1, Total TVA année (recalculé après chaque saisie), Commentaire (500 caractères). Indicateurs sur la prochaine échéance, mois en cours compris (`prochaine_echeance_ca12`).
5. **Composant cellule** : valeurs dépendantes (`dependants`, `data-cell-dependant`), montant avec valeur calculée (`Montant(zero_vide=True)`, `data-cell-calcul`, `.cell-calcule`), `.col-largeur` ; rien n'est envoyé si le champ n'a pas changé (comparaison avec sa valeur de départ). Planche du thème complétée.
6. **Supprimés** : vues `tva_saisie_ca3t` et `tva_saisie_ca12`, leurs URL et exports, `dossiers/views/tva_saisie.py`, templates `tva/tva_saisie_ca3t.html`, `tva/tva_saisie_ca12.html`, `tva/partials/statut_badge_mini.html`. Liens hub client (« TVA (CA3T) », « TVA (CA12) ») et Modules TVA (« Voir la gestion CA3T / CA12 ») vers la page de gestion avec `?annee=<id TVAAnnee>` ; `menu.py` nettoyé.
7. **Middleware** : plus aucune route ne porte `tva_client_annee_id` ; `test_client_archive_toujours_bloque` vérifie `tva_historique_client` (seule page TVA attachée à un client).
8. Tests : `dossiers/test_tva_ca3t_ca12.py` (43 tests) ; `test_tva_ca3m.py`, `test_ouverture_sans_ecriture.py`, `test_middleware_archive.py`, `test_theme.py` adaptés. **363 tests, tous passés.** `makemigrations --check` (« No changes detected ») et `manage.py check` propres.
9. **Essai réel dans Chrome sans interface** (1366 px, menu déplié et replié, base jetable, faux clients) : 42 vérifications, toutes bonnes, aucune erreur JavaScript. CA3M (double-clic, Entrée, Tab, Échap, centimes refusés, palette, responsable), CA3T (saisie, palette au clavier, flèches, rechargement, T4 mis en avant), CA12 (total mis à jour aussitôt, N‑1 calculé / saisi / effacé, commentaire long non renvoyé, 501 caractères refusés, archivé en lecture seule), lignes de 34 px, page sans débordement.

**À savoir**
- Pages CA3T ou CA12 ouvertes au moment de la mise en production : l'ancienne page n'a pas de cellule ; un lien vers une page de détail renvoie une erreur 404. Recharger suffit.
- Laissés en place (hors liste des suppressions) : `clean_statut`, `TVADeclaration.get_trimestriels()` et `get_annuel()`, plus utilisés (noté dans `docs/refonte.md`).
- Suite : 4.2c (Franchise, Exonérés).

## 2026-12-04 · Refonte, phase 4.2a (TVA CA3M terminée, point d'entrée commun)

**Migration** : aucune.

**Fait** (branche `refonte-phase-4-2a`)
1. **Cellule texte** dans le composant commun. `cellule.js` : zone `data-cell-texte-zone`, même comportement que le montant (double-clic, Entrée, F2 ou une lettre tapée ; Entrée, Échap, Tab, clic ailleurs = enregistrer). Tab et les flèches parcourent montants et textes dans l'ordre de la ligne. `cellule.py` : descriptions `Montant`, `Statut`, `Texte` et `enregistrer()`. `theme.css` § 18 : `.cell-texte`, `.is-texte`. Exemple ajouté sur la planche du thème.
2. **Point d'entrée unique de la TVA** `tva_cellule` (`tva/gestion/cellule/`) : régime lu dans le module, colonnes déclarées dans `CELLULES_TVA` (CA3M seulement). Remplace `tva_ca3m_cellule` (vue et URL supprimées). Les vérifications restent les mêmes ; en plus, un régime non déclaré et une colonne inconnue sont refusés.
3. **Responsable modifiable** dans le tableau CA3M : 0 à 2 lettres, majuscules, vide permis. Messages : « 2 lettres maximum (ex. JB) », « lettres uniquement (ex. JB) ». Audit « TVA CA3M 2026, responsable : JB → MD ».
4. **Nom du client → fiche client** (non cliquable si archivé).
5. **Page de détail CA3M supprimée** : vue `tva_saisie_ca3m`, URL, templates `tva/tva_saisie_ca3m.html` et `tva/partials/statut_options_tva.html`. Les liens Modules TVA (« Voir la gestion CA3M ») et fiche client / hub (« TVA (CA3M) ») mènent à `tva_gestion_ca3m?annee=<id TVAAnnee>`. Menu, tests du middleware et d'ouverture sans écriture mis à jour.
6. Tests : responsable (création, majuscules, refus, effacement, 3 lettres remplacées, conflit, deux onglets, archivé, audit, seule cellule écrite), point d'entrée commun (régime non déclaré, module d'une autre année, colonne ou champ non déclarés), page (cellule Resp., lien fiche client, archivé sans lien, page de détail disparue), liens Modules TVA et hub (id de `TVAAnnee`, pas l'année).
7. **Essai réel dans Chrome sans interface** (1366 px, base jetable, faux clients) : 32 vérifications, toutes bonnes, aucune erreur JavaScript. Colonne Resp. à 56 px, lignes de 34 px, champ dans la cellule, refus avec valeur rétablie, ancienne valeur « ABC » remplacée, Tab, flèches, Échap, clic ailleurs (texte et montant), montants inchangés.

**À savoir**
- « Clic ailleurs enregistre » : comportement des montants **inchangé**, le texte fait exactement pareil (même code).
- Pages CA3M ouvertes au moment de la mise en production : leurs saisies partent vers l'ancienne adresse, refusées avec « réponse inattendue… rechargez la page », valeur rétablie. Rien n'est perdu.
- `test_client_archive_toujours_bloque` (`test_middleware_archive.py`) utilise maintenant `tva_saisie_ca3t` : à déplacer en 4.2b (noté dans `docs/refonte.md`).

## 2026-12-04 · Refonte, phase 4.1c (largeur et tableaux)

**Migration** : aucune. Retour d'usage de Gerson (écran 17 pouces, zoom 100 %).

**Fait** (branche `refonte-phase-4-1c`)
1. Pages de liste et de gestion sans largeur maximale ; seuls les formulaires (`is-form`) restent à 1180 px.
2. Tableaux : 12,5 px, montants et cellules sans gras (500), nom du client en 600, initiales en italique. Variables en tête de `theme.css`. Planche : montants en euros entiers.
3. Lignes de tableau de 34 px, saisie et palette comprises.
- 304 tests passés, `check` et `makemigrations --check` propres. Mesures dans Chrome (1366 et 1920 px, menu déplié et replié) : toutes les lignes font 34 px, la page ne déborde pas, colonnes fixes opaques.
- À savoir : le tableau CA3M fait environ 1 970 px (12 mois de 124 px), il défile donc encore à 1920 px.

## 2026-12-03 · Refonte, phase 4.1b (page CA3M et cellule modifiable)

**Migration** : aucune. Le push 4.1a (migration `dossiers/0030`) est en production et vérifié par Gerson.

**Fait** (branche `refonte-phase-4-1`, un commit par point)
1. **Composant « cellule modifiable »** : `dossiers/static/js/cellule.js` (générique, piloté par `data-`), `dossiers/cellule.py` (lecture du JSON, montants en euros entiers, conflit par la valeur affichée, création à la première saisie, initiales, audit), `theme.css` § 18, planche du thème (section 15). Petits composants communs ajoutés : `.select-inline` (sélecteur d'année), `.field-filtre` et `.table-empty` avec `dossiers/static/js/filtres.js` (filtre de lignes en direct, envoi automatique d'un sélecteur).
2. **Page de gestion CA3M** au nouveau thème (même URL, même nom de route) : statut du suivi comptable en 1re colonne (`statuts_suivi_comptable`, une requête), colonnes fixes, 12 mois sans Total, mois en cours, clients archivés grisés en lecture seule, tri échéance puis nom, 4 indicateurs, filtre, légende. Requêtes groupées (avant : 2 requêtes par client). Point d'entrée `tva_ca3m_cellule` (POST, JSON, CSRF). Codes et libellés des pastilles : `dossiers/tva_statuts.py`. Saisie CA3M : liste de statuts TVA avec « Rejeté » et « À faire » au lieu de « Blanc ».
3. Tests : `dossiers/test_tva_ca3m.py` (page, tri, indicateurs, archivés, chaque refus, conflit, deux onglets, formats des montants, création à la première saisie, GET sans écriture, CSRF, initiales, audit, saisie). Action ajoutée à `test_actions_post.py`, page et composant à la garde du thème. 301 tests, tous passés. `makemigrations --check` et `manage.py check` propres.
4. **Essai réel dans Chrome sans interface** (1366 px, base d'essai jetable, faux clients), 28 vérifications : saisie à la souris et au clavier (double-clic, Entrée, Tab, Échap, flèches, chiffre tapé), centimes refusés et valeur rétablie, palette à la souris et au clavier, conflit entre deux onglets, filtre, largeurs des colonnes fixes, aucune erreur JavaScript. Deux défauts trouvés et corrigés : une cellule atteinte au clavier pouvait rester cachée sous les colonnes fixes ; un clic de souris sur une pastille à moitié cachée tombait à côté.

**À savoir**
- La liste `partials/statut_options.html` sert aussi à 8 saisies fiscales et n'a pas « Rejeté » : non modifiée ici (voir `docs/refonte.md`, « Repéré pendant la phase 4.1b »).
- Le bouton « Valider les télétransmissions » garde son comportement (clients archivés compris, comme avant).

## 2026-12-03 · Refonte, phase 4.1a (statut du suivi comptable)

**Migration** : `dossiers/0030_suivicomptable_statut` (validée par Gerson). Ajoute `SuiviComptable.statut` (a_faire / en_cours / termine, défaut a_faire) et `statut_mois` (1er jour du mois où le statut a été posé). Reprise figée : case « terminée » → termine, sinon « en cours » → en_cours, sinon a_faire ; `statut_mois` = 01/12/2026 pour les statuts repris. Les anciennes cases `saisie_en_cours` / `saisie_terminee` restent en base, plus lues ni écrites.

**Fait** (branche `refonte-phase-4-1`)
- Règle commune `dossiers/statut_suivi.py` : `statut_suivi_comptable(client, annee)`, version groupée `statuts_suivi_comptable` (une requête), `statut_affiche(suivi)`, `compter_statuts`, `nouveau_statut`. Statut **mensuel** : posé un mois précédent, il s'affiche « À faire », quelle que soit l'année du suivi. Appliqué à la lecture, sans tâche programmée.
- Filtres de template `suivi_tags` (`statut_suivi`, `libelle_statut_suivi`, `classe_statut_suivi`) et composant `templates/composants/statut_suivi.html` (icône `.status`, `aria-label` et `title` « Suivi comptable : … ») pour les pages au nouveau thème (utilisé à partir de la 4.1b).
- Utilisent la règle commune : pastille des pages TVA (`tva/partials/pastille_suivi.html`, aussi Franchise et Exonérés), liste du suivi comptable (badge et filtre, « Non commencé » devient « À faire »), tableau de bord (indicateurs comptabilité et CA3M, « Non commencée » devient « À faire »), et la synthèse de la fiche client (`client_hub.html`, une colonne « Statut » à la place des deux cases).
- Fiche du suivi comptable : trois boutons radio À faire | En cours | Terminé (choix segmenté Bootstrap, en attendant la 4.3). Le statut est reposé pour le mois en cours seulement s'il diffère de celui **affiché** (on peut ainsi reposer « Terminé » ce mois-ci sur un « Terminé » du mois dernier).
- Bouton « Réinitialiser le suivi comptable » retiré des pages CA3M, CA3T et CA12 ; vue `reset_suivi_comptable` et sa route supprimées (devenues inutiles avec la règle mensuelle).
- Tests : `dossiers/test_statut_suivi.py` (migration et ses 4 combinaisons, règle mensuelle, version groupée, fiche, liste, pastilles, composant, tableau de bord, route disparue). 262 tests, tous passés. `makemigrations --check` et `manage.py check` propres.

**À savoir**
- Après la mise en production, les statuts repris s'affichent jusqu'au 31/12/2026, puis « À faire » à partir de janvier 2027 (règle mensuelle).
- Restent avec « Non commencé », hors sujet de ce push : le Suivi Clôture (statut général, phase 4.5), la saisie du Dossier permanent et la légende TVA du tableau de bord.

## 2026-12-03 · Refonte, phase 3 (base du thème)

**Migration** : aucune.

**Fait** (branche `refonte-phase-3`, un commit par point)
1. Police Manrope (variable, latin et latin-ext, licence OFL) dans `dossiers/static/fonts/`, `@font-face` local avec `font-display: swap`. `docs/theme.md` (fourni par Gerson) ajouté au dépôt.
2. `dossiers/static/css/theme.css` : sommaire, variables, base, mise en page, un bloc par composant de `docs/theme.md` § 5. Couleurs uniquement dans `:root` (test). Section « cellule modifiable » réservée. Ajoutés comme composants communs (et documentés) : messages `.notice`, icônes `.icon`, échantillons `.swatch`.
3. Layout `templates/layout/app.html` sans Bootstrap. Menu défini une seule fois dans `cabinet_compta/menu.py`, filtré par `acces.peut_ouvrir`, élément actif côté serveur, trois variantes. Menu rétractable (localStorage). Barre du haut : recherche client, Notes, Tâches avec compteur, utilisateur, déconnexion en POST. Icônes SVG maison : `{% icone "nom" %}`.
4. Page `/admin-panel/theme/` (superutilisateur, vérifié dans la vue), lien « Planche du thème » dans l'administration. Contrôlée par captures dans Chrome sans interface à 1366 px, menu déplié et replié.
5. Règle 11 « Thème unique » dans `CLAUDE.md`.
6. Test de garde : `cabinet_compta/test_theme.py` (style, `<style>`, couleurs, Bootstrap, classes absentes de `theme.css`).
7. Libellé « LAB/Maintien » dans le Suivi Clôture (clé inchangée).
- Ajouts demandés avant le push : `.gitignore` n'ignore plus que `/static/` ; menu du cabinet en sous-menus dépliables (Déclarations TVA, Fiscalité avec le Dossier permanent, URSSAF, Paie, Facturation, Gestion annuelle), groupe de la page active ouvert, clic sur un groupe du menu replié = menu déplié et groupe ouvert. Vérifié par captures, déplié et replié.
- Plan de la phase 4 noté dans `docs/refonte.md`.
- Aucune page existante modifiée, sauf le lien ajouté dans le tableau de bord d'administration.
- Tests : 239, tous passés. `makemigrations --check` et `manage.py check` propres.

**À savoir**
- Les fichiers sont dans `dossiers/static/` (servis à `/static/…`), car `static/` à la racine est `STATIC_ROOT`. Le `.gitignore` ignorait tout dossier `static/` : il n'ignore plus que `/static/` (demande de Gerson).
- Devenus visibles, jamais commités : `cloture/static/cloture/js/table_filters.js` (utilisé nulle part) et `dossiers/static/js/table-sort.js` (chargé par `base.html`, donc absent en production). Décision de Gerson : les deux supprimés du poste, ligne retirée de `base.html`, tri des colonnes noté en phase 4.
- `docs/theme.md` reprend des noms de classes de Bootstrap (`.btn-primary`, `.badge`, `.card`, `.table`) : la garde interdit donc les classes Bootstrap que `theme.css` ne définit pas, et toute classe absente de `theme.css`.

## 2026-12-03 · Refonte, phase 2c, push 3 (suppression des anciens modèles de clôture)

**Migration** : `cloture/0015_supprimer_anciens_modules` (validée par Gerson). Uniquement des `DeleteModel` : ModuleRevision, ModulePlaquettesLiasse, ModuleCA12, ModuleISCI, ModuleDeclarations, ModuleMission, ModuleJuridique, avec leurs données. Irréversible.

**Fait** (branche `refonte-phase-2c-push3`)
- Anciens modèles et `ClotureStatus` retirés de `cloture/models.py`. Conservés : `ClotureAnnee`, `ClotureExperimentaleLigne`, `ClotureExperimentaleCellule`.
- Essai sur une copie de la base locale : 7 tables supprimées, nombres de lignes des tables conservées identiques.
- Test du bug TVS adapté (il créait une fiche Révision) : même piège avec un client, une inscription fiscale et une inscription TVA archivés.
- Note phase 4 sur les notes corrigée : notes personnelles, commentaires de la fiche client et du suivi comptable partagés (échappés, vérifié).
- Tests : 208, tous passés. `makemigrations --check` et `manage.py check` propres.

**Phase 2c terminée** après ce push.

## 2026-12-03 · Refonte, phase 2c, push 2 (anciens modules de clôture, bug TVS)

**Migration** : aucune.

**Fait** (branche `refonte-phase-2c-push2`, partie de `refonte-phase-2c-archivage`)
- Bug TVS : `ClientArchiveMiddleware` lisait le `module_id` des pages d'ajout de clients (module fiscal ou TVA) comme l'id d'une fiche Révision de clôture. Si cette fiche appartenait à un client archivé, l'ajout était refusé et ce client perdait `module_paie`. Le client n'est plus déduit que de `client_id`, `tva_client_annee_id` et `client_module_id` ; routes concernées figées dans `cabinet_compta/test_middleware_archive.py`, avec un test qui reproduit le bug.
- Code supprimé : vues, routes, templates, admin et templatetags de Révision, Plaquettes/Liasse, CA12, IS/CI, Déclarations, Mission, ancien Juridique et vue globale. L'inscription d'un client ne crée plus d'anciennes fiches. `/cloture/juridique/` redirige vers le nouveau Juridique.
- Modèles gardés jusqu'au push 3. grep : plus aucune référence hors `cloture/models.py`, migrations et tests.
- Faille corrigée (demande de Gerson) : le texte des cellules du Suivi Clôture et du Juridique était inséré comme du HTML. Vérifié dans Chromium sans interface : un `<img onerror=…>` s'exécutait avec l'ancien template, s'affiche tel quel avec le nouveau. Test ajouté. Inventaire des autres cas dans `docs/refonte.md`.
- Même faille corrigée dans `seuil_style` (montants N-1/N-2 des pages de gestion IS, CFE, CVAE) : texte non numérique échappé, montants et icône de seuil identiques à avant. Tests vérifiés sur l'ancien code (échec) et le nouveau (réussite).
- Notes client : visibles par leur seul auteur. Refonte des notes (nettoyage du HTML si partage) et suppression du code mort du tableau de bord notées en phase 4.
- Tests : 208, tous passés. `makemigrations --check` et `manage.py check` propres.

## 2026-12-03 · Refonte, phase 2c, push « archivage » (clients archivés en clôture)

**Migration** : `dossiers/0029_client_date_archivage` (validée par Gerson). Ajoute `Client.date_archivage` et met la date conventionnelle 03/12/2026 aux clients déjà archivés. Ne touche que ce champ, et seulement pour `archive=True`.

**Fait** (branche `refonte-phase-2c-archivage`)
- `Client.save()` pose la date du jour à l'archivage et la vide à la restauration. Date en lecture sur la fiche d'un client archivé et dans `/admin/`, jamais en saisie.
- Suivi Clôture et Juridique : un client archivé reste visible (grisé, mention « Archivé ») jusqu'à l'année de son archivage incluse, puis disparaît. Saisie autorisée tant qu'il est visible.
- Tests : 200, tous passés (dont la migration). `makemigrations --check` et `manage.py check` propres.

## 2026-12-03 · Refonte, phase 2c, push 1 (nouveau Juridique et Suivi Clôture)

**Migration** : `cloture/0014_ligne_tableau` (validée par Gerson). Champ `tableau` (« cloture » / « juridique », défaut « cloture » aussi en base) sur `ClotureExperimentaleLigne`, unicité passée à (clôture, client, tableau). Les lignes existantes deviennent « cloture ». Aucune donnée supprimée.

**Fait** (branche `refonte-phase-2c`, un commit par point)
- Un seul moteur (vue, template, sauvegarde) pour deux tableaux. Colonnes par tableau dans `cloture/views.py` (`TABLEAUX`). La sauvegarde refuse une colonne hors du tableau, une saisie juridique sans inscription, et tout client archivé (le middleware ne lit pas le corps JSON).
- Nouveau Juridique : `/cloture/suivi-juridique/` (`suivi_juridique`), colonnes Juridique fait, Envoi client, Retour client, Envoi greffe, Validation greffe. Inscription par les boutons « Ajouter / Retirer le juridique » de la page d'une année (et la case du formulaire d'ajout) : une ligne vide est créée. Les anciennes fiches `ModuleJuridique` ne sont ni reprises ni lues.
- « Tableau expérimental » devient « Suivi Clôture » (titre, menu, `/admin/`). Sous-titre et badge « Prêt » retirés.
- Menu Clôture : « Suivi Clôture » et « Juridique ». Les anciennes pages restent accessibles par leur adresse.
- Tests : 190, tous passés. `makemigrations --check` et `manage.py check` propres.

**Reste à faire** : push 2 (suppression du code des anciens modules, middleware, bug TVS), puis push 3 (migration de suppression).

## 2026-12-03 · Refonte, phase 2b, push B (découpage)

**Migration** : aucune.

**Fait** (branche `refonte-phase-2b`, un commit par point)
- Plus de « None » dans le commentaire d'un nouveau suivi comptable ni dans N-1 et N-2 (gestion IS, CFE, CVAE).
- `dossiers/models.py`, `dossiers/views.py`, `paie/views_cabinet.py` et `facturation_sociale/views.py` deviennent des packages par domaine. Code déplacé, pas modifié : chaque classe et fonction comparée à l'originale, identique.
- `dossiers/urls.py` : sections commentées. Les 186 routes (chemin, nom, vue) sont identiques et dans le même ordre.
- `paie/templatetags/custom_tags` renommé `paie_tags` ; celui de `dossiers`, jamais atteint, supprimé. `manage.py check` ne signale plus rien.
- Tests : 174, tous passés. `makemigrations --check` propre.

**Reste à faire** : pousser le push B après vérification, puis phase 2c (clôture).

## 2026-12-01 · Refonte, phase 2b, push A2 (rien en base à l'ouverture)

**Migration** : aucune.

**Fait** (branche `refonte-phase-2b`)
- Boutons passés en POST dans un tableau : couleur d'avant rétablie. Cause : `.table a { color: #000 !important }` (`base.css`) s'applique aux liens, pas aux boutons.
- 24 pages ne créent et ne modifient plus rien à l'ouverture (`dossiers/brouillon.py`). La ligne est créée à « Enregistrer ».
- Pages de gestion : un client sans déclaration apparaît avec une ligne vide et des statuts « blanc ».
- Ouvrir la saisie d'un salarié dans un mois validé ne dévalide plus le mois.
- Tests : `cabinet_compta/test_ouverture_sans_ecriture.py`. Suite complète : 172 tests, tous passés. `makemigrations --check` propre.

**Reste à faire** : push B (découpage), puis phase 2c (clôture).

## 2026-12-01 · Refonte, phase 2b, push A1 (actions en POST et bugs)

**Migration** : aucune.

**Fait** (branche `refonte-phase-2b`)
- 22 actions qui modifiaient la base par un simple lien passent en POST : formulaire, jeton CSRF, confirmation pour les suppressions, les restaurations et les validations par le client. Les 3 `tva_valider_*`, qui plantaient en GET, aussi.
- Vues appelées par rien supprimées : `supprimer_client`, `archiver_client`, `delete_tag`, `subtask_delete`, `suivi_comptable_formulaire`, `suivi_comptable_save`, `test_email`, plus `dashboard.js` et le template.
- `ClientArchiveMiddleware` : exception pour `restaurer_client` (sinon plus aucune restauration possible), écriture limitée à `module_paie`.
- Valider un mois déjà validé (page client) ne fait plus rien : ni notification ni e-mail en double.
- Bugs : recherche vide, bouton « ✓ Lu » du tableau de bord, `client_detail` dans l'historique TVA.
- Tests : `cabinet_compta/test_actions_post.py`. Suite complète : 154 tests, tous passés. `makemigrations --check` propre.

**Reste à faire** : push A2 (ne rien créer à l'ouverture des pages), puis push B (découpage), puis phase 2c (clôture).

## 2026-12-01 · Refonte, phase 2a (restes de la phase 1, modèles vides)

**Fait, push 1 : code** (branche `refonte-phase-2a`, aucune migration)
- Anciennes routes TVA supprimées, y compris `tva_ca3t_popup` et `tva_ca3t_save` (système actuel) : aucune page ne les appelait, et ouvrir `tva_ca3t_save` par un simple lien effaçait T1 à T4.
- `notes_list.html` et la commande `import_clients` supprimés.
- `paie/client/mois_verrouille.html` créé, testé pour le client et le cabinet.
- Code lié aux modèles vides supprimé : pages TVA et IS d'un client, ancienne clôture (`/dossiers/cloture/`), formulaires, templates, CSS Kanban, `tva_admin.js` et `.css`.
- `cloture_context` retiré de `settings.py` : il lisait l'ancienne table de clôture à chaque page, pour rien.
- Export : permissions sur des modèles supprimés retirées du fichier, nombre affiché sur « État des données ».
- Tests : 135, tous passés. `makemigrations --check` propre.

**Push 2 : migration** `dossiers/0028_supprimer_modeles_vides` (branche `refonte-phase-2a-migration`, accord de Gerson) : 10 `DeleteModel`, rien d'autre. Irréversible. À pousser seulement après avoir vérifié le push 1 en ligne et téléchargé une sauvegarde. Essayée sur SQLite, pas sur un vrai PostgreSQL.

**Reste à faire** : phase 2b, en commençant par les vues qui modifient la base sur un GET et les deux bugs notés dans `docs/refonte.md`.

## 2026-12-01 · Refonte, phase 1 (nettoyage sûr)

**Migration** : `dossiers/0027_masquer_mots_de_passe_audit` masque les mots de passe et jetons CSRF des anciennes lignes du journal d'audit. Irréversible.

**Fait** (branche `refonte-phase-1`, un commit par point)
- Lien « État des données » déplacé du menu vers le tableau de bord d'administration.
- Pages et menu du Kanban supprimés, modèles et données conservés.
- Doublons de fonctions, imports, variables et vues mortes supprimés (ruff installé dans le venv seulement).
- Anciennes pages `/tva/ca3m/`, `/tva/ca3t/`, `/tva/ca12/` supprimées.
- 21 templates orphelins et `tva_placeholder.html` supprimés.
- `check_columns.py`, `_init_py`, `render.yaml`, `base old.css`, `periodicite.csv` et la commande `importer_periodicite` supprimés ; `data/clients.csv` retiré du suivi git.
- Tests : 125, tous passés. `makemigrations --check` propre.

**Reste à faire**
- Après la mise en production : vérifier que « État des données » affiche 0 mot de passe.
- Voir « Repéré pendant la phase 1 » dans `docs/refonte.md`.
- Phase 2 : découpage.

## 2026-11-30 · Refonte, phase 0 (fondations)

**Fait**
- `CLAUDE.md` complété (règles de la refonte) et commité pour la première fois. Vérifié : aucun mot de passe, clé, adresse de serveur ni identifiant.
- `docs/refonte.md` et ce journal créés.
- Page « État des données » (`/admin-panel/etat-donnees/`), avec l'encadré « Journal d'audit » et le lien dans le menu des superutilisateurs.
- Export de sauvegarde `.json.gz`, mots de passe du journal masqués dans le fichier.
- `administration/__init__.py` ajouté (vide) : sans lui, les tests de l'app n'étaient pas lancés.
- Tests : `administration/tests.py` (9 tests). Suite complète : 122 tests, tous passés.

**Migration** : aucune.

**À savoir**
- Les connexions sont enregistrées dans le journal **sans utilisateur**. Le nombre « d'utilisateurs concernés » peut donc être inférieur à la réalité.

**Reste à faire**
- Après la mise en production : vérifier la page, télécharger une sauvegarde, essayer de la recharger en local.
- Phase 1, en commençant par le nettoyage des mots de passe du journal (accord requis).
