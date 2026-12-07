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
        if (!element) {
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
            masquer: null  // fonction(ligne) → vrai si la ligne est masquée
        };
        return tableaux[id];
    }

    function appliquer(t) {
        var visibles = 0;
        t.lignes.forEach(function (ligne) {
            var garde = (!t.cherche || ligne.dataset.rechercheSimple.indexOf(t.cherche) !== -1) &&
                !(t.masquer && t.masquer(ligne));
            ligne.hidden = !garde;
            if (garde) {
                visibles += 1;
            }
        });
        if (t.vide) {
            t.vide.hidden = visibles > 0 || t.lignes.length === 0;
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
