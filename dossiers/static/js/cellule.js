// Cellule modifiable : composant commun des pages de gestion (docs/theme.md § 6).
//
// Aucune règle métier ici : tout vient des attributs data- du HTML.
//
//   <td data-cell data-url="…" data-ligne="…" data-colonne="…">
//     <span class="cell-content">
//       <span data-cell-montant data-valeur="1240" tabindex="0"><span data-cell-texte>1 240</span></span>
//       <button data-cell-statut data-valeur="CODE" data-classe="…" data-palette="id"
//               data-prefixe="Statut de janvier" title="…" aria-label="…"></button>
//       <span data-cell-initiales>MD</span>
//     </span>
//   </td>
//   <div id="id" class="cell-palette" hidden>
//     <button data-valeur="CODE" data-classe="…" title="Nom" aria-label="Nom">…</button> …
//   </div>
//   <p data-cell-annonce role="status">   message de la dernière saisie
//
// Montant : double-clic, Entrée (ou un chiffre tapé) → champ ; Entrée enregistre,
// Échap annule, Tab enregistre et passe à la cellule suivante (Maj+Tab : précédente).
// Flèches : se déplacer entre les montants. Pastille : clic → palette ; un clic
// sur une couleur enregistre ; flèches et Échap dans la palette.
//
// Envoi : POST JSON {ligne, colonne, champ, valeur, avant} avec le jeton CSRF.
// « avant » = la valeur affichée : le serveur refuse si elle a changé entre-temps.
// Réponse : {ok: true, valeur, affichage | classe + libelle, initiales}
//           ou {ok: false, erreur} (la valeur précédente est alors rétablie).
(function () {
    "use strict";

    var annonce = document.querySelector("[data-cell-annonce]");
    var minuteurAnnonce = null;

    // ------------------------------------------------------------------
    // Envoi au serveur
    // ------------------------------------------------------------------

    function jetonCsrf() {
        var champ = document.querySelector("input[name=csrfmiddlewaretoken]");
        if (champ) {
            return champ.value;
        }
        var trouve = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return trouve ? decodeURIComponent(trouve[1]) : "";
    }

    function annoncer(message, type) {
        if (!annonce) {
            return;
        }
        clearTimeout(minuteurAnnonce);
        annonce.textContent = message;
        annonce.classList.toggle("is-ok", type === "ok");
        annonce.classList.toggle("is-error", type === "erreur");
        if (type === "ok") {
            minuteurAnnonce = setTimeout(function () {
                annonce.textContent = "";
                annonce.classList.remove("is-ok");
            }, 2500);
        }
    }

    function etat(cellule, nom, message) {
        cellule.classList.remove("is-saving", "is-saved", "is-error");
        if (nom) {
            void cellule.offsetWidth;  // relance l'animation « enregistré »
            cellule.classList.add(nom);
        }
        if (message) {
            cellule.title = message;
        } else {
            cellule.removeAttribute("title");
        }
    }

    function envoyer(cellule, champ, valeur, avant) {
        etat(cellule, "is-saving");
        cellule.setAttribute("aria-busy", "true");
        return fetch(cellule.dataset.url, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": jetonCsrf(),
                "X-Requested-With": "XMLHttpRequest"
            },
            body: JSON.stringify({
                ligne: cellule.dataset.ligne,
                colonne: cellule.dataset.colonne,
                champ: champ,
                valeur: valeur,
                avant: avant
            })
        }).then(function (reponse) {
            return reponse.json().catch(function () {
                return {
                    ok: false,
                    erreur: "Enregistrement impossible (réponse inattendue, code " + reponse.status +
                        "). Votre session a peut-être expiré : rechargez la page."
                };
            });
        }, function () {
            return {ok: false, erreur: "Enregistrement impossible : le serveur ne répond pas. Vérifiez la connexion."};
        }).then(function (resultat) {
            cellule.removeAttribute("aria-busy");
            if (resultat && resultat.ok) {
                etat(cellule, "is-saved");
                var initiales = cellule.querySelector("[data-cell-initiales]");
                if (initiales && typeof resultat.initiales === "string") {
                    initiales.textContent = resultat.initiales;
                }
                annoncer("Enregistré.", "ok");
            } else {
                var erreur = (resultat && resultat.erreur) || "Enregistrement impossible.";
                etat(cellule, "is-error", erreur);
                annoncer(erreur, "erreur");
            }
            return resultat || {ok: false};
        });
    }

    function occupee(cellule) {
        return cellule.getAttribute("aria-busy") === "true";
    }

    // ------------------------------------------------------------------
    // Déplacement entre les montants
    // ------------------------------------------------------------------

    // Fait défiler le tableau pour que l'élément ne soit ni caché sous les
    // colonnes fixes (.col-fixe-fin de sa ligne) ni coupé à droite.
    function rendreVisible(element) {
        var conteneur = element.closest(".table-wrap");
        if (!conteneur) {
            element.scrollIntoView({block: "nearest", inline: "nearest"});
            return;
        }
        var cadre = element.getBoundingClientRect();
        var bord = conteneur.getBoundingClientRect();
        var fixe = element.closest("tr") && element.closest("tr").querySelector(".col-fixe-fin");
        var gauche = fixe ? fixe.getBoundingClientRect().right : bord.left;
        if (cadre.left < gauche) {
            conteneur.scrollLeft -= gauche - cadre.left + 8;
        } else if (cadre.right > bord.right) {
            conteneur.scrollLeft += cadre.right - bord.right + 8;
        }
        cadre = element.getBoundingClientRect();
        if (cadre.top < 0 || cadre.bottom > window.innerHeight) {
            element.scrollIntoView({block: "nearest"});
        }
    }

    function aller(zone) {
        zone.focus({preventScroll: true});
        rendreVisible(zone.closest("td") || zone);
    }

    function lignesVisibles(table) {
        return Array.prototype.filter.call(table.tBodies[0].rows, function (ligne) {
            return !ligne.hidden && ligne.querySelector("[data-cell] [data-cell-montant]");
        });
    }

    function montantsDe(ligne) {
        return Array.prototype.slice.call(ligne.querySelectorAll("[data-cell] [data-cell-montant]"));
    }

    // sens : "suivante", "precedente", "haut", "bas"
    function voisine(zone, sens) {
        var table = zone.closest("table");
        var lignes = lignesVisibles(table);
        var ligne = zone.closest("tr");
        var i = lignes.indexOf(ligne);
        var montants = montantsDe(ligne);
        var j = montants.indexOf(zone);
        var cible = null;
        if (sens === "suivante" || sens === "precedente") {
            var tous = [];
            lignes.forEach(function (l) { tous = tous.concat(montantsDe(l)); });
            var k = tous.indexOf(zone) + (sens === "suivante" ? 1 : -1);
            cible = tous[k] || null;
        } else {
            var autre = lignes[i + (sens === "bas" ? 1 : -1)];
            if (autre) {
                cible = montantsDe(autre)[j] || null;
            }
        }
        if (cible) {
            aller(cible);
        }
        return cible;
    }

    // ------------------------------------------------------------------
    // Montant
    // ------------------------------------------------------------------

    function ouvrirMontant(zone, premierCaractere) {
        var cellule = zone.closest("[data-cell]");
        if (occupee(cellule) || zone.querySelector("input")) {
            return;
        }
        fermerPalette(false);
        var texte = zone.querySelector("[data-cell-texte]");
        var affiche = texte.textContent.trim();
        var champ = document.createElement("input");
        champ.type = "text";
        champ.className = "cell-input";
        champ.inputMode = "numeric";
        champ.autocomplete = "off";
        champ.setAttribute("aria-label", zone.title || "Montant");
        champ.value = premierCaractere !== undefined ? premierCaractere : affiche;
        texte.hidden = true;
        zone.appendChild(champ);
        champ.focus();
        if (premierCaractere === undefined) {
            champ.select();
        }

        var termine = false;

        function fermer() {
            termine = true;
            champ.remove();
            texte.hidden = false;
        }

        function valider(ensuite) {
            if (termine) {
                return;
            }
            var saisie = champ.value.trim();
            fermer();
            if (saisie !== affiche) {
                var precedent = texte.textContent;
                texte.textContent = saisie;
                envoyer(cellule, "montant", saisie, zone.dataset.valeur).then(function (resultat) {
                    if (resultat.ok) {
                        zone.dataset.valeur = resultat.valeur;
                        texte.textContent = resultat.affichage;
                    } else {
                        texte.textContent = precedent;
                    }
                });
            }
            ensuite();
        }

        champ.addEventListener("keydown", function (evenement) {
            if (evenement.key === "Enter") {
                evenement.preventDefault();
                valider(function () { zone.focus(); });
            } else if (evenement.key === "Escape") {
                evenement.preventDefault();
                fermer();
                zone.focus();
            } else if (evenement.key === "Tab") {
                evenement.preventDefault();
                valider(function () {
                    if (!voisine(zone, evenement.shiftKey ? "precedente" : "suivante")) {
                        zone.focus();
                    }
                });
            }
        });
        // Clic ailleurs : on enregistre, sans reprendre le focus.
        champ.addEventListener("blur", function () {
            valider(function () {});
        });
    }

    // ------------------------------------------------------------------
    // Pastille et palette
    // ------------------------------------------------------------------

    var paletteOuverte = null;

    function appliquerPastille(pastille, valeur, classe, libelle) {
        if (pastille.dataset.classe) {
            pastille.classList.remove(pastille.dataset.classe);
        }
        if (classe) {
            pastille.classList.add(classe);
        }
        pastille.dataset.classe = classe;
        pastille.dataset.valeur = valeur;
        pastille.title = libelle;
        pastille.setAttribute("aria-label",
            (pastille.dataset.prefixe ? pastille.dataset.prefixe + " : " : "") + libelle);
    }

    function fermerPalette(rendreLeFocus) {
        if (!paletteOuverte) {
            return;
        }
        var ouverte = paletteOuverte;
        paletteOuverte = null;
        document.removeEventListener("mousedown", ouverte.clicDehors, true);
        ouverte.element.remove();
        ouverte.contenu.hidden = false;
        if (rendreLeFocus) {
            ouverte.pastille.focus();
        }
    }

    function choisir(pastille, bouton) {
        var cellule = pastille.closest("[data-cell]");
        fermerPalette(true);
        var valeur = bouton.dataset.valeur;
        if (valeur === pastille.dataset.valeur) {
            return;
        }
        var precedent = {
            valeur: pastille.dataset.valeur,
            classe: pastille.dataset.classe || "",
            libelle: pastille.title
        };
        appliquerPastille(pastille, valeur, bouton.dataset.classe || "", bouton.title);
        envoyer(cellule, "statut", valeur, precedent.valeur).then(function (resultat) {
            if (resultat.ok) {
                appliquerPastille(pastille, resultat.valeur, resultat.classe || "", resultat.libelle);
            } else {
                appliquerPastille(pastille, precedent.valeur, precedent.classe, precedent.libelle);
            }
        });
    }

    function ouvrirPalette(pastille) {
        var cellule = pastille.closest("[data-cell]");
        var modele = document.getElementById(pastille.dataset.palette);
        if (!modele || occupee(cellule)) {
            return;
        }
        fermerPalette(false);
        var palette = modele.cloneNode(true);
        palette.removeAttribute("id");
        palette.hidden = false;
        palette.setAttribute("role", "group");
        palette.setAttribute("aria-label", pastille.dataset.prefixe || "Choisir le statut");
        var contenu = pastille.closest(".cell-content") || pastille.parentElement;
        contenu.hidden = true;
        cellule.appendChild(palette);

        var choix = Array.prototype.slice.call(palette.querySelectorAll("button[data-valeur]"));
        choix.forEach(function (bouton, i) {
            bouton.setAttribute("aria-pressed", bouton.dataset.valeur === pastille.dataset.valeur ? "true" : "false");
            bouton.addEventListener("click", function () {
                choisir(pastille, bouton);
            });
            bouton.addEventListener("keydown", function (evenement) {
                var cible = null;
                if (evenement.key === "ArrowRight" || evenement.key === "ArrowDown") {
                    cible = choix[(i + 1) % choix.length];
                } else if (evenement.key === "ArrowLeft" || evenement.key === "ArrowUp") {
                    cible = choix[(i - 1 + choix.length) % choix.length];
                } else if (evenement.key === "Escape" || evenement.key === "Tab") {
                    evenement.preventDefault();
                    fermerPalette(true);
                    return;
                }
                if (cible) {
                    evenement.preventDefault();
                    cible.focus();
                }
            });
        });

        function clicDehors(evenement) {
            if (!palette.contains(evenement.target)) {
                fermerPalette(false);
            }
        }
        document.addEventListener("mousedown", clicDehors, true);
        paletteOuverte = {element: palette, contenu: contenu, pastille: pastille, clicDehors: clicDehors};

        rendreVisible(cellule);
        var actuel = choix.filter(function (b) { return b.getAttribute("aria-pressed") === "true"; })[0];
        (actuel || choix[0]).focus({preventScroll: true});
    }

    // ------------------------------------------------------------------
    // Écoute (délégation : fonctionne pour toutes les cellules de la page)
    // ------------------------------------------------------------------

    document.addEventListener("dblclick", function (evenement) {
        var zone = evenement.target.closest("[data-cell] [data-cell-montant]");
        if (zone) {
            ouvrirMontant(zone);
        }
    });

    document.addEventListener("click", function (evenement) {
        var pastille = evenement.target.closest("[data-cell] [data-cell-statut]");
        if (pastille) {
            ouvrirPalette(pastille);
        }
    });

    // Focus venu du clavier (touche Tab du navigateur) : élément rendu visible.
    // Jamais pour un clic de souris : faire défiler pendant le clic le ferait
    // tomber à côté.
    document.addEventListener("focusin", function (evenement) {
        var cible = evenement.target;
        if (cible.matches && cible.matches(":focus-visible") &&
                cible.matches("[data-cell] [data-cell-montant], [data-cell] [data-cell-statut]")) {
            rendreVisible(cible);
        }
    });

    var FLECHES = {ArrowRight: "suivante", ArrowLeft: "precedente", ArrowDown: "bas", ArrowUp: "haut"};

    document.addEventListener("keydown", function (evenement) {
        var zone = evenement.target;
        if (!zone.matches || !zone.matches("[data-cell] [data-cell-montant]")) {
            return;
        }
        if (evenement.ctrlKey || evenement.metaKey || evenement.altKey) {
            return;
        }
        if (evenement.key === "Enter" || evenement.key === "F2") {
            evenement.preventDefault();
            ouvrirMontant(zone);
        } else if (FLECHES[evenement.key]) {
            evenement.preventDefault();
            voisine(zone, FLECHES[evenement.key]);
        } else if (/^[0-9-]$/.test(evenement.key)) {
            evenement.preventDefault();
            ouvrirMontant(zone, evenement.key);
        }
    });
})();
