# Décaissements, lot D2 : de la mise en concurrence à la facture — conception

Date : 26/11/2026. Suite du lot D1 (`2026-11-26-decaissements-d1-design.md`). Sources : cahier des charges IMPACT'LAB 360 V1.1, M18-03 à M18-06, M18-09, M17-02, §10 et manuel VIII (achats).

## Ordre révisé (26/11/2026, demande de l'utilisateur)

La mise en concurrence a lieu **avant l'approbation** : demande, vérification finance, mise en concurrence, puis approbation par la Direction sur la base de l'offre retenue (statut « À approuver ») ; le nombre d'approbations dépend du montant de l'offre retenue. Le bon de commande suit l'approbation. Un renvoi pour correction efface aussi les offres. Le reste de ce document est inchangé, sauf la numérotation des étapes à l'écran.

## But

Après la vérification finance, conduire la demande jusqu'à la dépense liquidée :

5. **Mise en concurrence** (équipe finance) : offres des fournisseurs ; une seule offre jusqu'à 250 000 FCFA (gré à gré), au moins trois au-delà ; au-delà de 5 000 000 FCFA, l'écran rappelle que la consultation restreinte ou l'appel d'offres du manuel s'impose (le dossier d'appel d'offres, M18-07, reste hors outil). Choix de l'offre retenue ; justification obligatoire si ce n'est pas la moins chère.
6. **Bon de commande** (Direction) : numéroté BC-AAAA-NNN, signé par une personne de la Direction autre que le demandeur. Le montant de l'offre retenue devient le montant **engagé** ; il ne peut pas dépasser le montant approuvé.
7. **Réception, service fait** (demandeur ou équipe finance) : date et observations ; au-delà de 250 000 FCFA, membres de la commission de réception (procès-verbal).
8. **Facture** (équipe finance) : numéro et date de la facture du fournisseur, montant au plus égal au bon de commande ; la dépense est **liquidée** et attend le paiement (lot D3).

## Données

Ajouts à `apps.decaissements` :

| Modèle | Rôle |
|---|---|
| `Fournisseur` | Nom, RCCM, numéro de compte contribuable, téléphone, e-mail, liste noire et son motif (M18-04). |
| `Offre` | Demande, fournisseur, montant, délai, retenue. |
| `BonCommande` | Demande (un seul), numéro, fournisseur, montant, signataire, date. |
| `Reception` | Demande (une seule), date, observations, commission, auteur. |
| `Facture` | Demande (une seule), numéro et date du fournisseur, montant, auteur. |

Nouveaux statuts : commandée, réceptionnée, facturée (à payer). Nouvelles étapes de la piste d'audit : mise en concurrence, bon de commande, réception, facture.

Situation d'une ligne budgétaire : prévu ; réservé (demandes vérifiées ou approuvées, sans bon de commande) ; engagé (bon de commande émis) ; liquidé (facture enregistrée) ; disponible = prévu − réservé − engagé. Au bon de commande, les imputations sont ramenées au montant commandé, au prorata, ce qui libère l'écart avec l'estimation. Le liquidé d'une ligne est sa part de la facture, au même prorata.

## Règles

- Offres : équipe finance seulement, au statut approuvée, un fournisseur une fois par demande ; un fournisseur sur liste noire est refusé.
- Retenir une offre : nombre d'offres requis atteint, montant au plus égal au montant approuvé, justification si l'offre n'est pas la moins chère.
- Bon de commande : rôle direction, ni le demandeur ni la personne qui a retenu l'offre.
- Réception : demandeur ou équipe finance ; commission obligatoire au-delà de 250 000 FCFA.
- Facture : équipe finance ; montant positif et au plus égal au bon de commande.

## API

Sous `/api/decaissements/` : `fournisseurs/` et `fournisseurs/<id>/` (lecture et écriture : direction, finances), `requisitions/<id>/offres/` (POST) et `offres/<id>/` (DELETE), et les actions `retenir`, `commander`, `receptionner`, `facturer` sur `requisitions/<id>/<action>/`.

## Écrans

La fiche de la demande déroule les huit étapes ; le panneau d'action de chaque étape apparaît pour la personne qui peut agir. Nouvelle page Finances › Fournisseurs. La page Budgets ajoute la colonne « Liquidé ».

## Hors périmètre de D2

Pièces jointes (devis, bordereau, facture numérisée), dossier d'appel d'offres, détection automatique du fractionnement, réception partielle ou non conforme, annulation d'un bon de commande, stocks et immobilisations (M18-09).
