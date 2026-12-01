# Journal de bord

Ce qui a été fait à chaque session, la plus récente en haut. Les décisions et règles sont dans `CLAUDE.md`.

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
