# IMPACT'LAB 360 — Bénévoles (M14), première version : registre, heures et indemnités

Date : 05/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc C, module M14 (« le CDC »), et le manuel de procédures (IV.2). Troisième module du Lot 2. Conception validée le 05/12/2026.

## But

Engager, suivre et valoriser les bénévoles en respectant le cadre des indemnités non salariales : savoir qui fait quoi sur quel projet, combien d'heures, ce que ces heures valent pour les rapports et le cofinancement, et repérer à temps une indemnisation qui ressemblerait à un salaire. Utilisateurs : Direction (RH), responsables de projets, Finances.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M14-01 Recrutement | fiche du bénévole, dates de signature de l'engagement bénévole et de la charte éthique | offres de missions, candidatures en ligne, signature électronique |
| M14-02 Affectation et heures | affectation à un projet et, au besoin, à une activité ; pointage des heures | planning de disponibilité détaillé (texte libre ici) |
| M14-03 Indemnités | registre distinct de la paie : nature, montant, base (justificatif ou barème), pièce jointe | barème interne paramétré |
| M14-04 Alerte de requalification | seuils réglables de montant mensuel et de mois consécutifs | notifications |
| M14-05 Valorisation | heures × taux, par projet et période, taux figé au pointage | report automatique dans le cofinancement des projets (M09-07) |
| M14-06 Attestations | attestation de bénévolat à imprimer pour une période | badges, certificats, lien avec l'Academy |

## Données

Application Django `apps.benevoles`.

- `Reglage` (une seule ligne) : taux de valorisation horaire (2 000 FCFA par défaut), seuil de montant mensuel des indemnités (75 000 FCFA), seuil de mois consécutifs (3).
- `Benevole` : nom, prénom, courriel, téléphone, adresse, compétences, disponibilités, statut (actif, inactif), date de signature de l'engagement, date de signature de la charte éthique, notes.
- `Affectation` : bénévole, projet, activité facultative (du même projet), rôle, début, fin facultative.
- `Pointage` : bénévole, affectation facultative (du même bénévole), date, heures (décimal, de 0,25 à 24), description, taux (copié du réglage à la création).
- `Indemnite` : bénévole, date, nature (transport, restauration, logement, autre), montant, base (justificatif, barème), justificatif, référence, auteur.

## Règles

Module `calculs.py`.

- Alerte de montant : un mois dont le total des indemnités atteint le seuil mensuel.
- Alerte de fréquence : au moins le nombre de mois consécutifs réglé, chacun avec une indemnité.
- Les alertes portent sur les douze derniers mois, mois en cours compris ; la liste des bénévoles et leur fiche les montrent.
- Valorisation d'une période : somme des heures × taux du pointage, par projet (« sans affectation » pour les heures non affectées), avec le total.
- Attestation d'une période : affectations qui la recoupent, total des heures pointées dans la période.
- Un bénévole ne se supprime pas s'il a des heures ou des indemnités ; il passe inactif.

## API

Sous `/api/benevoles/` : `benevoles/`, `benevoles/<id>/` (fiche, affectations, heures, indemnités, alertes), `affectations/`, `affectations/<id>/`, `pointages/?mois=AAAA-MM&benevole=`, `pointages/<id>/`, `indemnites/?annee=&benevole=`, `indemnites/<id>/`, `alertes/`, `valorisation/?du=&au=`, `attestation/<id>/?du=&au=`, `reglage/`.

Lecture : Direction, MERL, responsables, Finances. Bénévoles, affectations, heures : écriture par la Direction et les responsables. Indemnités : Direction et Finances. Réglage : Direction.

## Écrans

- `/benevoles`, onglets dans l'adresse : Bénévoles (liste avec alerte, nouveau bénévole), Heures (mois, pointage, liste), Indemnités et alertes (registre, saisie, alertes, seuils), Valorisation (période, taux, total par projet).
- `/benevoles/:id` : fiche, affectations, heures, indemnités, alertes, lien vers l'attestation.
- `/benevoles/:id/attestation` : attestation à imprimer, période choisie dans l'adresse.
- Entrée « Bénévoles » dans la rubrique Ressources du menu.

## Tests

Alerte de montant (sous, égal), alerte de fréquence (mois consécutifs, trou), fenêtre de douze mois, valorisation au taux figé après changement de taux, attestation sur une période, cohérence affectation et activité, pointage hors bornes, suppression refusée, droits par rôle.

## Questions ouvertes

- Taux de valorisation de 2 000 FCFA de l'heure et seuil de 75 000 FCFA par mois (ordre de grandeur du SMIG) : valeurs par défaut à remplacer par celles du manuel.
