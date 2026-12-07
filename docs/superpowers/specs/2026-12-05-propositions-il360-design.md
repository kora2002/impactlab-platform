# IMPACT'LAB 360 — Formulation des propositions (M29), première version de bout en bout

Date : 05/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc G, module M29 (« le CDC »). Conception validée le 05/12/2026 (périmètre « De bout en bout, simplifié »).

## But

Produire des notes conceptuelles et des propositions techniques et financières conformes au format de chaque bailleur, les faire valider dans l'ordre prévu par le CDC (rédacteur, Responsable Programmes, RAF, DE) avant tout dépôt, et transformer une proposition retenue en projet sans tout ressaisir. Utilisateurs : Responsable Programmes, chargés de projets, S&E, RAF, Direction Exécutive.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M29-01 Modèles par bailleur | modèle : bailleur, langue, sections ordonnées avec consigne et limite de mots ou de caractères, plafond de frais indirects, critères de conformité ; compteur en temps réel par section | création d'un modèle à partir d'un appel reçu (M30) |
| M29-02 Rédaction collaborative | sections assignées à un contributeur avec échéance, validation et verrouillage | fil de commentaires, suivi des modifications, versions |
| M29-03 Bibliothèque | textes réutilisables par catégorie, insérés dans une section en un clic | chiffres clés alimentés par M23, fiches de références générées depuis M09, CV tirés de M15 et M16 |
| M29-04 Budget | lignes par catégorie et activité, quantité × coût unitaire, part cofinancée, taux de frais indirects, devise et taux de change, contrôles de cohérence | grille de coûts de référence |
| M29-05 Capacité | — | tout |
| M29-06 Conformité | contrôles automatiques et liste à cocher, complète avant la validation de la DE | — |
| M29-07 Circuit | rédaction → Responsable Programmes → RAF → DE → validée → soumise ; renvoi motivé à chaque étape, historique des avis | — |
| M29-08 Exports | page d'impression (PDF par le navigateur), fichier pour Word, budget en CSV pour Excel ; plus aucune modification hors rédaction, la version soumise reste figée | export au gabarit exact du bailleur |
| M29-09 Décision | retenue : projet, convention de financement, lignes budgétaires et activités créés ; rejetée : motifs et leçons apprises | reprise du cadre logique, des indicateurs, marqueurs, risques et plan de S&E (texte dans les sections) |
| M29-10 IA | — | tout |

## Données

Application Django `apps.propositions`.

- `Modele` : nom, bailleur facultatif (`financements.Bailleur`), langue (français, anglais), plafond de frais indirects en % (facultatif), critères de conformité (une ligne par critère), notes sur le format du budget.
- `SectionModele` : modèle, ordre, titre, consigne, limite (facultative), unité (mots, caractères).
- `Contenu` (bibliothèque) : titre, catégorie (présentation institutionnelle, chiffres clés, références de projets, CV, méthodologies, politiques et pièces, autre), texte, mis à jour le, auteur.
- `Proposition` : référence PROP-AAAA-NNN, intitulé, type (note conceptuelle, proposition complète), bailleur, programme, modèle facultatif, référence de l'appel, date limite, début et fin prévus, devise (XOF, EUR, USD) et taux de change (FCFA pour une unité), taux de frais indirects en %, plafond de l'appel (FCFA, facultatif), rédacteur, statut (rédaction, chez le Responsable Programmes, chez le RAF, chez la DE, validée, soumise, retenue, rejetée, abandonnée), date de soumission, motifs du rejet, leçons apprises, projet créé.
- `Section` : proposition, ordre, titre, consigne, limite, unité, texte, contributeur (compte), échéance, validée par et le.
- `LigneBudget` : proposition, catégorie (personnel, honoraires et consultants, activités, équipements, déplacements, fonctionnement, autre), libellé, activité (texte), unité, quantité, coût unitaire (FCFA), part cofinancée (FCFA).
- `Critere` (liste de contrôle) : proposition, libellé, coché, coché par et le.
- `Avis` : proposition, étape, décision (transmise, approuvée, renvoyée, soumise, retenue, rejetée, abandonnée), commentaire, auteur, date.

## Règles

Module `calculs.py`.

