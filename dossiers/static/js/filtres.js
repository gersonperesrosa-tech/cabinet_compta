// Petits comportements communs des pages au nouveau thème (docs/theme.md § 5).
//
//   <select data-envoi-auto>                  envoie son formulaire dès qu'on change la valeur
//                                             (sélecteur d'année, de période)
//   <input data-filtre-lignes="id-tableau">   filtre en direct les lignes <tr data-recherche="…">
//                                             du tableau (sans accents ni majuscules).
//                                             Plusieurs identifiants séparés par des espaces :
//                                             un seul champ filtre plusieurs tableaux
//   <p data-filtre-vide="id-tableau" hidden>  affiché quand aucune ligne ne correspond
//   <button data-masquer-lignes="id-tableau" data-masquer-colonne="solde"
//           data-masquer-valeurs="VERT_FONCE NA" data-libelle-actif="Afficher toutes…"
//           aria-pressed="false">Masquer…</button>
//                                             bouton à bascule : masque les lignes dont la
//                                             pastille de la colonne (td[data-colonne] →
//                                             [data-cell-statut]) a l'une de ces
//                                             valeurs, et les clients archivés (tr.is-archived).
//                                             Se combine avec le filtre par nom. La règle est
//                                             relue à chaque clic ou changement du filtre : une
//                                             ligne modifiée entre-temps ne disparaît pas sous
//                                             le curseur.
//   <button class="kpi kpi-filter" data-filtre-carte="id-tableau" data-filtre-colonne="statut"
//           data-filtre-valeur="termine" aria-pressed="false">…</button>
//                                             cartes-filtres (4.4) : les cartes d'un même tableau
//                                             forment un groupe, une seule est active
//                                             (aria-pressed). Active, une carte garde les lignes
//                                             dont l'élément [data-cell-statut] de la colonne
//                                             (td[data-colonne]) a cette valeur ; valeur vide
//                                             (« Tous ») : toutes. Valeur relue à chaque clic ou
//                                             changement du filtre : une ligne dont le statut
//                                             change reste visible jusqu'au clic suivant. Se
//                                             combine avec le filtre par nom et le tri.
//   <span data-filtre-compte="id-tableau">    nombre de lignes affichées (pied de carte)
//   <button data-deplier="id-ligne" aria-controls="id-ligne" aria-expanded="false">Détail</button>
//   <tr class="ligne-detail" id="id-ligne" hidden>
//                                             ouvre ou ferme la ligne de détail placée sous la
//                                             ligne du bouton ; quand le filtre masque la ligne,
//                                             son détail est masqué aussi (et revient avec elle)
//   <form data-confirmer="Supprimer … ?">     demande confirmation (fenêtre du navigateur)
//                                             avant l'envoi
//   <input type="checkbox" data-coche-si="id-case">
//                                             case cochable seulement si la case id-case est
//                                             cochée (décochée et désactivée sinon) (4.5a)
//
// Le filtre, les cartes et « Masquer… » ne visent qu'un <table> : un tableau
// dessiné par Tabulator (Suivi Clôture, Juridique, ECF) est ignoré ici, il a
// son propre script (static/js/suivi_cloture.js).
(function () {
    "use strict";

    document.querySelectorAll("select[data-envoi-auto]").forEach(function (liste) {
        liste.addEventListener("change", function () {
            liste.form.submit();
        });
    });

    function simplifier(texte) {
        return texte.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").trim();
    }

    // Un tableau filtrable : recherche par nom et règle « masquer » éventuelle.
    var tableaux = {};

    function tableau(id) {
        if (tableaux[id] !== undefined) {
            return tableaux[id];
        }
        var element = document.getElementById(id);
        // Seul un <table> est filtré ici. Un tableau dessiné par Tabulator
        // (Suivi Clôture, Juridique, ECF) a ses propres cartes et son filtre
        // (static/js/suivi_cloture.js) : filtres.js ne s'y accroche pas.
        if (!element || element.tagName !== "TABLE") {
            tableaux[id] = null;
            return null;
        }
        var lignes = Array.prototype.slice.call(element.querySelectorAll("tbody tr[data-recherche]"));
        lignes.forEach(function (ligne) {
            ligne.dataset.rechercheSimple = simplifier(ligne.dataset.recherche);
        });
        tableaux[id] = {
            lignes: lignes,
            vide: document.querySelector('[data-filtre-vide="' + id + '"]'),
            cherche: "",
            masquer: null,  // fonction(ligne) → vrai si la ligne est masquée
            carte: null,    // fonction(ligne) → vrai si la ligne est gardée (carte-filtre)
            compte: document.querySelector('[data-filtre-compte="' + id + '"]')
        };
        return tableaux[id];
    }

    // Ligne de détail qui suit une ligne filtrée : visible seulement si la
    // ligne l'est et si son détail est ouvert.
    function majDetail(ligne) {
        var bouton = ligne.querySelector("[data-deplier]");
        var detail = bouton && document.getElementById(bouton.dataset.deplier);
        if (detail) {
            detail.hidden = ligne.hidden || bouton.getAttribute("aria-expanded") !== "true";
        }
    }

    document.querySelectorAll("button[data-deplier]").forEach(function (bouton) {
        bouton.addEventListener("click", function () {
            var ouvert = bouton.getAttribute("aria-expanded") !== "true";
            bouton.setAttribute("aria-expanded", ouvert ? "true" : "false");
            majDetail(bouton.closest("tr"));
        });
    });

    // Case dépendante : cochable seulement si la case visée est cochée ;
    // décochée et désactivée sinon (ex. Juridique et ECF sous Clôture).
    document.querySelectorAll("input[data-coche-si]").forEach(function (caseDependante) {
        var maitre = document.getElementById(caseDependante.dataset.cocheSi);
        if (!maitre) {
            return;
        }
        function synchroniser() {
            caseDependante.disabled = !maitre.checked;
            if (!maitre.checked) {
                caseDependante.checked = false;
            }
        }
        maitre.addEventListener("change", synchroniser);
        synchroniser();
    });

    document.querySelectorAll("form[data-confirmer]").forEach(function (formulaire) {
        formulaire.addEventListener("submit", function (evenement) {
            if (!window.confirm(formulaire.dataset.confirmer)) {
                evenement.preventDefault();
            }
        });
    });

    function appliquer(t) {
        var visibles = 0;
        t.lignes.forEach(function (ligne) {
            var garde = (!t.cherche || ligne.dataset.rechercheSimple.indexOf(t.cherche) !== -1) &&
                !(t.masquer && t.masquer(ligne)) && !(t.carte && !t.carte(ligne));
            ligne.hidden = !garde;
            majDetail(ligne);
            if (garde) {
                visibles += 1;
            }
        });
        if (t.vide) {
            t.vide.hidden = visibles > 0 || t.lignes.length === 0;
        }
        if (t.compte) {
            t.compte.textContent = String(visibles);
        }
    }

    document.querySelectorAll("input[data-filtre-lignes]").forEach(function (champ) {
        var liste = champ.dataset.filtreLignes.split(/\s+/).map(tableau).filter(Boolean);

        function filtrer() {
            var cherche = simplifier(champ.value);
            liste.forEach(function (t) {
                t.cherche = cherche;
                appliquer(t);
            });
        }

        champ.addEventListener("input", filtrer);
        filtrer();  // valeur gardée par le navigateur après « Précédent »
    });

    // Cartes-filtres : un groupe par tableau, une seule carte active.
    document.querySelectorAll("button[data-filtre-carte]").forEach(function (carte) {
        var t = tableau(carte.dataset.filtreCarte);
        if (!t) {
            return;
        }
        carte.addEventListener("click", function () {
            var valeur = carte.dataset.filtreValeur || "";
            var colonne = carte.dataset.filtreColonne;
            document.querySelectorAll('button[data-filtre-carte="' + carte.dataset.filtreCarte + '"]')
                .forEach(function (autre) {
                    autre.setAttribute("aria-pressed", autre === carte ? "true" : "false");
                });
            t.carte = valeur ? function (ligne) {
                var element = ligne.querySelector('td[data-colonne="' + colonne + '"] [data-cell-statut]');
                return Boolean(element) && element.dataset.valeur === valeur;
            } : null;
            appliquer(t);
        });
    });

    document.querySelectorAll("button[data-masquer-lignes]").forEach(function (bouton) {
        var t = tableau(bouton.dataset.masquerLignes);
        if (!t) {
            return;
        }
        var libelle = bouton.textContent;
        var valeurs = bouton.dataset.masquerValeurs.split(/\s+/);
        var colonne = bouton.dataset.masquerColonne;

        // Valeur actuelle de la pastille de la colonne (lue au moment du filtrage).
        function aMasquer(ligne) {
            if (ligne.classList.contains("is-archived")) {
                return true;
            }
            var pastille = ligne.querySelector('td[data-colonne="' + colonne + '"] [data-cell-statut]');
            return Boolean(pastille) && valeurs.indexOf(pastille.dataset.valeur) !== -1;
        }

        bouton.addEventListener("click", function () {
            var actif = bouton.getAttribute("aria-pressed") !== "true";
            bouton.setAttribute("aria-pressed", actif ? "true" : "false");
            bouton.textContent = actif ? bouton.dataset.libelleActif : libelle;
            t.masquer = actif ? aMasquer : null;
            appliquer(t);
        });
    });
})();
