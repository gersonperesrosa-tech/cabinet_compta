// Tri des colonnes et défilement vers la période en cours : composants communs
// des tableaux au nouveau thème (docs/theme.md § 5, phase 4.3d).
//
// Tri (simple clic sur l'en-tête) :
//   <th data-tri-type="nombre|date|mois|texte">
//     <button type="button" class="th-tri">N°<span class="tri-fleche" aria-hidden="true"></span></button>
//   </th>
//   <td data-tri="1240">1 240</td>   valeur de tri de la case, posée par le serveur
//                                   (dossiers/gestion_periodes.py : valeur_tri)
//   1er clic : ordre croissant, 2e clic : décroissant ; aria-sort sur l'en-tête
//   trié, flèche ▲ / ▼ par le CSS (.tri-fleche).
//   - nombre : trié comme nombre ; un texte libre (« N/A ») vient après les
//     nombres, dans les deux sens ;
//   - date : AAAA-MM-JJ (ou MM-JJ pour une date de clôture « 31/12 ») ;
//   - mois : « 10/2026 » → AAAA-MM ; un autre texte (« 11/26 ») vient après
//     les mois, dans les deux sens ;
//   - texte : ordre alphabétique français, sans accents ni majuscules.
//   Les cases vides sont toujours en dernier ; à égalité, l'ordre normal de la
//   page est gardé. Seules les lignes <tr data-recherche> sont triées ; les
//   lignes qui les suivent (détail déplié de la TVS) restent sous leur ligne.
//   Les lignes masquées (filtre, bouton « Masquer… ») le restent. Rien n'est
//   mémorisé : au rechargement, la page revient à son ordre normal.
//   Après un enregistrement (événement « cellule:enregistree » de cellule.js),
//   la valeur de tri des cases modifiables et calculées de la ligne est
//   recalculée d'après l'affichage (même règle que valeur_tri) ; la ligne ne
//   bouge pas tant qu'on ne retrie pas.
//
// Défilement (à l'ouverture de la page) :
//   <th data-defiler>   colonne de la période en cours de traitement. Si le
//   tableau est plus large que sa carte et que cette colonne n'est pas visible,
//   le tableau (.table-wrap) défile horizontalement pour qu'elle apparaisse
//   juste après les colonnes fixes. La page elle-même ne défile pas.
(function () {
    "use strict";

    var COMPARER = new Intl.Collator("fr", {sensitivity: "base", numeric: true}).compare;
    var NOMBRE = /^-?\d+(\.\d+)?$/;
    var DATE_TRI = /^(\d{4}-)?\d{2}-\d{2}$/;
    var MOIS_TRI = /^\d{4}-\d{2}$/;
    var DATE_AFFICHEE = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/;
    var MOIS_AFFICHE = /^(\d{1,2})\/(\d{4})$/;

    function deuxChiffres(n) {
        return (n.length < 2 ? "0" : "") + n;
    }

    // Même règle que valeur_tri (dossiers/gestion_periodes.py).
    function valeurDeTri(affichage, sorte) {
        var texte = (affichage || "").trim();
        if (!texte) {
            return "";
        }
        if (sorte === "nombre") {
            var nombre = texte.replace(/[\s  €]/g, "").replace(/,/g, ".");
            return NOMBRE.test(nombre) ? nombre : texte;
        }
        if (sorte === "mois") {
            var mois = MOIS_AFFICHE.exec(texte);
            return mois ? mois[2] + "-" + deuxChiffres(mois[1]) : texte;
        }
        if (sorte === "date") {
            var date = DATE_AFFICHEE.exec(texte);
            if (date) {
                var fin = deuxChiffres(date[2]) + "-" + deuxChiffres(date[1]);
                return date[3] ? date[3] + "-" + fin : fin;
            }
        }
        return texte;
    }

    // Clé de tri : groupe 0 = valeur ordonnée, 1 = texte libre (colonne de
    // nombres ou de dates), 2 = vide.
    function cle(valeur, sorte) {
        if (valeur === "") {
            return {groupe: 2, valeur: ""};
        }
        if (sorte === "nombre") {
            return NOMBRE.test(valeur) ? {groupe: 0, valeur: parseFloat(valeur)} : {groupe: 1, valeur: valeur};
        }
        if (sorte === "date") {
            return DATE_TRI.test(valeur) ? {groupe: 0, valeur: valeur} : {groupe: 1, valeur: valeur};
        }
        if (sorte === "mois") {
            return MOIS_TRI.test(valeur) ? {groupe: 0, valeur: valeur} : {groupe: 1, valeur: valeur};
        }
        return {groupe: 0, valeur: valeur};
    }

    function comparer(a, b, sorte) {
        if (a.groupe !== b.groupe || a.groupe === 2) {
            return 0;  // groupes comparés à part
        }
        if (a.groupe === 0 && sorte === "nombre") {
            return a.valeur - b.valeur;
        }
        if (a.groupe === 0 && (sorte === "date" || sorte === "mois")) {
            return a.valeur < b.valeur ? -1 : (a.valeur > b.valeur ? 1 : 0);
        }
        return COMPARER(a.valeur, b.valeur);
    }

    // Un tableau triable : ses groupes de lignes (ligne client + lignes qui la
    // suivent) dans l'ordre normal de la page, et la colonne triée.
    var etats = [];

    function etatDe(table) {
        for (var i = 0; i < etats.length; i++) {
            if (etats[i].table === table) {
                return etats[i];
            }
        }
        var corps = table.tBodies[0];
        var groupes = [];
        Array.prototype.forEach.call(corps.rows, function (ligne) {
            if (ligne.hasAttribute("data-recherche")) {
                groupes.push({ligne: ligne, suite: [], ordre: groupes.length});
            } else if (groupes.length) {
                groupes[groupes.length - 1].suite.push(ligne);
            }
        });
        var etat = {table: table, corps: corps, groupes: groupes, colonne: null, sens: 1};
        etats.push(etat);
        return etat;
    }

    function trier(entete) {
        var table = entete.closest("table");
        var etat = etatDe(table);
        if (!etat.groupes.length) {
            return;
        }
        var index = entete.cellIndex;
        etat.sens = etat.colonne === index ? -etat.sens : 1;
        etat.colonne = index;
        var sorte = entete.dataset.triType;
        var sens = etat.sens;

        var cles = etat.groupes.map(function (groupe) {
            var cellule = groupe.ligne.cells[index];
            return {groupe: groupe, cle: cle(cellule ? (cellule.dataset.tri || "") : "", sorte)};
        });
        cles.sort(function (a, b) {
            if (a.cle.groupe !== b.cle.groupe) {
                return a.cle.groupe - b.cle.groupe;  // vides et textes libres après, dans les deux sens
            }
            return comparer(a.cle, b.cle, sorte) * sens || a.groupe.ordre - b.groupe.ordre;
        });

        var fragment = document.createDocumentFragment();
        cles.forEach(function (c) {
            fragment.appendChild(c.groupe.ligne);
            c.groupe.suite.forEach(function (ligne) { fragment.appendChild(ligne); });
        });
        // Lignes hors groupes (aucune en pratique) gardées en fin de tableau.
        etat.corps.insertBefore(fragment, etat.corps.firstChild);

        Array.prototype.forEach.call(entete.parentNode.cells, function (th) {
            if (th === entete) {
                th.setAttribute("aria-sort", sens === 1 ? "ascending" : "descending");
            } else {
                th.removeAttribute("aria-sort");
            }
        });
    }

    document.querySelectorAll("th[data-tri-type] > .th-tri").forEach(function (bouton) {
        bouton.addEventListener("click", function () {
            trier(bouton.parentNode);
        });
    });

    // Après un enregistrement : valeurs de tri de la ligne d'après l'affichage.
    document.addEventListener("cellule:enregistree", function (evenement) {
        var ligne = evenement.target.closest("tr");
        var table = ligne && ligne.closest("table");
        if (!table || !table.tHead) {
            return;
        }
        var entetes = table.tHead.rows[0].cells;
        Array.prototype.forEach.call(ligne.cells, function (cellule) {
            var entete = entetes[cellule.cellIndex];
            if (!entete || !entete.dataset.triType || !cellule.hasAttribute("data-tri") ||
                    !(cellule.hasAttribute("data-cell") || cellule.hasAttribute("data-cell-dependant"))) {
                return;
            }
            var texte = cellule.querySelector("[data-cell-texte]") || cellule;
            cellule.dataset.tri = valeurDeTri(texte.textContent, entete.dataset.triType);
        });
    });

    // Défilement vers la colonne de la période en cours de traitement.
    document.querySelectorAll("th[data-defiler]").forEach(function (entete) {
        var cadre = entete.closest(".table-wrap");
        if (!cadre || cadre.scrollWidth <= cadre.clientWidth) {
            return;  // le tableau tient dans sa carte
        }
        var gauche = cadre.getBoundingClientRect().left + cadre.clientLeft;
        var finFixes = 0;
        Array.prototype.forEach.call(entete.parentNode.querySelectorAll(".col-fixe"), function (fixe) {
            finFixes = Math.max(finFixes, fixe.getBoundingClientRect().right - gauche);
        });
        var colonne = entete.getBoundingClientRect();
        var debut = colonne.left - gauche + cadre.scrollLeft;
        var fin = debut + colonne.width;
        if (debut >= cadre.scrollLeft + finFixes && fin <= cadre.scrollLeft + cadre.clientWidth) {
            return;  // déjà visible
        }
        cadre.scrollLeft = debut - finFixes;
    });
})();
