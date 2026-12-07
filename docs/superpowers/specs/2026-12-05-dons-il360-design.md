# IMPACT'LAB 360 — Dons, donateurs et collecte (M13), première version : registre, reçus et comptabilité

Date : 05/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc C, module M13 (« le CDC »), et le manuel de procédures (VII.5, contributions volontaires et dons). Deuxième module du Lot 2. Conception validée le 05/12/2026.

## But

Enregistrer, remercier et rendre compte de tous les dons financiers et en nature, suivre la relation avec les donateurs, et faire entrer chaque don financier dans la comptabilité par le circuit des recettes existant. Utilisateurs : Direction (dont la Direction exécutive adjointe, communication), Finances (RAF, trésorerie).

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M13-01 Fiche donateur | type (particulier, entreprise, fondation, diaspora), coordonnées, canal de contact préféré, consentement daté, segment, historique des dons | — |
| M13-02 Dons | financiers (ponctuels ou marqués récurrents, mode de paiement) et en nature (bien, service, mécénat de compétences) avec valorisation, affectation à un projet ou un programme, justificatif | échéancier des dons récurrents |
| M13-04 Reçus et remerciements | reçu, lettre de remerciement, attestation annuelle par donateur, à imprimer | envoi automatique par courriel |
| M13-05 Traitement comptable | un don financier validé crée une recette de nature « don » ; l'encaissement par les Finances génère l'écriture selon le schéma « Encaissement : don » ; suivi des fonds affectés par projet | écriture des contributions en nature |
| M13-06 Registre du manuel | registre exportable en Excel (date, nom et adresse, courriel, montant, mode, colonne de signature) | — |
| M13-07 Contrôle éthique | seuil d'alerte réglable (1 000 000 FCFA par défaut) ; au-dessus, le don attend la décision de la Direction | contrôle automatique des listes de sanctions |
| M13-03, M13-08 | — | collecte en ligne et campagnes, fidélisation |

## Données

Application Django `apps.dons`.

- `Reglage` (une seule ligne) : seuil d'alerte éthique.
- `Donateur` : type, nom (personne ou organisation), prénom, représentant, courriel, téléphone, adresse, canal préféré (courriel, SMS, WhatsApp, téléphone, courrier), consentement et sa date, segment (texte libre), notes.
- `Don` : donateur, numéro (attribué seul, `D-AAAA-NNNN` selon l'année du don), date, forme (financier, en nature), récurrent, mode de paiement (dons financiers), type de don en nature (bien, service, compétences), description, montant ou valorisation en FCFA, projet et programme facultatifs, justificatif, statut (à vérifier, validé, refusé), note de contrôle, auteur et date du contrôle, recette créée (`comptabilite.Recette`).
- `comptabilite` : la recette reçoit la nature « don » et le schéma l'événement « Encaissement : don ». Une recette de nature « don » ne se saisit pas à la main : elle naît du registre des dons.

## Règles

Module `calculs.py`.

- À l'enregistrement : un don d'un montant au moins égal au seuil est « à vérifier » ; sinon il est validé tout de suite.
- Contrôle (Direction seulement, depuis « à vérifier ») : valider, ou refuser avec un motif obligatoire.
- Un don financier validé crée sa recette (tiers : le donateur, libellé : « Don D-… », projet, montant, échéance : date du don). Le RAF l'encaisse dans l'écran des recettes.
- Un don validé ou refusé ne change plus de donateur, de date, de forme, de montant ni d'affectation ; sa description et son justificatif restent modifiables. Seul un don encore à vérifier se supprime ; un donateur ne se supprime que sans don.
- Registre de l'année et attestation annuelle : dons validés seulement. Reçu et lettre : don validé.
- Fonds affectés, par projet : dons financiers validés, montant encaissé (encaissements de leurs recettes), valorisation des dons en nature.

## API

Sous `/api/dons/` : `donateurs/`, `donateurs/<id>/` (fiche et dons), `dons/?annee=&statut=&donateur=`, `dons/<id>/`, `dons/<id>/<valider|refuser>/`, `synthese/?annee=` (totaux, à vérifier, fonds affectés), `registre/?annee=` (Excel), `attestation/<donateur>/<annee>/`, `reglage/`.

Lecture et saisie : Direction et Finances. Contrôle éthique et seuil : Direction.

## Écrans

- `/dons`, onglets dans l'adresse : Dons (chiffres de l'année, liste, nouveau don, export du registre), Donateurs (liste, nouveau donateur), Contrôle éthique (dons à vérifier, seuil), Fonds affectés.
- `/dons/:id` : fiche du don, contrôle, recette liée, liens vers le reçu et la lettre.
- `/dons/donateurs/:id` : fiche du donateur, historique, attestations par année.
- Documents à imprimer : `/dons/:id/recu`, `/dons/:id/lettre`, `/dons/donateurs/:id/attestation/:annee`.
- Entrée « Dons » dans la rubrique Finances du menu (Direction, Finances).

## Tests

Seuil (sous, égal, au-dessus), contrôle (droits, motif du refus, statut de départ), création de la recette de nature « don » pour un don financier validé et pas pour un don en nature, champs figés après validation, suppression, numérotation, registre et attestation (dons validés de l'année), fonds affectés avec encaissement, refus d'une recette « don » saisie à la main, droits par rôle, export Excel.

## Questions ouvertes

- Seuil de 1 000 000 FCFA : valeur par défaut choisie ici, à remplacer par celle du code d'éthique.
- La migration de `comptabilite` suit la migration `0004` (retour de monnaie), encore non commitée : les deux doivent être commitées ensemble ou dans cet ordre.
