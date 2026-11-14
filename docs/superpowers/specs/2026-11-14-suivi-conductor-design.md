# Suivi-évaluation DOT Conductor — conception

Date : 14/11/2026. Source : « Cahier des charges — Tableau de bord Excel de suivi-évaluation (DOT Conductor) » du 11/11/2026 (désigné « le CDC » ci-dessous).

## But

Reprendre dans la plateforme les données de DOT Conductor pour suivre un Round : indicateurs face aux cibles, fiche par Jeune Leader (JL) et par Jeune Pair (JP), alertes, historique des relevés. Le CDC décrit un classeur Excel ; on réalise la même chose en module web. La saisie reste dans Conductor.

## Périmètre

Dans le périmètre : import des 8 rapports, calcul des indicateurs, alertes, contrôles d'import, écrans de consultation, historique automatique.

Hors périmètre de cette version :

- lecture du rapport « Résumé de la présence » au format large de 38 colonnes (on attend le format long de l'annexe A) ;
- rattachement des JP au registre `Beneficiaire` (à traiter avec le registre unique d'IMPACT'LAB 360) ;
- export Excel du classeur ; le PDF s'obtient par l'impression du navigateur ;
- comparaison entre Rounds.

## Données

Application Django `apps.conductor`. Les tables sont un miroir de Conductor, rechargé à chaque import, et portent toutes le champ `round`.

| Modèle | Source (annexe A du CDC) | Clé |
|---|---|---|
| `JeunePair` | tbl_JP | `id_jp` + `cohorte` |
| `JeuneLeader` | tbl_JL, tbl_Apprentissage, tbl_Connexion fusionnés | `email` |
| `PresenceJL` | tbl_PresenceJL (format long) | — |
| `PresenceJour` | tbl_PresenceJour | — |
| `Anomalie` | tbl_Anomalies | — |
| `Doublon` | tbl_Doublons | `groupe` + `email` |
| `CibleCohorte` | tbl_Cibles (saisie) | `round` + `cohorte` |
| `ImportConductor` | journal des imports | — |
| `ReleveKPI` | onglet HISTORIQUE | `round` + `date_ref` + `code` |

Les cibles du Round 3 sont préchargées par migration (cohortes 1 à 3, 750 JP chacune, 70 % de femmes, 135 PDH, seuil de présence 70 %, inactivité 30 jours).

## Import

`POST /api/conductor/import/` avec `table`, `fichier` (CSV UTF-8 ou XLSX), `round`, `date_ref`.

- Les en-têtes sont ceux de l'annexe A, comparés sans accent, casse ni séparateur.
- Les valeurs brutes de Conductor sont acceptées : « 9 / 14 », « 92.86 % », « — », « Nov 11, 2026 », « Jun 12, 2026 (151 days ago) », « Cohorte : 2 », « N/A », statuts en anglais.
- `ID_JP` absent : `NOM|AAAA-MM-JJ`. `Est_test` absent : oui si le nom ou l'e-mail contient « test ».
- Chaque import remplace les lignes du Round pour la table. Exceptions : `JeuneLeader` est mis à jour par e-mail (trois rapports l'alimentent) et `Doublon.traite` est conservé.
- Une baisse de plus de 2 % du nombre de lignes par rapport à l'import précédent est signalée.
- Après chaque import, les indicateurs du jour sont enregistrés dans `ReleveKPI`.

`date_ref` (date de relevé du dernier import effectué) sert de « aujourd'hui » dans tous les calculs. Importer après coup un relevé plus ancien ramène donc les calculs à cette date et complète l'historique.

## Règles de calcul

Module `indicateurs.py`, fonctions pures sur des listes de dictionnaires.

- **À compter** : fiche non test, du Round choisi. Dans les totaux du Round, un JP présent dans deux cohortes compte une fois.
- **Enregistrés** : tous les JP à compter. **Inscrits** : ceux qui ont une classe. JP1, JP7 et JP8 portent sur les enregistrés ; JP3 à JP6, JP9 et JP10 sur les inscrits.
- **Statut calculé** : Abandon si statut « Abandonné » ou motif saisi ; sinon Non démarré si présence nulle ou vide ; sinon Terminé si présence ≥ seuil (70 %) ; sinon En cours.
- **Prorata** : cible attendue = cible × jours écoulés / durée de la cohorte, bornée entre 0 et la cible.
- **Couleur** : vert si valeur ≥ 100 % de la cible attendue, orange de 85 à 100 %, rouge en dessous, aucune sans cible.
- Indicateurs JP1 à JP10, JL1 à JL6, ORG1, DQ1 selon la section 4 et l'annexe B du CDC.

Alertes (section 7 du CDC) : cohorte en retard, JP à risque (présence < 70 % après 4 séances), JP jamais venu (inscrit depuis plus de 14 jours), présence non saisie, saisie anormale, JL inactif (30 jours), formation JL en retard (< 50 % à mi-cohorte), cible genre manquée, doublon potentiel (≥ 70 %, rouge à 99 %).

Choix faits là où le CDC est ambigu :

- « mi-cohorte » : milieu de la dernière cohorte commencée à `date_ref` ;
- JL3 : moyenne sur les JL dont le nombre de modules prévus est connu ;
- un JP « En cours » dont le nombre de séances est inconnu (présence quotidienne absente pour lui) reste signalé à risque ; seuls ceux dont on sait qu'ils ont eu moins de 4 séances sont écartés ;
- `Est_test` déduit du nom ou de la partie de l'e-mail avant « @ », jamais du domaine.

## API

Sous `/api/conductor/` : `rounds/`, `synthese/`, `jl/`, `jl/<id>/`, `jp/`, `jp/<id>/`, `alertes/`, `doublons/`, `historique/`, `import/`, `imports/`, `modele/<table>/`, `cibles/`, `cibles/<id>/`.

Lecture : direction, MERL, responsable. Import, cibles, doublons traités : direction, MERL. Le téléphone et l'e-mail ne sont renvoyés qu'à la direction et au MERL.

## Écrans

Page `/conductor` à onglets : Synthèse, Jeunes Leaders (classement), Jeunes Pairs, Alertes, Historique, Import. Pages `/conductor/jl/:id` et `/conductor/jp/:id` pour les fiches, imprimables en A4 paysage. Couleurs de l'annexe D du CDC.

## Tests

Tests unitaires sans base de données sur la lecture des valeurs et sur les règles de calcul, dont les cas du CDC : formation 9/14 = 64,3 %, JL inactif à 37 jours, doublon à 99 % en rouge. La recette sur les totaux réels de l'annexe F se fera avec les exports du Round 3.

## Questions ouvertes

- Conductor permet-il un export, et dans quel format réel ?
- JP7 : le CDC donne 72,3 %, valeur obtenue sur les inscrits (1 211 / 1 675), alors que sa formule divise par les enregistrés (1 306 / 1 809 = 72,2 %). On applique la formule.
- Cibles « à fixer » : achèvement JP, déploiement JL.
