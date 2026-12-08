// Cellule modifiable : composant commun des pages de gestion (docs/theme.md § 6).
//
// Aucune règle métier ici : tout vient des attributs data- du HTML.
//
//   Montant + pastille + initiales :
//   <td data-cell data-url="…" data-ligne="…" data-colonne="…">
//     <span class="cell-content">
//       <span data-cell-montant data-valeur="1240" tabindex="0"><span data-cell-texte>1 240</span></span>
//       <button data-cell-statut data-valeur="CODE" data-classe="…" data-palette="id"
//               data-prefixe="Statut de janvier" title="…" aria-label="…"></button>
//       <span data-cell-initiales>MD</span>
//     </span>
//   </td>
//   Texte (une ligne, coupé par « … », texte complet au survol) :
//   <td class="cell-edit is-texte" data-cell data-url="…" data-ligne="…" data-colonne="…">
//     <span class="cell-texte" data-cell-texte-zone data-valeur="JB" data-indication="Responsable : …"
//           tabindex="0" title="JB"><span data-cell-texte>JB</span></span>
//   </td>
//   Montant seul (sans pastille ni initiales), avec une valeur calculée affichée
//   quand rien n'est enregistré (data-valeur vide) :
//     <span data-cell-montant data-valeur="" data-cell-calcul="1 234"
//           data-titre-calcul="Calculé : …" data-titre-saisie="…" class="… cell-calcule">
//   Montant enregistré en texte (IS, CFE, CVAE : « 391+413 », « N/A ») :
//     <span data-cell-montant data-saisie="texte" data-valeur="391+413"
//           data-titre-saisie="…" data-titre-valeur="Saisi : 391+413">…</span>
//     le champ montre le texte enregistré ; n'importe quel caractère l'ouvre ;
//     la réponse dit si c'est un texte libre (.cell-libre) et s'il dépasse le
//     seuil (.is-seuil + marque <span data-cell-seuil> de la cellule) ;
//     data-calcul-seuil="1" : le calcul affiché dépasse le seuil.
//   Date (jj/mm/aaaa ; data-valeur au format AAAA-MM-JJ, champ envoyé « date ») :
//     <span class="cell-texte" data-cell-texte-zone data-saisie="date" data-valeur="2026-03-15"
//           data-indication="…" tabindex="0"><span data-cell-texte>15/03/2026</span></span>
//   Mois (« MM/AAAA » ; data-valeur = le texte enregistré, champ envoyé « mois ») :
//     <span class="cell-texte" data-cell-texte-zone data-saisie="mois" data-valeur="10/2026"
//           data-indication="…" tabindex="0"><span data-cell-texte>10/2026</span></span>
//   Case à cocher (champ envoyé « case », valeur « 1 » ou « ») :
//     <input type="checkbox" class="cell-case" data-cell-case data-cell-nav data-valeur="1" checked
//            aria-label="…" title="…">
//   Élément ajouté aux flèches et à Tab de la ligne : data-cell-nav (case à
//   cocher, statut du suivi comptable). Sans cet attribut, une pastille n'est
//   pas une étape des flèches (TVA, fiscalité).
//   Ligne d'un détail déplié (véhicule de la TVS) : data-sous-ligne="id" sur la
//   cellule, envoyé en « sous_ligne ». Les flèches restent dans le même tableau.
//   Valeur dépendante (recalculée par le serveur après un enregistrement de la ligne) :
//     <td data-cell-dependant="total">…</td>
//     hors de la ligne (ex. résumé des véhicules, au-dessus du détail) :
//     <span data-cell-dependant="vehicules" data-dependant-ligne="id de data-ligne">
//     (« titre » de la réponse, s'il existe, devient le texte au survol)
//   <div id="id" class="cell-palette" hidden>
//     <button data-valeur="CODE" data-classe="…" title="Nom" aria-label="Nom">…</button> …
//   </div>
//   <p data-cell-annonce role="status">   message de la dernière saisie
//   Indicateurs de la page (recalculés par le serveur après un enregistrement) :
//     <span data-indicateur="acceptees">12</span>
//
// Montant, texte ou date : double-clic, Entrée ou F2 (ou un chiffre tapé pour
// un montant ou une date, une lettre pour un texte) → champ ; Entrée enregistre, Échap annule,
// Tab enregistre et passe à la cellule suivante (Maj+Tab : précédente), un clic
// ailleurs enregistre. Flèches : se déplacer entre les cellules modifiables.
// Pastille : clic → palette ; un clic sur une couleur enregistre ; flèches et
// Échap dans la palette. Case à cocher : un clic (ou Espace, Entrée) enregistre.
//
// Envoi : POST JSON {ligne, colonne, champ, valeur, avant} avec le jeton CSRF ;
// (+ sous_ligne) ; champ = "montant", "texte", "date", "mois", "case" ou "statut".
// « avant » = la valeur affichée : le serveur refuse si elle a changé entre-temps.
// Réponse : {ok: true, valeur, affichage | classe + libelle, initiales,
//            dependants: {nom: {valeur, affichage}} (facultatif),
//            indicateurs: {nom: valeur} (facultatif)}
//           ou {ok: false, erreur} (la valeur précédente est alors rétablie).
// Après un enregistrement réussi, la cellule émet l'événement
// « cellule:enregistree » (remonte le document) : tri.js s'en sert.
(function () {
    "use strict";

    var annonce = document.querySelector("[data-cell-annonce]");
    var minuteurAnnonce = null;

    // Zones qui s'ouvrent en champ de saisie (montant ou texte)
    var ZONES = "[data-cell] [data-cell-montant], [data-cell] [data-cell-texte-zone]";
    // Étapes des flèches et de Tab : les zones, et les éléments data-cell-nav
    var NAVIGABLES = ZONES + ", [data-cell] [data-cell-nav]";

    function estTexte(zone) {
        return zone.hasAttribute("data-cell-texte-zone");
    }

    // Date : zone texte, saisie jj/mm/aaaa, data-valeur au format AAAA-MM-JJ.
    function estDate(zone) {
        return zone.dataset.saisie === "date";
    }

    // Mois : zone texte, saisie mm/aaaa, data-valeur = le texte enregistré.
    function estMois(zone) {
        return zone.dataset.saisie === "mois";
    }

    // Montant enregistré en texte : le champ montre le texte tel qu'enregistré.
    function estMontantTexte(zone) {
        return zone.dataset.saisie === "texte";
    }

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
        var donnees = {
            ligne: cellule.dataset.ligne,
            colonne: cellule.dataset.colonne,
            champ: champ,
            valeur: valeur,
            avant: avant
        };
        if (cellule.dataset.sousLigne) {
            donnees.sous_ligne = cellule.dataset.sousLigne;
        }
        return fetch(cellule.dataset.url, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": jetonCsrf(),
                "X-Requested-With": "XMLHttpRequest"
            },
            body: JSON.stringify(donnees)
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
                majDependants(cellule, resultat.dependants);
                majIndicateurs(resultat.indicateurs);
                annoncer("Enregistré.", "ok");
                // Prévient les autres composants (tri.js : valeur de tri),
                // une fois l'affichage de la cellule mis à jour par l'appelant.
                setTimeout(function () {
                    cellule.dispatchEvent(new CustomEvent("cellule:enregistree", {bubbles: true}));
                }, 0);
            } else {
                var erreur = (resultat && resultat.erreur) || "Enregistrement impossible.";
                etat(cellule, "is-error", erreur);
                annoncer(erreur, "erreur");
            }
            return resultat || {ok: false};
        });
    }

    // Valeurs calculées de la même ligne (ex. total), renvoyées par le serveur,
    // et celles qui portent data-dependant-ligne = la ligne de la cellule.
    function majDependants(cellule, dependants) {
        var ligne = cellule.closest("tr");
        if (!ligne || !dependants) {
            return;
        }
        var elements = Array.prototype.slice.call(ligne.querySelectorAll("[data-cell-dependant]"));
        Array.prototype.forEach.call(document.querySelectorAll("[data-dependant-ligne]"), function (element) {
            if (element.dataset.dependantLigne === cellule.dataset.ligne && elements.indexOf(element) === -1) {
                elements.push(element);
            }
        });
        elements.forEach(function (element) {
            var valeur = dependants[element.dataset.cellDependant];
            if (valeur && typeof valeur.affichage === "string") {
                element.textContent = valeur.affichage;
                if (typeof valeur.titre === "string") {
                    element.title = valeur.titre;
                }
            }
        });
    }

    // Indicateurs de la page (ex. « Acceptées »), renvoyés par le serveur après
    // un enregistrement réussi, calculés par la même règle que l'affichage.
    function majIndicateurs(indicateurs) {
        if (!indicateurs) {
            return;
        }
        Array.prototype.forEach.call(document.querySelectorAll("[data-indicateur]"), function (element) {
            var valeur = indicateurs[element.dataset.indicateur];
            if (typeof valeur === "number" || typeof valeur === "string") {
                element.textContent = String(valeur);
            }
        });
    }

    function occupee(cellule) {
        return cellule.getAttribute("aria-busy") === "true";
    }

    // ------------------------------------------------------------------
    // Déplacement entre les cellules modifiables
    // ------------------------------------------------------------------

    // Fait défiler le tableau pour que l'élément ne soit ni caché sous les
    // colonnes fixes (.col-fixe-fin de sa ligne) ni coupé à droite. Un élément
    // situé dans une colonne fixe est toujours visible en largeur.
    function rendreVisible(element) {
        var conteneur = element.closest(".table-wrap");
        if (!conteneur) {
            element.scrollIntoView({block: "nearest", inline: "nearest"});
            return;
        }
        var cadre = element.getBoundingClientRect();
        var bord = conteneur.getBoundingClientRect();
        var fixe = !element.closest(".col-fixe") && element.closest("tr") &&
            element.closest("tr").querySelector(".col-fixe-fin");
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

    // Zones d'une ligne qui appartiennent à ce tableau (pas à un tableau de
    // détail placé dans la ligne).
    function zonesDe(ligne) {
        var table = ligne.closest("table");
        return Array.prototype.filter.call(ligne.querySelectorAll(NAVIGABLES), function (zone) {
            return zone.closest("table") === table;
        });
    }

    function lignesVisibles(table) {
        return Array.prototype.filter.call(table.tBodies[0].rows, function (ligne) {
            return !ligne.hidden && zonesDe(ligne).length > 0;
        });
    }

    // sens : "suivante", "precedente", "haut", "bas"
    function voisine(zone, sens) {
        var table = zone.closest("table");
        var lignes = lignesVisibles(table);
        var ligne = zone.closest("tr");
        var i = lignes.indexOf(ligne);
        var zones = zonesDe(ligne);
        var j = zones.indexOf(zone);
        var cible = null;
        if (sens === "suivante" || sens === "precedente") {
            var tous = [];
            lignes.forEach(function (l) { tous = tous.concat(zonesDe(l)); });
            var k = tous.indexOf(zone) + (sens === "suivante" ? 1 : -1);
            cible = tous[k] || null;
        } else {
            var autre = lignes[i + (sens === "bas" ? 1 : -1)];
            if (autre) {
                cible = zonesDe(autre)[j] || null;
            }
        }
        if (cible) {
            aller(cible);
        }
        return cible;
    }

    // ------------------------------------------------------------------
    // Montant ou texte : même champ, même comportement
    // ------------------------------------------------------------------

    // Texte d'une zone texte au survol : la valeur complète, ou l'indication si vide.
    // Date : la date affichée (jj/mm/aaaa).
    function titreTexte(zone) {
        if (estDate(zone)) {
            return zone.querySelector("[data-cell-texte]").textContent || zone.dataset.indication || "";
        }
        return zone.dataset.valeur || zone.dataset.indication || "";
    }

    // Montant avec valeur calculée : rien d'enregistré → le calcul, en gris.
    // Montant enregistré en texte : texte libre, marque de seuil, texte au survol.
    function afficherCalcul(zone, texte) {
        var avecCalcul = zone.hasAttribute("data-cell-calcul");
        if (!avecCalcul && !estMontantTexte(zone)) {
            return;
        }
        var vide = zone.dataset.valeur === "";
        var calcule = avecCalcul && vide && zone.dataset.cellCalcul !== "";
        if (avecCalcul && vide) {
            texte.textContent = zone.dataset.cellCalcul;
        }
        zone.classList.toggle("cell-calcule", calcule);
        if (estMontantTexte(zone)) {
            var seuil = calcule ? zone.dataset.calculSeuil === "1" : zone.dataset.seuil === "1";
            zone.classList.toggle("cell-libre", !calcule && zone.dataset.libre === "1");
            zone.classList.toggle("is-seuil", seuil);
            var marque = zone.closest("td").querySelector("[data-cell-seuil]");
            if (marque) {
                marque.hidden = !seuil;
            }
        }
        zone.title = (calcule ? zone.dataset.titreCalcul :
            zone.dataset.titreValeur || zone.dataset.titreSaisie) || "";
    }

    function ouvrirChamp(zone, premierCaractere) {
        var cellule = zone.closest("[data-cell]");
        if (occupee(cellule) || zone.querySelector("input")) {
            return;
        }
        fermerPalette(false);
        var enTexte = estTexte(zone);
        var montantTexte = estMontantTexte(zone);
        var texte = zone.querySelector("[data-cell-texte]");
        var affiche = montantTexte ? zone.dataset.valeur : texte.textContent.trim();
        var champ = document.createElement("input");
        champ.type = "text";
        champ.className = enTexte ? "cell-input is-texte" : "cell-input";
        champ.inputMode = enTexte || montantTexte ? "text" : "numeric";
        champ.autocomplete = "off";
        champ.spellcheck = false;
        champ.setAttribute("aria-label",
            (enTexte ? zone.dataset.indication : zone.dataset.titreSaisie || zone.title) ||
            (enTexte ? "Texte" : "Montant"));
        champ.value = affiche;
        // Valeur de départ telle que le champ la contient (un champ d'une ligne
        // retire les retours à la ligne d'un ancien texte) : sans modification,
        // rien n'est envoyé.
        var depart = champ.value.trim();
        if (premierCaractere !== undefined) {
            champ.value = premierCaractere;
        }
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
            if (saisie !== depart) {
                var precedent = texte.textContent;
                texte.textContent = saisie;
                zone.classList.remove("cell-calcule");
                var nomChamp = estDate(zone) ? "date" : estMois(zone) ? "mois" : enTexte ? "texte" : "montant";
                envoyer(cellule, nomChamp, saisie, zone.dataset.valeur).then(function (resultat) {
                    if (resultat.ok) {
                        zone.dataset.valeur = resultat.valeur;
                        texte.textContent = resultat.affichage;
                        if (montantTexte) {
                            zone.dataset.libre = resultat.libre ? "1" : "";
                            zone.dataset.seuil = resultat.seuil ? "1" : "";
                            zone.dataset.titreValeur = resultat.titre || "";
                        }
                    } else {
                        texte.textContent = precedent;
                    }
                    if (enTexte) {
                        zone.title = titreTexte(zone);
                    }
                    afficherCalcul(zone, texte);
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
    // Case à cocher : un clic enregistre
    // ------------------------------------------------------------------

    function enregistrerCase(caseACocher) {
        var cellule = caseACocher.closest("[data-cell]");
        var avant = caseACocher.dataset.valeur || "";
        var valeur = caseACocher.checked ? "1" : "";
        envoyer(cellule, "case", valeur, avant).then(function (resultat) {
            var finale = resultat.ok ? (resultat.valeur || "") : avant;
            caseACocher.dataset.valeur = finale;
            caseACocher.checked = finale === "1";
        });
    }

    // ------------------------------------------------------------------
    // Écoute (délégation : fonctionne pour toutes les cellules de la page)
    // ------------------------------------------------------------------

    document.addEventListener("dblclick", function (evenement) {
        var zone = evenement.target.closest(ZONES);
        if (zone) {
            ouvrirChamp(zone);
        }
    });

    document.addEventListener("change", function (evenement) {
        var caseACocher = evenement.target.closest("[data-cell] [data-cell-case]");
        if (caseACocher) {
            enregistrerCase(caseACocher);
        }
    });

    document.addEventListener("click", function (evenement) {
        // Case à cocher : pas de second clic pendant l'enregistrement
        var caseACocher = evenement.target.closest("[data-cell] [data-cell-case]");
        if (caseACocher && occupee(caseACocher.closest("[data-cell]"))) {
            evenement.preventDefault();
            return;
        }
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
                (cible.matches(NAVIGABLES) || cible.matches("[data-cell] [data-cell-statut]"))) {
            rendreVisible(cible);
        }
    });

    var FLECHES = {ArrowRight: "suivante", ArrowLeft: "precedente", ArrowDown: "bas", ArrowUp: "haut"};

    document.addEventListener("keydown", function (evenement) {
        var zone = evenement.target;
        if (!zone.matches || !zone.matches(NAVIGABLES)) {
            return;
        }
        if (evenement.ctrlKey || evenement.metaKey || evenement.altKey) {
            return;
        }
        // Case à cocher, statut : flèches ; Entrée coche ou décoche la case
        // (Espace : comportement du navigateur ; Entrée sur un bouton : palette).
        if (!zone.matches(ZONES)) {
            if (FLECHES[evenement.key]) {
                evenement.preventDefault();
                voisine(zone, FLECHES[evenement.key]);
            } else if (evenement.key === "Enter" && zone.matches("[data-cell-case]")) {
                evenement.preventDefault();
                zone.click();
            }
            return;
        }
        // Caractère qui ouvre le champ directement : chiffre (montant), lettre
        // (texte), tout caractère visible (montant enregistré en texte)
        var ouvreAvec = estMontantTexte(zone) ? /^\S$/u : estDate(zone) || estMois(zone) ? /^[0-9]$/ :
            estTexte(zone) ? /^\p{L}$/u : /^[0-9-]$/;
        if (evenement.key === "Enter" || evenement.key === "F2") {
            evenement.preventDefault();
            ouvrirChamp(zone);
        } else if (FLECHES[evenement.key]) {
            evenement.preventDefault();
            voisine(zone, FLECHES[evenement.key]);
        } else if (ouvreAvec.test(evenement.key)) {
            evenement.preventDefault();
            ouvrirChamp(zone, evenement.key);
        }
    });
})();
