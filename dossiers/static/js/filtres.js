// Petits comportements communs des pages au nouveau thème (docs/theme.md § 5).
//
//   <select data-envoi-auto>                  envoie son formulaire dès qu'on change la valeur
//                                             (sélecteur d'année, de période)
//   <input data-filtre-lignes="id-tableau">   filtre en direct les lignes <tr data-recherche="…">
//                                             du tableau (sans accents ni majuscules).
//                                             Plusieurs identifiants séparés par des espaces :
//                                             un seul champ filtre plusieurs tableaux
//   <p data-filtre-vide="id-tableau" hidden>  affiché quand aucune ligne ne correspond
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

    // Filtre d'un tableau et de son message « aucun résultat ».
    function preparer(id) {
        var tableau = document.getElementById(id);
        if (!tableau) {
            return null;
        }
        var vide = document.querySelector('[data-filtre-vide="' + id + '"]');
        var lignes = Array.prototype.slice.call(tableau.querySelectorAll("tbody tr[data-recherche]"));
        lignes.forEach(function (ligne) {
            ligne.dataset.rechercheSimple = simplifier(ligne.dataset.recherche);
        });

        return function (cherche) {
            var visibles = 0;
            lignes.forEach(function (ligne) {
                var garde = !cherche || ligne.dataset.rechercheSimple.indexOf(cherche) !== -1;
                ligne.hidden = !garde;
                if (garde) {
                    visibles += 1;
                }
            });
            if (vide) {
                vide.hidden = visibles > 0 || lignes.length === 0;
            }
        };
    }

    document.querySelectorAll("input[data-filtre-lignes]").forEach(function (champ) {
        var filtres = champ.dataset.filtreLignes.split(/\s+/).map(preparer).filter(Boolean);

        function filtrer() {
            var cherche = simplifier(champ.value);
            filtres.forEach(function (appliquer) {
                appliquer(cherche);
            });
        }

        champ.addEventListener("input", filtrer);
        filtrer();  // valeur gardée par le navigateur après « Précédent »
    });
})();
