# IMPACT'LAB 360 — Membres et cotisations (M12), première version : registre et cotisations

Date : 04/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc C, module M12 (désigné « le CDC » ci-dessous), et ses règles issues des statuts et du règlement intérieur. Premier module du Lot 2.

## But

Tenir le registre des membres de leur demande d'adhésion à la perte de leur qualité, suivre les droits d'adhésion et les cotisations, et savoir à toute date qui est à jour et peut voter à l'AG. Utilisateurs : Direction (secrétariat général), Finances (trésorerie, RAF).

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M12-02 Circuit d'admission | demande, vérification, avis du BE, agrément (résolution facultative), activation conditionnée au droit d'adhésion, refus | liste à présenter à l'AG, carte de membre avec QR code |
| M12-03 Fiche membre | personne physique ou morale et représentant, catégorie, coordonnées, compétences, dates, paiements, sanctions | entité de rattachement, historique des fonctions, participations aux réunions |
| M12-04 Cotisations | barème par année (montants du CDC par défaut), appel de l'année calculé (dû, payé, reste, taux de recouvrement), paiements et numéro de reçu | appel automatique en janvier, relances, paiement en ligne, écriture comptable (M17) |
| M12-05 Statut « à jour » | à toute date ; liste des votants de l'AG à une date | alimentation du quorum de la Gouvernance (M02) |
| M12-06 Sanctions | saisine, motif, réponse du membre, décision avec résolution, effets (suspension, radiation) | notifications |
| M12-07 Perte de qualité | démission, décès, radiation avec date d'effet ; aucune suppression au-delà d'une demande | — |
| M12-01, 08, 09, 10 | — | adhésion en ligne, membres d'honneur par résolution, espace membre, statistiques |

## Données

Application Django `apps.membres`.

- `Bareme` : année, droit d'adhésion, cotisation d'une personne physique, d'une personne morale, date limite de paiement. Sans barème pour une année : 10 000, 30 000 et 60 000 FCFA (CDC) et le 31 mars.
- `Membre` : type (physique, morale), nom, prénom, représentant, catégorie (fondateur, adhérent, honneur), courriel, téléphone, adresse, compétences, numéro (attribué à l'activation), dates de demande et d'adhésion, statut (demande, vérifiée, avis du BE, agréée, refusée, active, démission, décès, radiation), avis du BE, résolution d'agrément (`gouvernance.Resolution`), date de fin, motif de fin.
- `Paiement` : membre, nature (droit d'adhésion, cotisation), année de cotisation, montant, date, mode, référence, numéro de reçu (attribué seul, `R-AAAA-NNNN`).
- `Sanction` : membre, type (avertissement, blâme, suspension, radiation), date de saisine, motif, réponse du membre, statut (en instruction, prononcée, classée), date de décision, résolution, fin de suspension.

## Règles

Module `calculs.py`.

- Circuit : demande → vérifiée → avis du BE (favorable ou défavorable) → agréée (seulement si l'avis est favorable) → active (seulement si le droit d'adhésion est payé ; attribue le numéro `M-NNNN` et la date d'adhésion). Refus possible avant l'agrément.
- Qualité de membre à une date : adhésion à cette date ou avant, et pas de date de fin ou une date de fin postérieure.
- Cotisation due pour une année : selon le type de personne ; aucune pour un membre d'honneur.
- À jour à une date : membre d'honneur, ou cotisation de l'année réglée par des paiements datés de ce jour ou avant ; jusqu'à la date limite de l'année, la cotisation de l'année précédente réglée suffit.
- Suspendu à une date : une suspension prononcée dont la décision est antérieure ou égale et la fin postérieure ou égale (ou absente).
- Votants de l'AG à une date : fondateurs et adhérents ayant la qualité de membre, à jour et non suspendus.
- Appel de l'année : membres ayant eu la qualité pendant l'année, hors membres d'honneur ; dû, payé, reste par membre ; taux de recouvrement = payé / dû.
- Perte de qualité : démission, décès ou radiation avec date d'effet et motif. Une radiation prononcée met fin à la qualité à la date de décision. Un membre ne se supprime que tant qu'il n'est qu'une demande.

## API

Sous `/api/membres/` : `membres/`, `membres/<id>/`, `membres/<id>/<verifier|avis-be|agreer|refuser|activer|fin>/`, `paiements/`, `paiements/<id>/`, `sanctions/`, `sanctions/<id>/`, `sanctions/<id>/<prononcer|classer>/`, `cotisations/?annee=`, `votants/?date=`, `baremes/`, `baremes/<annee>/`.

Lecture : Direction et Finances. Membres, sanctions, barèmes : écriture par la Direction. Paiements : écriture par la Direction et les Finances.

## Écrans

- `/membres`, onglets dans l'adresse : Membres (liste, filtres, nouvelle demande), Cotisations (année, barème, dû et payé par membre, enregistrement d'un paiement), Votants (date), Sanctions.
- `/membres/:id` : fiche, circuit d'admission, perte de qualité, paiements, sanctions.
- Entrée « Membres » dans la rubrique Gouvernance du menu.

## Tests

Barème par défaut, montants dus, statut à jour (année en cours, délai de grâce, paiement postérieur), suspension, votants, appel et taux, circuit d'admission (avis défavorable, droit d'adhésion manquant, numéro), perte de qualité, radiation par sanction, interdiction de supprimer un membre actif, numéros de reçu, droits par rôle.

## Questions ouvertes

- Délai de grâce jusqu'au 31 mars : choix par défaut, paramétrable par année ; à confirmer avec le règlement intérieur.
- Un nouveau membre doit-il la cotisation de l'année de son adhésion en plus du droit d'adhésion ? Retenu : oui.
