# Journal de bord

Ce qui a été fait à chaque session, la plus récente en haut. Les décisions et règles sont dans `CLAUDE.md`.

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