- Compteur : mots = suites de caractères séparées par des espaces ; caractères = longueur du texte. Une section dépasse si le compte excède la limite.
- Sans modèle, la proposition reçoit les huit sections standard du CDC : contexte et problématique ; théorie du changement et cadre logique ; approche méthodologique, plan de travail et chronogramme ; analyse genre et inclusion ; analyse des risques ; plan de suivi-évaluation ; durabilité et stratégie de sortie ; capacités organisationnelles, références et CV. Avec un modèle, ses sections ; dans les deux cas, la liste de contrôle reçoit les critères standard (éligibilité, pièces exigées, signatures, formats) puis ceux du modèle.
- Une section validée ne se modifie plus ; elle se déverrouille. On ne valide pas une section vide ou qui dépasse sa limite.
- Budget : montant d'une ligne = quantité × coût unitaire, arrondi au franc ; la part cofinancée ne dépasse pas le montant. Coûts directs = somme des lignes ; frais indirects = coûts directs × taux ; total = directs + indirects ; demandé au bailleur = total − cofinancement ; équivalent en devise = montant ÷ taux de change.
- Contrôles automatiques : toutes les sections validées ; aucune limite dépassée ; sections genre, risques et suivi-évaluation remplies (repérées par leur titre) ; budget non vide ; lignes d'activités rattachées à une activité ; demandé au bailleur ≤ plafond de l'appel ; taux de frais indirects ≤ plafond du modèle.
- Sections, budget et liste de contrôle ne se modifient qu'en rédaction (la liste de contrôle aussi chez la DE).
- Circuit : la transmission quitte la rédaction quand les sections sont toutes validées ; le Responsable Programmes (ou la Direction) approuve vers le RAF, le RAF (ou la Direction) vers la DE, la DE valide si les contrôles automatiques passent et si tous les critères sont cochés. Chaque étape peut renvoyer en rédaction avec un commentaire obligatoire. Seule la Direction marque la proposition soumise (date du jour), puis retenue ou rejetée ; une proposition non soumise peut être abandonnée par la Direction.
- Retenue : projet créé dans le programme de la proposition (intitulé, début prévu ou date du jour, fin prévue, budget total, phase Démarrage, financement « cofinancement » s'il y a une part cofinancée, sinon « bailleur »), convention de financement avec le bailleur (montant demandé, devise, taux, référence de la proposition), une ligne budgétaire par ligne du budget plus une ligne de frais indirects, une activité par activité citée dans le budget.
- Rejetée : motifs et leçons apprises obligatoires.

## API

Sous `/api/propositions/` : `modeles/`, `modeles/<id>/` (avec sections), `sections-modele/`, `sections-modele/<id>/`, `contenus/`, `contenus/<id>/`, `propositions/?statut=`, `propositions/<id>/` (fiche complète : sections avec compteur, budget et totaux, contrôles, critères, avis), `propositions/<id>/<action>/` (transmettre, approuver, renvoyer, valider, soumettre, retenir, rejeter, abandonner), `sections/<id>/`, `sections/<id>/valider|deverrouiller/`, `lignes/`, `lignes/<id>/`, `criteres/`, `criteres/<id>/`, `contributeurs/`.

Lecture et rédaction : Direction, responsables, MERL, Finances. Modèles, bibliothèque et validation des sections : Direction et responsables. Étapes du circuit : leur rôle ou la Direction ; soumission et décision : Direction.

## Écrans

- `/propositions`, onglets dans l'adresse : Propositions (liste, nouvelle proposition), Modèles (liste, nouveau modèle, sections), Bibliothèque (textes par catégorie).
- `/propositions/:id` : en-tête et circuit (étape, actions, historique des avis), Sections (compteur, contributeur, échéance, insertion depuis la bibliothèque, validation), Budget (lignes, totaux, devise, export CSV), Conformité (contrôles et critères), Décision.
- `/propositions/:id/imprimer` : proposition mise en page, bouton Imprimer, téléchargement pour Word.
- Rubrique « Mobilisation des ressources » dans le menu, entrée « Propositions ».

## Tests

Compteur et dépassement, sections standard ou du modèle, verrouillage, calculs du budget et part cofinancée plafonnée, contrôles automatiques, circuit complet avec renvoi, validation de la DE refusée tant qu'un critère manque, modifications refusées hors rédaction, conversion en projet (projet, convention, lignes, activités), rejet sans motif refusé, droits par rôle.

## Questions ouvertes

- Repérage des sections genre, risques et suivi-évaluation par leur titre : à remplacer par un type de section si les modèles des bailleurs les nomment autrement.
