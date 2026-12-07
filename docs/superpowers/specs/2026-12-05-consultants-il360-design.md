# IMPACT'LAB 360 — Consultants et intervenants (M16), première version : vivier, missions, livrables

Date : 05/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc C, module M16 (« le CDC »), et le manuel de procédures (IV.2, IV.6). Conception validée le 05/12/2026 (périmètre « Vivier, missions, livrables »).

## But

Savoir à qui l'on peut faire appel, quelle mission est confiée à qui, quels livrables sont attendus et pour quand, et ne payer un livrable qu'une fois validé par le point focal, avec la retenue à la source calculée et une attestation CNPS en cours de validité. Le paiement lui-même reste dans le circuit des réquisitions déjà en place (fournisseur, bon de commande, service fait, facture, paiement signé, écriture). Utilisateurs : Direction, responsables de projets (points focaux), Finances (RAF), MERL en lecture.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M16-01 Vivier | fiche de l'intervenant (personne ou cabinet) : statut, expertises, coordonnées, références, CV, tarifs jour en présentiel et en ligne, note moyenne des missions, lien facultatif avec le fichier fournisseurs | recherche par compétence avancée |
| M16-02 Recrutement en 9 étapes | — | tout (deuxième passage) |
| M16-03 Missions et livrables | mission (TdR, contrat, point focal, dates, honoraires), livrables avec échéance et part des honoraires, remise, validation ou rejet motivé par le point focal, retards | rappels automatiques |
| M16-04 Facturation et paiement | retenue à la source au taux réglé, contrôle de l'attestation CNPS avant tout lien avec une réquisition, tableau de suivi des honoraires ; facture, validation DE/PCA et paiement passent par la réquisition liée | déclaration de la retenue, écriture propre au module |
| M16-05 Administrateurs (art. 16) | — | tout |

## Données

Application Django `apps.consultants`.

- `Reglage` (une seule ligne) : taux de retenue à la source en pourcentage (7,50 par défaut).
- `Intervenant` : nom (personne ou cabinet), statut (consultant, formateur, coach, mentor bénévole), expertises, courriel, téléphone, adresse, références, CV, tarif jour en présentiel, tarif jour en ligne, attestation CNPS (fichier), date de fin de validité de l'attestation, fournisseur facultatif (`decaissements.Fournisseur`), actif, notes.
- `Mission` : intervenant, intitulé, projet et activité facultatifs (l'activité du même projet), point focal (compte), début, fin facultative, honoraires (FCFA, zéro pour un mentor bénévole), TdR et contrat (fichiers), statut (en préparation, en cours, terminée, annulée), note de 1 à 5 et appréciation.
- `Livrable` : mission, libellé, échéance, montant (part des honoraires), fichier remis, statut (attendu, remis, validé, rejeté), date de remise, motif de rejet, validé par, date de validation, taux de retenue (copié du réglage à la validation), réquisition liée facultative (`decaissements.Requisition`).

## Règles

Module `calculs.py`.

- La somme des montants des livrables d'une mission ne dépasse pas ses honoraires, que l'on ajoute un livrable, change son montant ou baisse les honoraires.
- Circuit d'un livrable : attendu → remis → validé, ou remis → rejeté (motif obligatoire) → remis à nouveau. Seuls le point focal de la mission et la Direction valident ou rejettent. Un livrable validé ne se modifie plus et ne se supprime pas.
- Retard : livrable attendu ou rejeté dont l'échéance est passée.
- Retenue d'un livrable validé : montant × taux figé à la validation, arrondi au franc ; net = montant − retenue.
- Note moyenne de l'intervenant : moyenne des notes de ses missions notées.
- Attestation CNPS valide : date de fin de validité renseignée et au moins égale à aujourd'hui.
- Lien avec une réquisition : livrable validé, attestation CNPS de l'intervenant valide, réquisition non rejetée et, si la mission a un projet, du même projet. Le lien peut être retiré.
- Tableau des honoraires, par mission non annulée : honoraires, montant validé, retenue, net, net payé (livrables dont la réquisition liée est payée), reste à payer sur le validé ; avec les totaux.
- Un intervenant qui a des missions ne se supprime pas ; il passe inactif. Une mission dont un livrable a été remis ou validé ne se supprime pas ; elle passe annulée.

## API

Sous `/api/consultants/` : `intervenants/` (avec note moyenne, validité CNPS, nombre de missions), `intervenants/<id>/` (fiche et missions), `intervenants/<id>/cnps/`, `missions/?intervenant=&statut=`, `missions/<id>/` (fiche, livrables, totaux), `livrables/?mission=`, `livrables/<id>/`, `livrables/<id>/remettre|valider|rejeter|lier/`, `echeances/` (livrables non validés, par échéance, retards en tête), `honoraires/`, `reglage/`.

Lecture : Direction, MERL, responsables, Finances. Intervenants, missions, livrables et remise : Direction et responsables. Validation et rejet : point focal de la mission ou Direction. Attestation CNPS, taux de retenue et lien avec une réquisition : Direction et Finances.

## Écrans

- `/consultants`, onglets dans l'adresse : Vivier (liste, statut, note, CNPS, nouvel intervenant), Missions (liste, nouvelle mission), Échéances (livrables à venir et en retard), Honoraires (tableau, taux de retenue).
- `/consultants/intervenants/:id` : fiche, attestation CNPS, missions.
- `/consultants/missions/:id` : fiche, évaluation, livrables avec remise, validation, rejet et lien avec une réquisition.
- Entrée « Consultants » dans la rubrique Ressources du menu.

## Tests

Plafond des livrables (ajout, modification, baisse des honoraires), circuit remise, validation, rejet et nouvelle remise, validation réservée au point focal et à la Direction, retards, note moyenne, retenue au taux figé après changement de taux, lien refusé sans CNPS valide, livrable non validé ou réquisition d'un autre projet, tableau des honoraires avec une réquisition payée, suppressions refusées, droits par rôle.

## Questions ouvertes

- Taux de retenue à la source de 7,5 % : valeur par défaut à confirmer par le RAF (le taux dépend du statut fiscal de l'intervenant).
