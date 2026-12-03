// Menu latéral du nouveau thème (templates/layout/app.html) : réduire / déplier.
// L'état est gardé dans le navigateur (localStorage) ; la classe .menu-replie
// est déjà posée sur <html> par le <head> du layout au chargement.
(function () {
    var racine = document.documentElement;
    var bouton = document.querySelector("[data-menu-toggle]");
    if (!bouton) {
        return;
    }
    var texte = bouton.querySelector(".nav-label");

    function appliquer(replie) {
        racine.classList.toggle("menu-replie", replie);
        bouton.setAttribute("aria-expanded", replie ? "false" : "true");
        texte.textContent = replie ? "Déplier le menu" : "Réduire le menu";
        // Menu replié : le nom de la page s'affiche au survol (attribut title).
        if (replie) {
            bouton.title = "Déplier le menu";
        } else {
            bouton.removeAttribute("title");
        }
        document.querySelectorAll(".sidebar .nav-link").forEach(function (lien) {
            if (replie) {
                lien.title = lien.dataset.label;
            } else {
                lien.removeAttribute("title");
            }
        });
    }

    appliquer(racine.classList.contains("menu-replie"));

    bouton.addEventListener("click", function () {
        var replie = !racine.classList.contains("menu-replie");
        appliquer(replie);
        try {
            localStorage.setItem("menu-replie", replie ? "1" : "0");
        } catch (e) {}
    });
})();
