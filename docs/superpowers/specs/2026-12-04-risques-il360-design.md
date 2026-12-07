# IMPACT'LAB 360 — Gestion des risques (M28), première version

Date : 04/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc F, module M28 (désigné « le CDC » ci-dessous). Premier des trois modules du Lot 1 qui n'étaient pas commencés (comparatif du 04/12/2026).

## But

Tenir le registre des risques de l'organisation, de ses programmes, projets et partenaires, les coter sur l'échelle 5 × 5 du CDC, suivre leur traitement, les incidents et les recommandations d'audit, et produire le rapport trimestriel des risques au CA. Utilisateurs : CA et comité d'audit, Direction, propriétaires de risques (responsables, chefs de projet), RAF et contrôle interne (modèle des trois lignes de l'IIA).

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M28-01 Politique et appétence | versions de la politique, date d'approbation, lien vers une résolution du CA, score maximal toléré par catégorie | texte versionné de la politique au-delà d'un champ libre |
| M28-02 Registres à plusieurs niveaux | niveaux organisation, programme, projet, partenaire (bailleur) ; risque parent pour relier les registres ; catégories modifiables, préremplies avec les 12 du CDC | niveau entité (attend M22) |
| M28-03 Fiche risque | cause, événement, conséquences, propriétaire, contrôles et leur efficacité, risque inhérent, résiduel et cible, tendance, prochaine revue | échelles et descripteurs paramétrables (l'échelle 1 à 5 est fixe) |
| M28-04 Cartographie | carte 5 × 5 à une date, filtrable par programme, projet et catégorie ; comparaison de deux dates | filtre par entité |
| M28-05 Plans de traitement | stratégie (éviter, réduire, transférer ou partager, accepter), actions avec responsable, échéance, coût et statut | transformation des actions en tâches de projet (M10) |
| M28-08 Incidents | incidents et quasi-incidents : type, projet et risque liés, perte, causes, mesures correctives, leçons, statut | confidentialité et lien avec le dispositif d'alerte éthique (M21) |
| M28-12 Recommandations d'audit | source, mission, responsable, échéance, statut, preuve ; taux de mise en œuvre | pièces jointes |
| M28-15 Rapport trimestriel au CA | calculé à l'écran et exporté en Excel | revue annuelle par le BE, envoi au CA |
| M28-06, 07, 09 | — | indicateurs clés calculés, évaluation obligatoire aux étapes, diligence sur les listes de sanctions |
| M28-10, 11, 13, 14 (priorité I) | — | risques E&S, matrice risques-contrôles, continuité, assurances |

## Données

Application Django `apps.risques`.

- `Categorie` : code, libellé, ordre, active. Une migration de données crée les 12 catégories du CDC.
- `Politique` : version, date d'approbation, résolution du CA (facultative, `gouvernance.Resolution`), texte. `SeuilAppetence` : politique, catégorie, score maximal toléré (1 à 25). La politique en vigueur est la plus récemment approuvée.
- `Risque` : intitulé, niveau, programme, projet ou bailleur selon le niveau, risque parent, catégorie, cause, événement, conséquences, propriétaire (`projets.Intervenant`), contrôles existants, efficacité des contrôles, stratégie de traitement, probabilité et impact cibles, statut (actif ou clos). Sa référence affichée est `R-` suivi de son numéro.
- `Evaluation` : risque, date, probabilité et impact inhérents, probabilité et impact résiduels (1 à 5), commentaire. Une cotation n'est jamais écrasée : chaque revue ajoute une évaluation.
- `ActionTraitement` : risque, libellé, responsable, échéance, coût en FCFA, statut (à faire, en cours, faite, abandonnée).
- `Incident` : date, titre, type (perte, fraude, sécurité, données, protection, autre), quasi-incident, description, projet et risque liés, perte en FCFA, causes, mesures correctives, leçons apprises, statut (déclaré, analysé, clos).
- `Recommandation` : source (commissaire aux comptes, audit d'un bailleur, contrôle interne, autre), mission, date d'émission, libellé, responsable, échéance, statut (à lancer, en cours, mise en œuvre, abandonnée), preuve, risque lié.

## Règles

Module `calculs.py`.

- Score = probabilité × impact. Niveau : 1 à 4 faible, 5 à 9 modéré, 10 à 16 élevé, 20 à 25 critique (échelle du CDC).
- La cotation courante d'un risque est sa dernière évaluation. Tendance : comparaison des scores résiduels des deux dernières évaluations (hausse, baisse, stable).
- Prochaine revue = date de la dernière évaluation + 12, 6, 3 ou 1 mois selon le niveau résiduel ; un risque actif sans évaluation ou dont la revue est passée est signalé.
- Hors appétence : score résiduel supérieur au seuil de sa catégorie dans la politique en vigueur.
- Escalade (circuit « risque élevé / critique » du CDC) : élevé, à porter à la Direction ; critique, à la Direction et au PCA avec information du CA. La première version les liste ; elle n'envoie pas d'alerte.
- Carte à une date : pour chaque risque actif, sa dernière évaluation à cette date ; un risque sans évaluation à cette date n'y figure pas. Comparaison : score de chaque risque aux deux dates et sens du mouvement.
- Action de traitement ou recommandation en retard : échéance passée et statut ni terminé ni abandonné.
- Taux de mise en œuvre des recommandations = mises en œuvre / (toutes − abandonnées).
- Rapport du trimestre T de l'année A : risques élevés et critiques à la fin du trimestre, risques dont le score a changé pendant le trimestre, risques hors appétence, revues en retard, incidents du trimestre avec leurs pertes, actions de traitement par statut et en retard, recommandations ouvertes, en retard et taux de mise en œuvre.

## API

Sous `/api/risques/` : `categories/`, `politiques/`, `seuils/` (création ou mise à jour par politique + catégorie), `risques/` (liste avec cotation courante, filtres), `risques/<id>/` (fiche avec évaluations et actions), `evaluations/`, `actions/`, `carte/?date=&comparer=&programme=&projet=&categorie=`, `incidents/`, `recommandations/`, `rapport/?annee=&trimestre=` et `rapport/export/`.

Lecture : direction, MERL, responsable, finances. Écriture : direction, responsable, finances. Catégories, politique et seuils : direction seulement.

## Écrans

- `/risques`, onglets dans l'adresse : Cartographie (carte, comparaison, risques à escalader, revues en retard), Registre (liste filtrable, création), Incidents, Recommandations d'audit, Rapport au CA (choix du trimestre, export Excel), Politique (catégories, versions, seuils).
- `/risques/:id` : fiche, historique des cotations et nouvelle évaluation, actions de traitement.
- Entrée « Risques » dans la rubrique Impact du menu, bloc F du CDC.

## Tests

Seuils des niveaux, ajout de mois en fin de mois, cotation courante, tendance, prochaine revue et retard, appétence de la politique en vigueur, escalade, carte à une date et comparaison, taux des recommandations, contenu du rapport trimestriel, export, droits par rôle, validations (cotes de 1 à 5, objet requis selon le niveau), catégories créées par la migration.

## Questions ouvertes

- La déclaration d'un incident est réservée aux rôles qui écrivent dans le module ; le CDC laisse entendre que toute personne peut déclarer.
- Les incidents de fraude ou de protection sont visibles par tous les rôles en lecture tant que M21 n'existe pas.
- Échelles de probabilité et d'impact : leurs descripteurs (financier, personnes, réputation, activités) sont à fournir par Impact'Lab.
