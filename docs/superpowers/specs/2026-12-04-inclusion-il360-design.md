# IMPACT'LAB 360 — Genre et inclusion (M27), première version : registre, cibles, tableau de bord

Date : 04/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc F, module M27 (désigné « le CDC » ci-dessous). Troisième et dernier module du Lot 1 qui n'était pas commencé ; l'utilisateur a choisi de construire d'abord le registre inclusif, les cibles et le tableau de bord, les marqueurs et le budget ensuite.

## But

Savoir, pour chaque cohorte et chaque programme, combien de femmes, de jeunes, de personnes handicapées et de personnes vulnérables sont accompagnées, et alerter dès la sélection quand une cohorte s'écarte des cibles d'inclusion. Utilisateurs : point focal genre et inclusion et chargé(e) de S&E (rôle MERL), responsables de programmes, Direction.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M27-03 Registre des bénéficiaires | profil d'inclusion par bénéficiaire : 6 questions courtes du Washington Group, critères de vulnérabilité paramétrables, consentement obligatoire, accès réservé à la Direction et au MERL ; retrait du consentement = effacement des réponses | auto-déclaration par le bénéficiaire lui-même (portail M24) |
| M27-04 Cibles d'inclusion | cibles par cohorte (parts minimales de femmes, de personnes handicapées, de personnes vulnérables, de jeunes), composition calculée sur les inscriptions validées et sur les candidatures, alertes | cibles par projet |
| M27-08 Désagrégation | tableau de bord genre et inclusion par programme et cohorte : sexe, tranche d'âge, handicap, vulnérabilité, chaque critère | désagrégation des indicateurs du plan stratégique et des rapports |
| M27-01, 02, 05, 12 | — | analyse genre et inclusion, marqueurs, budget sensible au genre, audit d'accessibilité |

## Données

Application Django `apps.inclusion`. Elle ne modifie ni l'application des bénéficiaires ni celle des inscriptions.

- `CritereVulnerabilite` : code, libellé, ordre, actif. Une migration crée les six critères donnés en exemple par le CDC.
- `ProfilInclusion` : bénéficiaire (un profil par bénéficiaire), consentement et sa date, réponses aux 6 questions du Washington Group (vue, ouïe, mobilité, mémoire et concentration, soins personnels, communication ; 1 aucune difficulté, 2 quelques difficultés, 3 beaucoup de difficultés, 4 ne peut pas du tout), critères de vulnérabilité.
- `CibleInclusion` : cohorte (une par cohorte), parts minimales en pour cent de femmes, de personnes handicapées, de personnes vulnérables et de jeunes.

## Règles

Module `calculs.py`.

- Situation de handicap : au moins une réponse 3 ou 4 (seuil recommandé par le Washington Group) ; non sinon, si les six réponses sont données ; non renseigné dans les autres cas ou sans consentement.
- Vulnérable : au moins un critère coché ; non renseigné sans profil consenti.
- Jeune : 35 ans au plus au début de la cohorte ; tranches d'âge du tableau de bord : moins de 18, 18 à 24, 25 à 35, plus de 35, inconnu.
- Consentement : aucune réponse ni aucun critère sans consentement ; retirer le consentement efface les réponses et les critères.
- Composition d'une cohorte : sur les inscriptions validées et, à part, sur les candidatures (en attente et validées) ; les inscriptions rejetées sont exclues. Les personnes non renseignées sont comptées à part : les parts affichées sont des minimums.
- Alerte : une cible fixée dont la part, sur les candidatures ou sur les inscriptions validées, est inférieure à la cible.
- Tableau de bord : chaque bénéficiaire compte une fois, même inscrit dans plusieurs cohortes du périmètre filtré.

## API

Sous `/api/inclusion/` : `criteres/`, `criteres/<id>/`, `profils/` (bénéficiaires avec leur situation d'inclusion), `profils/<id du bénéficiaire>/` (lecture, enregistrement), `cohortes/` (cibles, composition et alertes), `cibles/<id de la cohorte>/` (enregistrement), `tableau-de-bord/?programme=&cohorte=`.

Profils : Direction et MERL seulement. Cohortes, cibles et tableau de bord : Direction, MERL et responsables. Critères : lecture par ces trois rôles, écriture par la Direction.

## Écrans

- `/inclusion`, onglets dans l'adresse : Tableau de bord, Cibles par cohorte, Profils, Critères.
- `/inclusion/beneficiaires/:id` : saisie du profil d'inclusion d'un bénéficiaire.
- Entrée « Genre et inclusion » dans la rubrique Impact du menu.

## Tests

Règle du handicap (oui, non, incomplet, sans consentement), vulnérabilité, âges et tranches, composition d'une cohorte (validées, candidatures, rejetées exclues, non renseignés) et alertes, consentement obligatoire et effacement au retrait, unicité des bénéficiaires au tableau de bord, critères créés par la migration, droits par rôle.

## Questions ouvertes

- Borne d'âge des jeunes : 35 ans retenus faute de valeur dans le CDC.
- Les cibles par projet attendent un lien direct entre bénéficiaires et projets.
- Les tableaux désagrégés sur de très petits effectifs peuvent laisser deviner une personne : seuil de masquage à décider.
