// Suivi Clôture, Juridique, ECF : tableau Tabulator commun (phase 4.5a).
// Page : cloture/templates/cloture/suivi.html ; données : json_script
// « donnees-cloture » (cloture/views.py, _afficher_tableau). Mode d'emploi :
// docs/theme.md § 5 « Tableau Tabulator » et § 7.
//
// Règles gardées de l'ancien tableau :
// - SÉCURITÉ : Tabulator insère comme du HTML une chaîne renvoyée par un
//   formatteur. Tous les formatteurs renvoient donc un élément dont le texte est
//   posé par textContent : un texte saisi ou collé (« <script> ») s'affiche tel
//   quel, sans jamais être interprété.
// - Version anti-conflit : chaque envoi porte la version de la ligne ; si la
//   base a changé (409), la ligne est remplacée par celle du serveur.
// - Une file d'enregistrement par ligne : les envois d'une ligne partent l'un
//   après l'autre, chacun avec la version rendue par le précédent.
// - Retour arrière : en cas d'erreur, la cellule reprend sa valeur précédente
//   (si aucune modification plus récente ne l'a remplacée entre-temps).
//
// Clients archivés (4.5b) : second tableau Tabulator (D.archives), dans le
// <details> « Clients archivés » sous le tableau principal. Même code pour les
// deux (creerTableau) : colonnes, formatteurs, version, file, collage. Il est
// créé à la première ouverture (un tableau créé caché aurait une largeur de 0)
// et redessiné à chaque ouverture suivante. La palette s'applique au tableau
// où l'on a cliqué en dernier, seul à montrer sa sélection (.tab-inactif sur
// l'autre) ; Ctrl+C / Ctrl+V suivent le tableau qui a le clavier : jamais de
// couleur ni de collage d'un tableau à l'autre. Les
// cartes-filtres ne comptent et ne filtrent que le tableau principal ; le
// filtre par nom vise les deux (titre « Clients archivés (2 sur 5) »).
(function () {
    "use strict";

    var source = document.getElementById("donnees-cloture");
    var element = document.getElementById("tableau-cloture");
    if (!source || !element || typeof Tabulator === "undefined") {
        return;
    }
    var D = JSON.parse(source.textContent);
    D.archives = D.archives || [];
    var CLES_SUIVI = D.colonnes.map(function (c) { return c.cle; });
    var EST_SUIVI = {};
    CLES_SUIVI.forEach(function (cle) { EST_SUIVI[cle] = true; });
    var CLASSES_COULEUR = Object.keys(D.classes).map(function (code) { return D.classes[code]; })
        .filter(Boolean);
    // Ordre de tri des couleurs = ordre de la palette ; « none » (blanc) en dernier.
    var RANG_COULEUR = {};
    D.couleurs.forEach(function (code, rang) { RANG_COULEUR[code] = rang; });

    var indicateur = document.getElementById("indicateur-enregistrement");
    var compte = document.getElementById("compte-clients");
    var vide = document.getElementById("tableau-vide");
    var champFiltre = document.getElementById("filtre-clients");
    var blocArchives = document.getElementById("archives-cloture");
    var elementArchives = document.getElementById("tableau-cloture-archives");
    var compteArchives = document.getElementById("compte-archives");
    var videArchives = document.getElementById("tableau-archives-vide");
    var cartes = Array.prototype.slice.call(
        document.querySelectorAll('button[data-filtre-carte="tableau-cloture"]'));

    // ------------------------------------------------------------------
    //   Outils
    // ------------------------------------------------------------------

    function simplifier(texte) {
        return String(texte || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").trim();
    }

    function jeton() {
        var trouve = document.cookie.match(/(?:^|; )csrftoken=([^;]*)/);
        return trouve ? decodeURIComponent(trouve[1]) : "";
    }

    // Badge d'enregistrement : ok, wait, bad, neutral (classes du thème)
    function annoncer(message, etat) {
        indicateur.textContent = message;
        indicateur.className = "badge " + etat;
        indicateur.hidden = false;
    }

    function texteSeul(valeur, classe) {
        var span = document.createElement("span");
        span.className = classe || "tab-texte";
        span.textContent = valeur == null ? "" : String(valeur);
        return span;
    }

    // ------------------------------------------------------------------
    //   Formatteurs (jamais de chaîne : un élément rempli par textContent)
    // ------------------------------------------------------------------

    function formatStatut(cell) {
        var data = cell.getRow().getData();
        var statut = D.statuts[data.statut_code] || D.statuts.non_commence;
        var icone = document.createElement("span");
        icone.className = "status " + statut.classe;
        icone.setAttribute("role", "img");
        icone.setAttribute("aria-label", D.titre + " : " + statut.libelle);
        icone.title = D.titre + " : " + statut.libelle;
        return icone;
    }

    function formatIdentite(cell) {
        var valeur = cell.getValue();
        cell.getElement().title = valeur || "";
        return texteSeul(valeur);
    }

    function formatClient(cell) {
        var data = cell.getRow().getData();
        var bloc = document.createElement("span");
        bloc.className = "nom-badge";
        var nom;
        if (data.url) {
            nom = document.createElement("a");
            nom.href = data.url;
        } else {
            nom = document.createElement("span");
        }
        nom.className = "nom-badge-nom";
        nom.textContent = data.client;
        bloc.appendChild(nom);
        cell.getElement().title = data.client;
        return bloc;
    }

    function poserCouleur(cell, couleur) {
        var el = cell.getElement();
        el.classList.add("cell-color");
        CLASSES_COULEUR.forEach(function (classe) { el.classList.remove(classe); });
        if (D.classes[couleur]) {
            el.classList.add(D.classes[couleur]);
        }
    }

    function formatSuivi(cell) {
        var data = cell.getRow().getData();
        var texte = cell.getValue() || "";
        poserCouleur(cell, data.colors[cell.getField()] || "none");
        // Texte complet au survol (une cellule coupe par « … » et n'affiche
        // qu'une ligne).
        cell.getElement().title = texte;
        return texteSeul(texte.replace(/\s*\n\s*/g, " "));
    }

    // ------------------------------------------------------------------
    //   Éditeur de texte : Entrée enregistre, Maj+Entrée va à la ligne,
    //   Échap annule. Un texte sur plusieurs lignes est gardé tel quel.
    // ------------------------------------------------------------------

    function editeurTexte(cell, onRendered, success, cancel) {
        var zone = document.createElement("textarea");
        zone.className = "tab-editeur";
        zone.value = cell.getValue() || "";
        zone.setAttribute("aria-label", "Texte de la cellule");
        var fini = false;
        function valider() {
            if (!fini) {
                fini = true;
                success(zone.value);
            }
        }
        onRendered(function () {
            zone.focus();
            zone.select();
        });
        zone.addEventListener("blur", valider);
        zone.addEventListener("keydown", function (evenement) {
            if (evenement.key === "Enter" && !evenement.shiftKey) {
                evenement.preventDefault();
                valider();
            } else if (evenement.key === "Escape") {
                evenement.preventDefault();
                fini = true;
                cancel();
            }
            evenement.stopPropagation();
        });
        return zone;
    }

    // ------------------------------------------------------------------
    //   Tri : mêmes règles que static/js/tri.js. Groupe 0 = valeur ordonnée,
    //   1 = texte libre (colonne de nombres ou de dates), 2 = vide.
    //   Vides et textes libres après, dans les deux sens.
    // ------------------------------------------------------------------

    var COMPARER = new Intl.Collator("fr", {sensitivity: "base", numeric: true}).compare;
    var NOMBRE = /^-?\d+(\.\d+)?$/;
    var DATE_TRI = /^(\d{4}-)?\d{2}-\d{2}$/;

    function cle(valeur, sorte) {
        if (valeur === "" || valeur == null) {
            return {groupe: 2, valeur: ""};
        }
        if (sorte === "nombre") {
            return NOMBRE.test(valeur) ? {groupe: 0, valeur: parseFloat(valeur)} : {groupe: 1, valeur: valeur};
        }
        if (sorte === "date") {
            return DATE_TRI.test(valeur) ? {groupe: 0, valeur: valeur} : {groupe: 1, valeur: valeur};
        }
        return {groupe: 0, valeur: valeur};
    }

    function comparer(a, b, sorte) {
        if (a.groupe === 2) {
            return 0;
        }
        if (a.groupe === 0 && (sorte === "nombre" || sorte === "couleur")) {
            return a.valeur - b.valeur;
        }
        if (a.groupe === 0 && sorte === "date") {
            return a.valeur < b.valeur ? -1 : (a.valeur > b.valeur ? 1 : 0);
        }
        return COMPARER(String(a.valeur), String(b.valeur));
    }

    // Tabulator inverse lui-même le résultat en tri décroissant : l'écart de
    // groupe est donc compensé (sens) pour garder les vides en dernier.
    function trieur(lire, sorte) {
        return function (_a, _b, ligneA, ligneB, _colonne, sens) {
            var ca = lire(ligneA.getData());
            var cb = lire(ligneB.getData());
            if (ca.groupe !== cb.groupe) {
                return (ca.groupe - cb.groupe) * (sens === "desc" ? -1 : 1);
            }
            return comparer(ca, cb, sorte);
        };
    }

    function trieurIdentite(champ, sorte) {
        return trieur(function (data) { return cle(data.tri[champ], sorte); }, sorte);
    }

    function trieurCouleur(champ) {
        return trieur(function (data) {
            var couleur = data.colors[champ] || "none";
            return couleur === "none" ? {groupe: 2, valeur: ""} : {groupe: 0, valeur: RANG_COULEUR[couleur]};
        }, "couleur");
    }

    // ------------------------------------------------------------------
    //   Colonnes
    // ------------------------------------------------------------------

    // Texte complet de chaque en-tête, posé en attribut title (tableBuilt)
    var SURVOLS = {};
    D.identite.concat(D.colonnes).forEach(function (c) { SURVOLS[c.cle] = c.survol; });

    // Colonnes d'un tableau : construites pour chacun (Tabulator garde ses définitions).
    function construireColonnes() {
        var colonnes = D.identite.map(function (c) {
            var colonne = {
                title: c.libelle, field: c.cle, frozen: true, width: c.largeur,
                resizable: false, cssClass: "tab-identite tab-" + c.cle,
                formatter: formatIdentite, headerSort: Boolean(c.tri),
                clipboard: true,
            };
            if (c.cle === "statut") {
                colonne.formatter = formatStatut;
                colonne.hozAlign = "center";
                colonne.title = "";
            } else if (c.cle === "client") {
                colonne.formatter = formatClient;
            } else if (c.cle === "numero") {
                colonne.hozAlign = "right";
            }
            if (c.tri) {
                colonne.sorter = trieurIdentite(c.cle, c.tri);
            }
            return colonne;
        });
        var derniere = colonnes[colonnes.length - 1];
        derniere.cssClass += " tab-identite-fin";

        D.colonnes.forEach(function (c) {
            colonnes.push({
                title: c.libelle, field: c.cle, minWidth: 110, maxInitialWidth: 180,
                cssClass: "tab-suivi", formatter: formatSuivi, editor: editeurTexte,
                sorter: trieurCouleur(c.cle), headerSortStartingDir: "asc",
            });
        });
        return colonnes;
    }

    // ------------------------------------------------------------------
    //   Enregistrement
    // ------------------------------------------------------------------

    var files = new Map();      // file d'enregistrement par ligne
    var numeros = new Map();    // dernière modification de chaque cellule
    var enCours = 0;
    // Cases refusées d'un collage : signalées avec le résultat de
    // l'enregistrement (le badge ne les efface pas).
    var avertissement = "";

    function rafraichir(row) {
        row.reformat();
    }

    function majIndicateurs(nombres) {
        if (!nombres) {
            return;
        }
        document.querySelectorAll("[data-indicateur]").forEach(function (el) {
            if (Object.prototype.hasOwnProperty.call(nombres, el.dataset.indicateur)) {
                el.textContent = String(nombres[el.dataset.indicateur]);
            }
        });
    }

    function enregistrer(row, colonne, texte, couleur, avant) {
        var id = row.getData().client_id;
        var cleCellule = id + ":" + colonne;
        var numero = (numeros.get(cleCellule) || 0) + 1;
        numeros.set(cleCellule, numero);
        enCours += 1;
        annoncer("Enregistrement…", "wait");
        var precedent = files.get(id) || Promise.resolve();
        var suivant = precedent.catch(function () { return undefined; }).then(function () {
            return fetch(D.url_sauvegarde, {
                method: "POST",
                credentials: "same-origin",
                headers: {"Content-Type": "application/json", "X-CSRFToken": jeton()},
                body: JSON.stringify({
                    tableau: D.tableau, cloture_id: D.cloture_id, client_id: id,
                    column: colonne, text: texte, color: couleur, version: row.getData().version,
                }),
            }).then(function (reponse) {
                return reponse.json().catch(function () { return {}; }).then(function (resultat) {
                    if (reponse.status === 409 && resultat.row) {
                        return row.update(resultat.row).then(function () {
                            rafraichir(row);
                            throw {conflit: true, message: "Conflit : ligne actualisée (modifiée ailleurs)"};
                        });
                    }
                    if (!reponse.ok) {
                        throw new Error(resultat.error || (reponse.status === 403
                            ? "Session expirée ou client non modifiable : actualisez la page."
                            : "L'enregistrement a échoué."));
                    }
                    return row.update({
                        version: resultat.version, statut_code: resultat.statut_code, statut: resultat.statut,
                    }).then(function () {
                        rafraichir(row);
                        majIndicateurs(resultat.indicateurs);
                    });
                });
            });
        }).then(function () {
            enCours -= 1;
            if (enCours === 0) {
                if (avertissement) {
                    annoncer("Enregistré · " + avertissement, "warn");
                    avertissement = "";
                } else {
                    annoncer("Enregistré", "ok");
                }
            }
        }, function (erreur) {
            enCours -= 1;
            // Retour arrière seulement si c'est encore la dernière modification
            // de la cellule (un envoi plus récent garde sa valeur).
            if (!erreur.conflit && numeros.get(cleCellule) === numero) {
                var data = row.getData();
                var couleurs = Object.assign({}, data.colors);
                couleurs[colonne] = avant.couleur;
                var retour = {colors: couleurs};
                retour[colonne] = avant.texte;
                row.update(retour).then(function () { rafraichir(row); });
            }
            avertissement = "";
            annoncer(erreur.message || "Erreur d'enregistrement", "bad");
            if (window.console) {
                console.error("Enregistrement du tableau " + D.tableau, erreur);
            }
        });
        files.set(id, suivant);
    }

    // Modifie une cellule de suivi (texte et/ou couleur) puis l'enregistre.
    function modifier(row, colonne, texte, couleur) {
        var data = row.getData();
        var avant = {texte: data[colonne] || "", couleur: data.colors[colonne] || "none"};
        if (texte === avant.texte && couleur === avant.couleur) {
            return;
        }
        var couleurs = Object.assign({}, data.colors);
        couleurs[colonne] = couleur;
        var maj = {colors: couleurs};
        maj[colonne] = texte;
        row.update(maj).then(function () { rafraichir(row); });
        enregistrer(row, colonne, texte, couleur, avant);
    }


    // ------------------------------------------------------------------
    //   Collage d'une plage (Ctrl+V) : seules les cellules de suivi sont
    //   écrites. Les cases refusées (colonnes d'identité, au-delà de la
    //   dernière ligne) sont comptées et signalées, jamais ignorées en silence.
    // ------------------------------------------------------------------

    // Texte du presse-papiers → tableau de lignes de cases (tabulations).
    function lirePressePapiers(texte) {
        var propre = String(texte == null ? "" : texte).replace(/\r\n?/g, "\n").replace(/\n$/, "");
        if (propre === "") {
            return false;  // presse-papiers vide : rien n'est effacé
        }
        return propre.split("\n").map(function (ligne) { return ligne.split("\t"); });
    }

    // ------------------------------------------------------------------
    //   Palette : couleur appliquée à toutes les cellules de suivi de la
    //   plage sélectionnée.
    // ------------------------------------------------------------------

    // ------------------------------------------------------------------
    //   Un tableau Tabulator (principal ou clients archivés), même code
    // ------------------------------------------------------------------

    var tableaux = [];
    var tableActif = null;

    function creerTableau(cible, lignes) {
        var instance = {element: cible};
        var table;

        function collerPlage(cases) {
            var plage = table.getRanges()[0];
            if (!plage || !cases || !cases.length) {
                return [];
            }
            var lignesPlage = plage.getRows();
            var colonnesPlage = plage.getColumns();
            var lignes = table.getRows("active");
            var visibles = table.getColumns().filter(function (c) { return c.isVisible(); });
            var depart = lignes.indexOf(lignesPlage[0]);
            var gauche = visibles.indexOf(colonnesPlage[0]);
            if (depart < 0 || gauche < 0) {
                return [];
            }
            // Une seule case sélectionnée : la plage collée prend la taille du
            // presse-papiers ; sinon, elle remplit la sélection (en répétant).
            var seule = lignesPlage.length === 1 && colonnesPlage.length === 1;
            var hauteur = seule ? cases.length : lignesPlage.length;
            var largeur = seule ? Math.max.apply(null, cases.map(function (l) { return l.length; }))
                : colonnesPlage.length;
            var refusees = 0;
            var ecrites = 0;
            var cibles = [];
            for (var i = 0; i < hauteur; i += 1) {
                var source = cases[i % cases.length];
                var row = lignes[depart + i];
                for (var j = 0; j < largeur; j += 1) {
                    if (seule && j >= source.length) {
                        continue;
                    }
                    var colonne = visibles[gauche + j];
                    var champ = colonne ? colonne.getField() : null;
                    if (!row || !EST_SUIVI[champ]) {
                        refusees += 1;  // colonne d'identité, ou hors du tableau
                        continue;
                    }
                    var data = row.getData();
                    var texte = source[j % source.length];
                    if (texte !== (data[champ] || "")) {
                        modifier(row, champ, texte, data.colors[champ] || "none");
                        ecrites += 1;
                    }
                }
                if (row && cibles.indexOf(row) === -1) {
                    cibles.push(row);
                }
            }
            if (refusees) {
                var message = refusees + (refusees > 1 ? " cases non collées" : " case non collée") +
                    " : colonnes d'identité ou hors du tableau";
                if (ecrites) {
                    avertissement = message;  // affiché après l'enregistrement
                } else {
                    annoncer(message, "warn");
                }
            } else if (!ecrites) {
                annoncer("Rien à coller : valeurs identiques", "neutral");
            }
            return cibles;
        }

        table = new Tabulator(cible, {
            data: lignes,
            index: "id",
            columns: construireColonnes(),
            layout: "fitData",
            maxHeight: getComputedStyle(cible.parentNode).getPropertyValue("--tab-hauteur-max").trim() || "70vh",
            rowHeight: 34,
            headerSortTristate: false,
            selectableRange: true,
            selectableRangeColumns: false,
            selectableRangeRows: false,
            editTriggerEvent: "dblclick",
            clipboard: true,
            clipboardCopyRowRange: "range",
            clipboardPasteParser: lirePressePapiers,
            clipboardPasteAction: collerPlage,
            clipboardCopyConfig: {columnHeaders: false, columnGroups: false, rowHeaders: false},
            placeholder: "",
            rowFormatter: function (row) {
                row.getElement().classList.toggle("is-archived", Boolean(row.getData().archive));
            },
        });
        instance.table = table;

        table.on("cellEdited", function (cell) {
            var row = cell.getRow();
            var colonne = cell.getField();
            var data = row.getData();
            enregistrer(row, colonne, data[colonne] || "", data.colors[colonne] || "none",
                {texte: cell.getOldValue() || "", couleur: data.colors[colonne] || "none"});
        });

        table.on("tableBuilt", function () {
            instance.construit = true;
            // Texte complet de l'en-tête au survol : attribut title (pas de
            // bulle flottante de Tabulator, règle 7 de CLAUDE.md).
            table.getColumns().forEach(function (colonne) {
                colonne.getElement().title = SURVOLS[colonne.getField()] || "";
            });
            if (instance.apresConstruction) {
                instance.apresConstruction();
            }
        });

        // Le tableau où l'on clique devient le tableau actif : la palette
        // n'agit que sur lui, et seule sa sélection est montrée (.tab-inactif
        // sur l'autre ; Tabulator garde toujours une plage, on ne la retire pas).
        function activer() {
            if (tableActif === instance) {
                return;
            }
            tableActif = instance;
            tableaux.forEach(function (autre) {
                autre.element.parentNode.classList.toggle("tab-inactif", autre !== instance);
            });
        }
        cible.addEventListener("mousedown", activer, true);
        cible.addEventListener("focusin", activer);

        tableaux.push(instance);
        cible.parentNode.classList.toggle("tab-inactif", tableActif !== null && tableActif !== instance);
        return instance;
    }

    // ------------------------------------------------------------------
    //   Palette : couleur appliquée à toutes les cellules de suivi de la
    //   plage sélectionnée du tableau actif.
    // ------------------------------------------------------------------

    function cellulesSelectionnees() {
        var cellules = [];
        if (!tableActif || !tableActif.construit) {
            return cellules;
        }
        tableActif.table.getRanges().forEach(function (plage) {
            plage.getCells().forEach(function (entree) {
                (Array.isArray(entree) ? entree : [entree]).forEach(function (cellule) {
                    cellules.push(cellule);
                });
            });
        });
        return cellules;
    }

    document.querySelectorAll(".palette-swatch[data-couleur]").forEach(function (bouton) {
        bouton.addEventListener("click", function () {
            var cellules = cellulesSelectionnees().filter(function (c) { return EST_SUIVI[c.getField()]; });
            if (!cellules.length) {
                annoncer("Sélectionnez une cellule de suivi", "neutral");
                return;
            }
            cellules.forEach(function (cellule) {
                var row = cellule.getRow();
                var champ = cellule.getField();
                modifier(row, champ, row.getData()[champ] || "", bouton.dataset.couleur);
            });
        });
    });

    // ------------------------------------------------------------------
    //   Cartes-filtres (tableau principal seulement) et filtre par nom ou n°
    //   (les deux tableaux). Filtre figé au moment du clic (carte, champ) :
    //   une ligne qui change de statut reste visible jusqu'au clic suivant.
    // ------------------------------------------------------------------

    var carteActive = "";

    function cherche() {
        return simplifier(champFiltre ? champFiltre.value : "");
    }

    function correspond(data, texte) {
        return !texte || simplifier(data.client + " " + data.numero).indexOf(texte) !== -1;
    }

    var principal = creerTableau(element, D.lignes);
    tableActif = principal;
    var archives = null;

    function filtrer() {
        var texte = cherche();
        var gardees = new Set();
        principal.table.getData().forEach(function (data) {
            if (correspond(data, texte) && (!carteActive || data.statut_code === carteActive)) {
                gardees.add(data.id);
            }
        });
        principal.table.setFilter(function (data) { return gardees.has(data.id); });
    }

    // Tableau des clients archivés : nombre trouvé dans le titre, même replié.
    function filtrerArchives() {
        if (!compteArchives) {
            return;
        }
        var texte = cherche();
        var gardees = new Set();
        D.archives.forEach(function (data) {
            if (correspond(data, texte)) {
                gardees.add(data.id);
            }
        });
        compteArchives.textContent = texte ? gardees.size + " sur " + D.archives.length : String(D.archives.length);
        videArchives.hidden = gardees.size > 0;
        if (archives && archives.construit) {
            archives.table.setFilter(function (data) { return gardees.has(data.id); });
        }
    }

    principal.table.on("dataFiltered", function (_filtres, lignes) {
        compte.textContent = String(lignes.length);
        vide.hidden = lignes.length > 0;
    });

    principal.apresConstruction = function () {
        if (champFiltre && champFiltre.value) {
            filtrer();  // valeur gardée par le navigateur après « Précédent »
        }
    };

    cartes.forEach(function (carte) {
        carte.addEventListener("click", function () {
            carteActive = carte.dataset.filtreValeur || "";
            cartes.forEach(function (autre) {
                autre.setAttribute("aria-pressed", autre === carte ? "true" : "false");
            });
            filtrer();
        });
    });

    if (champFiltre) {
        champFiltre.addEventListener("input", function () {
            filtrer();
            filtrerArchives();
        });
    }
    filtrerArchives();

    if (blocArchives && elementArchives) {
        blocArchives.addEventListener("toggle", function () {
            if (!blocArchives.open) {
                return;
            }
            if (!archives) {
                archives = creerTableau(elementArchives, D.archives);
                archives.apresConstruction = filtrerArchives;
            } else if (archives.construit) {
                archives.table.redraw(true);
            }
        });
    }
})();
