# IMPACT'LAB 360 — Planification (M05 à M08), première version

Date : 14/11/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026 (IL-GDC-CDC-IL360-2026-001), bloc B. Désigné « le CDC » ci-dessous.

## But

Remplacer les classeurs MAB par une base : on saisit le plan stratégique une fois, la matrice d'actions budgétisée (MAB) et le PTBA d'une année en découlent, et aucun total n'est saisi à la main. Cette version couvre le premier scénario de démonstration du CDC (§16.4) : créer un plan de 5 ans, générer la MAB avec budgets annuels et cumul, en déduire le PTBA de la première année avec son chronogramme mensuel.

## Périmètre

| Module du CDC | Couvert ici | Reporté |
|---|---|---|
| M05 Plan stratégique | plan (année de début, durée de 3 à 5 ans, statut), objectifs, axes, actions avec département et référent ; un seul plan « en exécution » | diagnostic FFOM/PESTEL et problématiques, éditeur du document de stratégie, versions du plan, hiérarchie paramétrable, lien ODD, import de la MAB Excel |
| M06 Indicateurs | une fiche par indicateur, référence, cible par année, cible de période calculée (cumul ou dernière valeur) | désagrégation, bibliothèque, correspondance projet ↔ plan, taux de réalisation (demande les réalisations, M09 à M11) |
| M07 MAB | budget, financement extérieur et fonds propres par action et par année ; cumuls, sous-totaux, besoin à mobiliser, taux de couverture calculés ; contrôles ; export Excel à formules actives | financement par partenaire, scénarios, comparaison avec l'exécution |
| M08 PTBA | génération depuis le plan, budget par nature, chronogramme mensuel, règle d'équilibre paramétrable, écart avec la MAB, export Excel | fiches de préparation des entités, comité budgétaire, circuit d'adoption CA/AG (bloc Gouvernance), plan de trésorerie, révisions, document descriptif |

## Données

Application Django `apps.planification`.

- `PlanStrategique` : intitulé, code, année de début, durée, statut. Ses années se calculent.
- `ObjectifStrategique` → `AxeStrategique` → `Action` (libellé, objectif spécifique, résultats attendus, département, référent).
- `Indicateur` (action, libellé, unité, mode d'agrégation, référence) et `CibleAnnuelle` (indicateur, année, valeur).
- `BudgetAnnuel` (action, année, budget, financement extérieur, fonds propres), en FCFA entiers.
- `PTBA` (plan, année, statut, plafond personnel + fonctionnement, 40 % par défaut) et `LignePTBA` (action, cinq natures de dépense, financement extérieur, mois d'exécution).

Le référent est un nom libre : il sera relié à la fiche personne unique quand le socle IMPACT'LAB 360 existera.

## Règles de calcul

Module `calculs.py`.

- Cumul = somme des années du plan. Sous-total d'un axe = somme de ses actions ; d'un objectif = somme de ses axes ; total du plan = somme des objectifs.
- Besoin à mobiliser = budget − financement extérieur − fonds propres. Taux de couverture = financements / budget.
- Contrôles de la MAB (M07-04) : action sans indicateur, indicateur sans cible, action sans responsable, financement supérieur au budget d'une année.
- PTBA de l'année N : une ligne par action ayant un budget ou une cible en N. Le budget N de la MAB est d'abord placé en « activités », le financement extérieur est repris ; la ventilation par nature se saisit ensuite.
- Règle d'équilibre : (personnel + fonctionnement) / budget total du PTBA ≤ plafond.
- Contrôles du PTBA : écart entre le budget de la ligne et le budget N de la MAB, ligne sans mois planifié, financement supérieur au budget, règle d'équilibre dépassée.

Dans les exports Excel, chaque sous-total additionne explicitement chacune de ses lignes filles, ce qui exclut l'oubli d'un axe relevé dans la MAB 2026 (CDC §1.2).

## API

Sous `/api/planification/` : `plans/`, `plans/<id>/`, `plans/<id>/mab/`, `plans/<id>/mab/export/`, `objectifs/`, `axes/`, `actions/`, `indicateurs/` (création, puis `<id>/` pour modifier ou supprimer), `budgets/` et `cibles/` (création ou mise à jour par action + année, indicateur + année), `ptbas/`, `ptbas/<id>/`, `ptbas/<id>/export/`, `lignes-ptba/<id>/`.

Lecture : direction, MERL, responsable, finances. Écriture : direction, responsable, finances.

## Écrans

- `/planification` : liste des plans et création.
- `/planification/:id` : onglet MAB (tableau arborescent objectif > axe > action, une mesure affichée à la fois sur toutes les années, saisie en ligne, anomalies, export) et onglet PTBA (choix de l'année, génération, natures, chronogramme, contrôles, export).

## Tests

Tests avec base sur le scénario de démonstration (2 objectifs, 3 axes, 4 actions) : totaux et cumuls, cibles de période, contrôles, génération du PTBA, règle d'équilibre, formules des exports, droits par rôle.

## Questions ouvertes

- Règle des 40 % : le CDC parle d'un plafond « des actions ». On l'applique au budget total du PTBA ; à confirmer (le dénominateur pourrait être le seul budget des activités).
- Le classeur « Matrice d'actions budgétisée 2026 » n'a pas été fourni : le plan 2026-2030 réel est à saisir ou à importer dans une version suivante.
