# Décaissements, lot D3 : paiement, caisse et exécution budgétaire — conception

Date : 26/11/2026. Suite des lots D1 et D2. Sources : cahier des charges IMPACT'LAB 360 V1.1, M17-02, M17-03, M17-04, M11 (rapprochement prévu / engagé / payé par ligne), §10 (paiements, manuel VI.4) ; statuts, article 26 (double signature).

## But

9. **Paiement** d'une demande facturée :
   - l'équipe finance prépare l'ordre de paiement : mode (espèces, chèque, virement) et référence (numéro de chèque ou de virement) ;
   - espèces seulement jusqu'à 250 000 FCFA, avec le **visa préalable** d'une personne de la Direction, et si la caisse a le solde ; la sortie est inscrite au brouillard de caisse ;
   - au-delà de 250 000 FCFA, chèque ou virement obligatoire, avec **double signature** : une personne de la Direction (administrateur ou Direction exécutive) et une personne des Finances (trésorier ou responsable financier) ;
   - le demandeur ne signe jamais ; une même personne ne signe qu'une fois ; la dernière signature requise exécute le paiement et la demande passe à « Payée ».
10. **Caisse** : solde, brouillard (entrées et sorties numérotées), approvisionnement par l'équipe finance, alertes sous le fonds de caisse (100 000 FCFA) et au-dessus du plafond (500 000 FCFA).
11. **Exécution budgétaire** : la page des budgets ajoute le payé et le taux d'exécution par ligne, et exporte le rapport (prévu, réservé, engagé, liquidé, payé, disponible) pour le bailleur.

## Données

Ajouts à `apps.decaissements` : `Paiement` (demande, mode, référence, montant, préparé par, date d'exécution), `Signature` (paiement, signataire, qualité, date), `MouvementCaisse` (numéro CAI-AAAA-NNN, date, sens, montant, libellé, demande facultative, auteur). Nouveau statut : payée ; nouvelle étape de la piste d'audit : paiement. Situation d'une ligne : le payé est la part de la ligne dans les factures payées.

## API

Sous `/api/decaissements/` : actions `preparer_paiement` (mode, référence) et `signer` sur `requisitions/<id>/<action>/` ; `caisse/` (GET : solde, alertes, brouillard ; POST : approvisionnement), réservé à la Direction et aux Finances.

## Hors périmètre de D3

Avances aux missionnaires et leur justification sous 48 heures (M17-05), arrêté et rapprochement de caisse, relevés bancaires (M17-06), paiement par Mobile Money, signature électronique (M20-04), annulation d'un ordre de paiement, rapport financier au format propre à chaque bailleur.
