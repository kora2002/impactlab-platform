# M22 — Représentations régionales et pays (IMPACT'LAB 360)

## But

Gérer le siège et les représentations (Bouaké, Korhogo, San Pedro, futurs Green Digital Centers et implantations pays) comme des entités rattachées, chacune avec son responsable, son équipe, sa devise et ses projets, et donner au siège une vue consolidée en FCFA. Exigences M22-01 à M22-06 du cahier des charges ; l'installation d'une représentation suit l'article 23 des statuts.

## Périmètre retenu (« Tout, simplifié »)

| Exigence | Fait ici | Reste |
| :-- | :-- | :-- |
| M22-01 Arborescence (E) | Siège, représentations régionales, représentations pays, antennes ; responsable (compte), équipe (comptes affectés), devise, seuils, caisse et comptes en champs simples ; projets rattachés. | Seuils et caisse indicatifs : non appliqués au circuit des réquisitions (M18) ni à la caisse de la comptabilité. |
| M22-02 Installation (E) | Installation en un formulaire : acte de création (référence, date, pièce) exigé pour une représentation, rattachement, nomination du responsable (affecté à l'entité et notifié), paramètres repris d'une entité modèle. | Évaluation des risques obligatoire à l'ouverture d'une représentation (M28-07) ; modèles d'entité nommés distincts des entités réelles. |
| M22-03 Multi-devises (I) | Devise locale (code ISO) et valeur d'une unité en FCFA ; seuils convertis en FCFA ; budgets des projets en FCFA avec leur équivalent en devise locale ; total consolidé en FCFA. | Saisie comptable en devise locale, historique des taux, plan de paie et fiscalité par pays. |
| M22-04 Cloisonnement (E) | Clé étrangère facultative `entite` sur `projets.Projet` ; `GET /api/entites/projets/?entite=` filtré et cloisonné ; `/api/projets/` cloisonné (portefeuille, fiche, activités, clôture, tâches, tranches) ; filtre par entité sur l'écran Projets (sous-entités comprises, « Non rattachés ») ; rattachement d'un projet par la Direction depuis l'onglet « Projets par entité ». | Le cloisonnement n'est pas appliqué aux autres modules (une ligne dans chaque vue, hors de ce module) ; PTBA et budgets par entité agrégés dans le PTBA global ; entités en texte à relier : `personnel.Agent.entite` (texte, « Siège » par défaut), `partenariats.Partenaire.entites` (texte libre) ; `risques` n'a pas de niveau « entité ». |
| M22-05 Comparatif (I) | Par entité : nombre de projets, budget en FCFA et en devise locale, bénéficiaires suivis (mesure d'impact, M26), membres de l'équipe ; total consolidé. | Trésorerie, conformité, activités réalisées par entité. |
| M22-06 Multilingue (I) | — | Interface en anglais. |

Hors périmètre : aucun service extérieur (taux de change saisis à la main, pas de flux de cotation).

## Données (`apps.entites`)

- `Entite` : nom (unique), type (`siege`, `regionale`, `pays`, `antenne`), parent (entité de rattachement, protégée), ville, pays (Côte d'Ivoire par défaut), responsable (compte), date de nomination, devise (XOF par défaut), `taux_fcfa` (valeur d'une unité de la devise en FCFA, 1 pour le XOF), `seuil_caisse` et `seuil_validation` (devise locale, 0 = non fixé), caisse (libellé), comptes (texte, un par ligne), acte de création (référence, date, fichier).
- `Affectation` : compte (unique), entité (protégée : on ne supprime pas une entité qui a une équipe), date. Un compte n'appartient qu'à une entité ; sans affectation, il relève du siège.
- `projets.Projet.entite` : clé étrangère facultative, protégée (on ne supprime pas une entité qui porte des projets).

Données initiales proposées (à saisir par la Direction, pas de migration de données) : siège « Siège Abidjan » (Abidjan, XOF) ; représentations régionales « Bouaké », « Korhogo » et « San Pedro », rattachées au siège, en XOF, chacune avec l'acte de création voté.

## Règles

1. Un seul siège, rattaché à aucune entité ; toute autre entité est rattachée à une entité qui n'est pas une antenne. Une entité ne se rattache ni à elle-même ni à l'une de ses sous-entités ; une entité qui a des sous-entités ne devient pas une antenne.
2. Une représentation (régionale ou pays) exige l'acte de création : référence et date (statuts, art. 23). La pièce est facultative ; une antenne n'exige pas d'acte.
3. Installation depuis un modèle : devise, taux et seuils sont repris de l'entité modèle, sauf ceux saisis dans le formulaire.
4. Devise : code de trois lettres, mis en majuscules ; le XOF vaut toujours 1 FCFA ; le taux d'une autre devise est strictement positif. Quand la devise passe à une autre que le XOF (y compris à l'installation, si elle diffère de celle du modèle), le taux est exigé dans la même demande.
5. Nomination : le responsable rejoint l'équipe de l'entité (et quitte la précédente), la date de nomination est celle du jour si elle n'est pas saisie, il reçoit une notification. Un compte n'est responsable que d'une entité ; le responsable ne peut pas être retiré de l'équipe, ni affecté ailleurs, tant qu'un autre n'est pas nommé.
6. Cloisonnement : la Direction, les comptes affectés au siège et les comptes sans affectation voient tout ; un compte affecté à une autre entité ne voit que cette entité, celles qui lui sont rattachées et leurs projets (liste des entités, fiche, projets, comparatif, portefeuille et fiche projet, activités, clôture, tâches, tranches). Une activité, une tâche ou une tranche ne se crée ni ne se déplace vers un projet hors de ce périmètre (refus 400).
7. Lecture de `/api/entites/` : mêmes rôles que `/api/projets/` (Direction, MERL, responsables, finances ; pas le terrain, car la fiche montre caisse et comptes bancaires). Écritures (installation, modification, nomination, équipe, suppression) réservées à la Direction. Seule la Direction change l'entité d'un projet ; un projet créé par un compte cloisonné est rattaché d'office à l'entité de ce compte, celui d'un autre compte reste non rattaché. Retirer un compte absent de l'équipe, ou désigné autrement que par son identifiant numérique, est refusé (400).
8. Une entité qui a des sous-entités, des projets ou une équipe ne se supprime pas (sinon ses membres, sans affectation, verraient tout) ; l'écran demande confirmation avant de supprimer.
9. Comparatif : budgets des projets en FCFA (tels que saisis) et leur équivalent en devise locale (budget ÷ taux) ; bénéficiaires = personnes distinctes suivies par la mesure d'impact sur les projets de l'entité, comptées une seule fois au total ; ligne « Projets non rattachés » pour ceux qui voient tout.

## API (`/api/entites/`)

`` (GET liste à plat, POST installation, multipart pour la pièce, champ `modele`), `<id>/` (GET fiche avec seuils en FCFA, équipe, sous-entités, projets ; PATCH ; DELETE), `<id>/affecter/` et `<id>/retirer/` (POST `{compte}`), `comptes/` (Direction), `projets/?entite=<id>|aucune`, `comparatif/`. Rattachement d'un projet : `PATCH /api/projets/<id>/ {entite}`.

## Écrans

- `/entites` (menu Gouvernance → « Entités et représentations ») : onglets Arborescence (et formulaire d'installation pour la Direction), Tableau comparatif, Projets par entité (filtre et rattachement).
- `/entites/:id` : paramètres et devise (une nouvelle devise demande son taux), type et rattachement enregistrés ensemble, installation (acte, responsable), équipe, sous-entités, projets portés.
- `/projets` : liste déroulante « Toutes les entités » au-dessus du portefeuille ; une entité montre aussi les projets de ses sous-entités, « Non rattachés » ceux sans entité.

## Tests

Installation depuis un modèle et nomination ; contrôles de l'arborescence et de l'acte ; devise et taux, taux exigé au changement de devise ; droits de lecture et d'écriture ; équipe et responsable unique, retrait refusé ; suppression refusée tant que l'équipe n'est pas vide ; rattachement réservé à la Direction ; cloisonnement des projets, activités, tâches et tranches ; comparatif et consolidation ; liste des comptes.

## Questions ouvertes

- Un compte d'une représentation voit-il aussi les antennes qui lui sont rattachées (choix retenu) ou seulement son entité ?
- Les responsables d'entité doivent-ils modifier eux-mêmes caisse, comptes et seuils de leur entité (aujourd'hui : Direction seule) ?
- Seuils par défaut des représentations (plafond de caisse, seuil de remontée au siège) et leur branchement sur le circuit des réquisitions.
- Organe qui crée une représentation (CA ou AG selon l'art. 23) et forme de l'acte attendu.
- Modèles d'entité : reprendre une entité existante (choix retenu) ou tenir des modèles nommés (« Green Digital Center », « Représentation pays hors UEMOA ») ?
