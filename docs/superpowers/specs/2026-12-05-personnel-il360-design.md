# IMPACT'LAB 360 — Personnel (M15), premier passage : dossier, feuilles de temps, congés

Date : 05/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc D, module M15 (« le CDC »), et le manuel de procédures (IV.3). Quatrième module du Lot 2. Périmètre choisi et conception validée le 05/12/2026 ; la paie fera l'objet d'un second passage.

## But

Tenir le dossier du personnel, faire valider chaque mois le temps passé par projet pour imputer le coût salarial aux projets et le justifier auprès des bailleurs, et gérer les congés et absences avec leurs soldes. Utilisateurs : Direction (RH), Finances, supérieurs hiérarchiques, chaque salarié pour ses propres feuilles et demandes.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M15-01 Dossier | identité, n° CNPS, entité (texte), supérieur, compte utilisateur, contrats successifs (type, poste, dates, salaire brut) comme historique de carrière, pièces administratives | fiche de poste structurée (une pièce jointe ici), entités comme objets (M19) |
| M15-04 Feuilles de temps | une feuille par agent et par mois, lignes par projet (ou hors projet) et activité facultative, validation par le supérieur, coût imputé aux projets | temps par tâche au jour le jour (M10-05) |
| M15-05 Congés et absences | congé annuel, autorisation d'absence, arrêt maladie, autre ; demande, décision, annulation ; solde ; calendrier du mois | jours fériés, calcul automatique des jours d'ancienneté |
| M15-02, 03, 06 à 11 | — | recrutement, pointage mobile, paie et déclarations, évaluation, fin de contrat (seules la date et le motif de sortie sont tenus), libre-service mobile |

## Données

Application Django `apps.personnel`.

- `Reglage` (une seule ligne) : jours de congé acquis par mois de service (2,2), taux des charges patronales en % du brut (0 tant que le RAF ne l'a pas fixé).
- `Agent` : matricule P-NNNN attribué seul, nom, prénom, sexe, date de naissance, courriel, téléphone, adresse, n° CNPS, entité (« Siège » par défaut), supérieur (un autre agent), compte utilisateur facultatif (unique), date d'entrée, date et motif de sortie, notes.
- `Contrat` : agent, type (CDI, CDD, stage, convention), poste, début, fin facultative, salaire brut mensuel, note. Un avenant est un nouveau contrat ; deux contrats d'un même agent ne se chevauchent pas.
- `Piece` : agent, libellé, fichier, date d'ajout.
- `FeuilleTemps` : agent, mois (1er du mois), statut (brouillon, soumise, validée, rejetée), motif du rejet, validée par, validée le. Une seule par agent et par mois.
- `LigneTemps` : feuille, projet facultatif (vide = hors projet), activité facultative du même projet, heures (0,25 à 744).
- `Absence` : agent, type (congé annuel, autorisation d'absence, arrêt maladie, autre), début, fin, jours (lundi à samedi, calculés), motif, justificatif, statut (demandée, validée, refusée, annulée), décidée par, décidée le, note.
- `AjustementConge` : agent, date, jours (positifs ou négatifs), motif obligatoire.

## Règles

Module `calculs.py`.

- Solde de congés = mois complets de service (de l'entrée à aujourd'hui ou à la sortie) × jours par mois + ajustements − jours des congés annuels validés. Un solde négatif s'affiche en rouge ; il ne bloque pas la validation.
- Absences : pas de chevauchement avec une autre absence demandée ou validée du même agent ; au moins un jour ouvrable.
- Feuille : modifiable en brouillon ou rejetée ; soumise si elle a au moins une ligne ; validée ou rejetée (motif obligatoire) quand elle est soumise.
- Qui décide (feuille, absence) : la Direction ou le supérieur de l'agent, jamais l'agent lui-même.
- Coût mensuel d'un agent : salaire brut du contrat le plus récent qui recoupe le mois × (1 + taux des charges), sans prorata pour un mois incomplet. Imputation d'une feuille validée : ce coût réparti au prorata des heures de chaque ligne. Rapport sur une période de mois : heures, coût et agents par projet, plus « hors projet », et la liste des agents sans contrat sur un mois imputé.
- Un agent qui a des feuilles ou des absences ne se supprime pas : on renseigne sa date de sortie.

## Droits

- Direction : tout. Finances : lecture de tout (dossiers, salaires, imputation).
- Un compte relié à un agent : sa fiche, ses feuilles (création, lignes, soumission), ses demandes d'absence (création, annulation tant qu'elle est demandée).
- Supérieur : voit les feuilles et absences de son équipe directe et en décide ; ne voit pas les salaires.
- Calendrier du mois : tout utilisateur connecté (l'arrêt maladie y apparaît comme « Absence »).
- Réglage : lecture Direction et Finances, écriture Direction.

## API

Sous `/api/personnel/` : `moi/`, `agents/`, `agents/<id>/` (fiche, contrats, pièces, solde, ajustements, absences, feuilles), `contrats/`, `contrats/<id>/`, `pieces/`, `pieces/<id>/`, `ajustements/`, `ajustements/<id>/`, `feuilles/?mois=AAAA-MM&agent=`, `feuilles/<id>/`, `feuilles/<id>/<soumettre|valider|rejeter>/`, `lignes/`, `lignes/<id>/`, `absences/?mois=&agent=`, `absences/<id>/<valider|refuser|annuler>/`, `calendrier/?mois=`, `imputation/?du=AAAA-MM&au=AAAA-MM`, `reglage/`.

## Écrans

- `/personnel`, onglets dans l'adresse : Agents (liste, nouvel agent ; pour un salarié, sa ligne et son équipe), Feuilles de temps (mois, état par agent, feuilles à valider), Congés et absences (demandes à décider, nouvelle demande, calendrier du mois), Imputation (Direction et Finances : période, par projet, taux de charges).
- `/personnel/:id` : fiche, contrats, pièces, congés (solde, ajustements, absences), feuilles.
- `/personnel/feuilles/:id` : lignes, total, coût imputé (Direction et Finances), soumission, décision.
- Entrée « Personnel » dans la rubrique Ressources, ouverte à tous les rôles.

## Tests

Mois de service et solde (ajustements, congés validés seulement, arrêt à la sortie), jours ouvrables sans les dimanches, chevauchement d'absences, circuit de la feuille (feuille vide, rejet sans motif, modification après soumission), auto-validation refusée, supérieur autorisé, imputation au prorata avec charges et agent sans contrat, contrats qui se chevauchent, droits (salarié, supérieur, Finances, terrain sans agent).

## Questions ouvertes

- Taux des charges patronales (CNPS, ITS employeur, FDFP…) : à fixer par le RAF ; à 0 %, le coût imputé est le seul salaire brut, et l'écran le dit.
- Jours supplémentaires d'ancienneté et autres jours prévus par le droit ivoirien et les règles internes : saisis comme ajustements en attendant que le RH confirme les barèmes.
- Jours fériés : non déduits du décompte des jours d'absence.
