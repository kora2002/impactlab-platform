# IMPACT'LAB 360 — Suivi-évaluation (M25), première version : le pilotage

Date : 04/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc F, module M25 (désigné « le CDC » ci-dessous). Deuxième des trois modules du Lot 1 qui n'étaient pas commencés ; l'utilisateur a choisi de construire d'abord le pilotage du suivi-évaluation, la collecte ensuite.

## But

Donner à chaque projet son plan de suivi-évaluation validé, son calendrier d'évaluations obligatoire, ses évaluations notées sur les critères de l'OCDE avec la réponse de la Direction, et tenir le registre des retours et plaintes des bénéficiaires. Utilisateurs : chargé(e) de suivi-évaluation (rôle MERL), chargé(e)s de projets, Direction.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M25-01 Plan de S&E | un plan par projet, lignes générées depuis les indicateurs des actions rattachées au projet (définition, méthode, source, fréquence, responsable, référence, cible), budget S&E proposé à 5 % du budget, validation par le S&E puis par la Direction, contrôles | lien au cadre logique au-delà des indicateurs du plan stratégique |
| Calendrier d'évaluation | plan de S&E, situation de référence, mi-parcours (projets d'au moins 12 mois), finale, suivi d'impact à 12, 24 et 36 mois ; dates générées puis modifiables ; échéances à venir, proches, en retard, réalisées | suivi d'impact compté depuis la sortie de chaque bénéficiaire (compté ici depuis la fin du projet) |
| M25-10 Évaluations | type, interne ou externe, évaluateur, dates, statut, matrice des six critères du CAD de l'OCDE notés de 1 à 4 avec commentaire, conclusion | termes de référence types, recrutement de l'évaluateur (M16), suivi des livrables |
| M25-11 Réponse de la Direction | chaque recommandation acceptée, partiellement acceptée ou rejetée (motif obligatoire si non acceptée) devient une action avec responsable, échéance et statut | — |
| M25-13 Redevabilité | registre des retours et plaintes : canal, type, projet, bénéficiaire, cas sensible, réponse, délai | transfert des cas sensibles vers M21, restitution aux communautés |
| M25-02, 03, 05, 08, 09, 12, 15 | — | théorie du changement, formulaires et collecte, enquêtes de référence et finale, mise à jour automatique des indicateurs, qualité des données, consentement |

## Données

Application Django `apps.suivi_evaluation`.

- `PlanSE` : projet (un plan par projet), budget S&E en FCFA, statut (brouillon, soumis, validé par le S&E, validé par la Direction), dates des deux validations.
- `LignePlan` : plan, indicateur du plan stratégique (facultatif), libellé, définition, méthode de collecte, source, fréquence, responsable (`projets.Intervenant`), valeur de référence, cible du projet.
- `Echeance` : projet, type (plan de S&E, référence, mi-parcours, finale, impact à 12, 24, 36 mois), date prévue, date de réalisation, commentaire ; une par type et par projet.
- `Evaluation` : projet, intitulé, type (mi-parcours, finale, thématique, autre), mode (interne, externe), évaluateur, dates, statut (préparation, en cours, rapport remis, clôturée), critères (note de 1 à 4 et commentaire par critère du CAD), conclusion.
- `RecommandationEvaluation` : évaluation, libellé, réponse de la Direction (en attente, acceptée, partiellement acceptée, rejetée), motif, action décidée, responsable, échéance, statut (à lancer, en cours, réalisée, abandonnée).
- `Retour` : date de réception, canal, type (plainte, suggestion, question, félicitation), cas sensible, projet, bénéficiaire, objet, description, statut (reçu, en traitement, répondu, clos), réponse, date de réponse.

## Règles

Module `calculs.py`.

- Budget S&E proposé à la création du plan : 5 % du budget du projet, arrondi au franc.
- Calendrier : plan de S&E à la date de début ; référence 3 mois après le début ; mi-parcours à mi-durée si le projet dure au moins 12 mois ; finale à la date de fin ; impact à 12, 24 et 36 mois après la fin. Sans date de fin, seules les deux premières échéances sont créées. Régénérer crée les échéances manquantes sans toucher aux dates déjà en place.
- État d'une échéance : réalisée si elle a une date de réalisation ; sinon en retard si la date prévue est passée, proche si elle tombe dans les 30 jours, à venir au-delà.
- Lignes du plan : générées pour chaque indicateur des actions rattachées au projet qui n'est pas encore dans le plan, avec la référence de l'indicateur et sa cible de période.
- Contrôles du plan : ligne sans méthode, sans source, sans fréquence, sans responsable ou sans valeur de référence ; indicateur du projet absent du plan.
- Circuit du plan : brouillon → soumis (au moins une ligne) → validé par le S&E (MERL ou Direction) → validé par la Direction (Direction) ; renvoi en brouillon par le MERL ou la Direction. Les lignes ne se modifient qu'en brouillon.
- Note d'une évaluation : moyenne des critères notés.
- Recommandations : en retard si l'échéance est passée et que l'action n'est ni réalisée ni abandonnée ; taux de mise en œuvre = réalisées / acceptées ou partiellement acceptées non abandonnées.
- Retours : délai de réponse cible de 15 jours ; un retour non répondu au-delà est en retard ; la date de réponse se pose seule au passage en « répondu » ou « clos ».

## API

Sous `/api/suivi-evaluation/` : `tableau-de-bord/`, `projets/<id>/` (plan, lignes, contrôles, calendrier, évaluations du projet), `plans/`, `plans/<id>/`, `plans/<id>/generer-lignes/`, `plans/<id>/<soumettre|valider-se|valider-de|renvoyer>/`, `lignes/`, `lignes/<id>/`, `echeances/` (toutes, avec leur état), `echeances/generer/`, `echeances/<id>/`, `evaluations/`, `evaluations/<id>/`, `recommandations/`, `recommandations/<id>/`, `retours/`, `retours/<id>/`.

Lecture : direction, MERL, responsable, finances. Écriture : direction, MERL, responsable.

## Écrans

- `/suivi-evaluation`, onglets dans l'adresse : Tableau de bord (un projet par ligne), Calendrier (toutes les échéances), Évaluations, Retours et plaintes.
- `/suivi-evaluation/projets/:id` : plan de S&E et son circuit de validation, calendrier du projet, évaluations du projet.
- `/suivi-evaluation/evaluations/:id` : matrice des critères, recommandations et réponse de la Direction.
- Entrée « Suivi-évaluation » dans la rubrique Impact du menu.

## Tests

Budget par défaut, génération du calendrier (projet long, projet court, sans date de fin, régénération), état des échéances, génération des lignes, contrôles, circuit de validation et droits par étape, verrouillage des lignes, motif obligatoire, taux des recommandations, retards et délais des retours, tableau de bord, droits par rôle.

## Questions ouvertes

- Délai de réponse aux plaintes : 15 jours retenus faute de valeur dans le CDC.
- Le suivi d'impact devra se compter depuis la sortie de chaque bénéficiaire quand la collecte existera (M25, M26).
