# IMPACT'LAB 360 — Projets, activités et suivi (M09 à M11), première version

Date : 14/11/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026 (IL-GDC-CDC-IL360-2026-001), bloc B. Désigné « le CDC » ci-dessous. Suite de la planification (M05 à M08), voir `2026-11-14-planification-il360-design.md`.

## But

Suivre l'exécution du plan : chaque projet est rattaché aux actions du plan stratégique, se découpe en activités et en tâches, et les réalisations saisies à la clôture d'une activité remontent dans la MAB, qui affiche alors un taux de réalisation par indicateur. Les conventions de financement et leurs tranches se suivent sur la fiche du projet.

## Périmètre

| Module du CDC | Couvert ici | Reporté |
|---|---|---|
| M09 Programmes et projets | fiche projet (code généré, programme, type de financement, phase, dates, budget, chef de projet), rattachement à une ou plusieurs actions du plan, conventions par bailleur avec devise et taux de la convention, tranches (prévu, reçu, solde, condition) | budget au format bailleur, taux du jour et taux moyen pondéré, cofinancement en nature, dispositifs obligatoires et blocage du passage en exécution, avenants, zones, entité, équipe, fiche bailleur enrichie |
| M10 Activités et tâches | activités puis tâches avec responsable, dates prévues, statut et avancement ; clôture d'une activité avec saisie des réalisations d'indicateurs | Gantt, Kanban, calendrier, « Mes tâches », sous-tâches, dépendances, pièces jointes, feuilles de temps, liens achats et missions, notifications, événements, désagrégation par sexe et âge |
| M11 Suivi d'exécution | onglet Suivi d'un projet (exécution physique, retards, indicateurs, tranches), portefeuille des projets, taux de réalisation dans la MAB (M06-07) | génération du rapport mensuel, rapports consolidés, modèles par bailleur, calendrier des échéances de reporting, recommandations de supervision |

## Décisions prises avec l'utilisateur

- **Financement relié, pas dupliqué.** Un `Financement` existant devient la convention d'un projet : il reçoit un lien facultatif vers le projet, une devise et un taux de change, tous avec une valeur par défaut, si bien que les financements déjà saisis restent valides. Les montants restent stockés en FCFA : la page Financements et le tableau de bord ne changent pas. Un projet peut avoir plusieurs conventions, donc plusieurs bailleurs.
- **Responsables choisis dans une liste d'intervenants**, que la Direction alimente par un formulaire (et l'administration Django). Ce n'est pas un compte utilisateur : stagiaires et bénévoles peuvent être désignés.
- `Programme` et `Bailleur` sont réutilisés tels quels.

## Données

Application Django `apps.projets`.

- `Intervenant` : nom, fonction. Référentiel minimal, à fusionner avec la fiche personne unique quand le socle existera.
- `Projet` : programme, code, intitulé, type de financement (bailleur, cofinancement, fonds propres), phase (identification, formulation, démarrage, exécution, clôture), dates, budget en FCFA entiers, chef de projet, actions du plan.
- `Activite` (projet) et `Tache` (activité) : libellé, responsable, dates prévues, statut (à faire, en cours, en validation, terminé), avancement de 0 à 100. L'activité porte en plus sa date de clôture.
- `Realisation` : activité, indicateur du plan, valeur ; une seule par activité et par indicateur.
- `Tranche` : convention, libellé, date et montant prévus, condition de décaissement, date et montant reçus, en FCFA.

Ajouts à `apps.financements.Financement` : `projet` (facultatif), `devise` (XOF par défaut, EUR, USD), `taux_change` (1 par défaut, FCFA pour une unité de la devise).

## Règles

Module `calculs.py`.

- Code du projet : `IL-GDC-[PROGRAMME]-[ANNÉE]-[N°]`, généré à la création. Le segment programme est le nom du programme en majuscules sans espace ni accent, l'année celle du début, le numéro suit le dernier attribué pour ce programme et cette année. Le code reste modifiable.
- Avancement : 100 si le statut est « terminé » ; sinon, pour une activité qui a des tâches, la moyenne de ses tâches ; sinon la valeur saisie. Exécution physique d'un projet = moyenne de ses activités.
- Retard : date de fin prévue dépassée et statut différent de « terminé ».
- Clôture d'une activité : statut « terminé », date de clôture (aujourd'hui par défaut), et une réalisation par indicateur renseigné. Seuls les indicateurs des actions rattachées au projet sont acceptés. Une valeur vide supprime la réalisation.
- Réalisé d'un indicateur pour une année (année de clôture de l'activité) : somme des réalisations si l'indicateur se cumule, dernière valeur saisie s'il se lit sur la dernière année. Réalisé de la période : même règle que la cible de période.
- Taux de réalisation = réalisé / cible, par année quand les deux existent, et sur la période. Couleur : vert à partir de 80 %, orange de 50 à 79 %, rouge en dessous (M06-07). Les seuils sont des constantes.
- Financement d'un projet : acquis = somme des conventions ; reste à financer = budget − acquis ; reçu = somme des tranches reçues (ou le montant réalisé d'une convention sans tranche) ; solde à recevoir = acquis − reçu.
- Dès qu'une convention a des tranches, son « montant réalisé » est la somme des tranches reçues ; il n'est plus modifiable à la main.
- Contrôles : échéancier différent du montant de la convention, tranche échue non reçue en totalité.

## API

Sous `/api/projets/` : liste et création, `<id>/` (fiche calculée, modification, suppression), `intervenants/`, `actions-du-plan/`, `activites/`, `activites/<id>/`, `activites/<id>/cloturer/`, `taches/`, `taches/<id>/`, `tranches/`, `tranches/<id>/`. Les conventions passent par `/api/financements/` existant.

Droits : projets, activités, tâches et clôture comme la planification (lecture : direction, MERL, responsable, finances ; écriture : direction, responsable, finances). Conventions et tranches : direction et finances. Intervenants : écriture réservée à la direction.

La matrice `/api/planification/plans/<id>/mab/` renvoie en plus, pour chaque indicateur : réalisé par année, réalisé de la période, taux et couleur.

## Écrans

- `/projets` : portefeuille (code, intitulé, programme, phase, chef de projet, avancement, retards, reçu sur acquis), création d'un projet, formulaire des intervenants pour la direction.
- `/projets/:id`, trois onglets : Fiche et financement (champs du projet, actions du plan, conventions et tranches), Activités et tâches (saisie en ligne, clôture avec réalisations), Suivi (exécution physique, retards, indicateurs, tranches).
- MAB : la vue « Indicateurs et cibles » affiche le réalisé et le taux coloré.

## Tests

Tests avec base : génération du code, règles d'avancement et de retard, clôture et refus d'un indicateur étranger au projet, remontée dans la MAB (cumul, dernière année, couleurs), calculs et contrôles du financement, synchronisation du montant réalisé, droits par rôle.

## Questions ouvertes

- Le segment programme du code vient du nom du programme ; un sigle dédié sur `Programme` serait plus sûr pour les noms longs.
- L'agent MERL est en lecture seule ; à revoir s'il doit saisir les réalisations.
- Les seuils de couleur du taux de réalisation sont fixes ; le CDC les veut paramétrables.
