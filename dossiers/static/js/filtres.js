// Petits comportements communs des pages au nouveau thème (docs/theme.md § 5).
//
//   <select data-envoi-auto>                  envoie son formulaire dès qu'on change la valeur
//                                             (sélecteur d'année, de période)
//   <input data-filtre-lignes="id-tableau">   filtre en direct les lignes <tr data-recherche="…">
//                                             du tableau (sans accents ni majuscules)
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

    document.querySelectorAll("input[data-filtre-lignes]").forEach(function (champ) {
        var id = champ.dataset.filtreLignes;
        var tableau = document.getElementById(id);
        if (!tableau) {
            return;
        }
        var vide = document.querySelector('[data-filtre-vide="' + id + '"]');
        var lignes = Array.prototype.slice.call(tableau.querySelectorAll("tbody tr[data-recherche]"));
        lignes.forEach(function (ligne) {
            ligne.dataset.rechercheSimple = simplifier(ligne.dataset.recherche);
        });

        function filtrer() {
            var cherche = simplifier(champ.value);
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
        }

        champ.addEventListener("input", filtrer);
        filtrer();  // valeur gardée par le navigateur après « Précédent »
    });
})();
