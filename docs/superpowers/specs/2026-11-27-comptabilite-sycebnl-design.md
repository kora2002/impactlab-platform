# Comptabilité SYCEBNL : couverture du cahier des charges et découpage

Source : « Cahier des charges technique détaillé ImpactLab SYCEBNL » (novembre 2026, v1.0) et « Plan-comptable-SYCEBNL.xlsx » (1 360 comptes).

## Ce que la plateforme couvre déjà (lots D1 à D3)

| Exigence du cahier | État |
|---|---|
| §7, §24, §39.1 Cycle de la dépense : demande, contrôle budgétaire, consultation, approbation, bon de commande, réception, liquidation, paiement | Fait (réquisitions, 9 étapes) |
| §25 Fournisseurs, offres, liste noire | Fait (sans pièces ni coordonnées bancaires) |
| §29 Séparation des fonctions, visa, double signature | Fait (le demandeur ne valide jamais ; seuils du manuel) |
| §9 Caisse avec brouillard et alertes | Fait pour une caisse ; banques et mobile money non |
| §5 Lignes budgétaires, prévu / réservé / engagé / liquidé / payé / disponible | Fait (sans versions de budget) |
| §30, §44 Notifications internes, file « à traiter » | Fait dans la plateforme ; pas de courriel |
| §17, §31 Utilisateurs, rôles, désactivation | Fait (page Équipe) ; pas de délégations temporaires |

## Découpage proposé

| Lot | Contenu | Sections |
|---|---|---|
| **C1 Comptabilité générale** | Import du plan SYCEBNL avec rapport de contrôle et copie du fichier, exercices (ouverture, clôture, verrouillage), journaux, saisie d'écritures en brouillard, contrôle débit = crédit, validation par une autre personne, numérotation séquentielle, contrepassation motivée, balance 4 et 6 colonnes, grand livre 4 et 6 colonnes, exports | §10.1, §10.2, §12, §38, §40 (règles de validation) |
| C2 Moteur comptable et analytique | Matrice opérations / comptes **saisie et validée par le RAF** (rien n'est inventé), écritures proposées depuis les factures et paiements des réquisitions, ventilation analytique par projet / ligne budgétaire / hors projet, balance et grand livre analytiques, rapprochement analytique-général | §4, §10.3, §11, §40, §49 |
| C3 Recettes | Subventions par tranches, cotisations, prestations ; accordé / facturé / encaissé distincts | §6, §39.2, §22.1 |
| C4 Missions et avances | Ordre de mission, avance à justifier, régularisation du reliquat | §8, §39.3 |
| C5 Trésorerie | Banques, mobile money, transferts internes, rapprochement bancaire | §9 |
| C6 États financiers et rapports | Bilan, compte de résultat, flux de trésorerie selon le régime retenu, rapport financier projet, à-nouveaux automatiques à la clôture | §13, §14 |
| Transverse | Pièces jointes (GED), journal d'audit, paiements partiels, versions de budget | §16, §44, §28.2, §45 |

## C1 : règles retenues

- **Plan comptable** : codes et intitulés importés tels quels. Un compte est *imputable* s'il n'a aucun sous-compte (1 043 sur 1 360). Seuls les comptes imputables et actifs reçoivent des écritures. Une réimportation ajoute les nouveaux comptes, met à jour les intitulés modifiés et désactive les comptes disparus ; elle ne supprime jamais rien. Chaque import conserve le fichier, son empreinte SHA-256, la date et le rapport des changements.
- **Exercices** : dates de début et de fin. Une écriture n'est validée que si sa date tombe dans un exercice ouvert. La clôture est refusée tant qu'il reste des brouillards. Pas de réouverture dans C1.
- **Journaux** : ACH Achats, VTE Recettes, BQ Banque, CAI Caisse, OD Opérations diverses, PAI Paie, IMM Immobilisations, AN À-nouveaux. La liste reste modifiable par l'administration.
- **Écritures** : créées en brouillard (modifiables, supprimables). La validation contrôle l'équilibre, la pièce, les comptes, la période et les doublons (même journal, même pièce, même montant). Elle est faite par la Direction ou les Finances, **jamais par l'auteur**. Le numéro est attribué à la validation (`ACH-2026-0001`), séquentiel par journal et exercice, sans réutilisation. Une écriture validée ne se modifie plus : on la corrige par contrepassation (écriture inverse, motif obligatoire, liée à l'origine).
- **Balance** (par exercice, période du / au, écritures validées) : 4 colonnes = mouvements débit et crédit plus les soldes ; 6 colonnes = à-nouveaux (journal AN et mouvements antérieurs à la période dans l'exercice), mouvements de la période, soldes de clôture. Totaux et contrôle d'équilibre.
- **Grand livre** : par compte (ou préfixe de compte), solde progressif ; 4 colonnes (date, libellé, débit, crédit) ou 6 colonnes (avec journal et n° de pièce) ; chaque ligne ouvre son écriture.
- **Droits** : lecture Direction et Finances ; saisie Finances ; validation et clôture Direction ou Finances.

## C2 à C6 : ce qui est livré (28 novembre 2026)

- **C2 Moteur** : matrice « Schémas comptables » saisie par le RAF (aucun compte pré-rempli), compte de charge par ligne budgétaire, file « À comptabiliser » (factures, paiements, encaissements, avances et régularisations de mission), écriture proposée en brouillard puis validée par une autre personne. Une facture multi-projets donne **une** ligne de charge ventilée par projet et ligne budgétaire (§49). Charges et produits sans ventilation partent explicitement en « hors projet » à la validation. Balance analytique avec rapprochement au général.
- **C3 Recettes** : attendu (accordé, facturé, appelé), encaissé et reste distincts ; encaissement avec preuve obligatoire et plafonné au reste ; la tranche de convention suit les encaissements.
- **C4 Missions** : demande par tout membre, approbation Direction (jamais le missionnaire), avance versée par les Finances depuis un compte de trésorerie, rapport et dépenses justifiées, régularisation du reliquat ou du complément. L'avance reste une avance à justifier jusqu'à la régularisation.
- **C5 Trésorerie** : comptes banque, caisse, mobile money adossés à la classe 5 ; soldes depuis les écritures validées ; transferts internes (une écriture, ni recette ni dépense) ; import de relevé CSV, rapprochement automatique (même montant, ± 10 jours) et manuel, état de rapprochement.
- **C6 États** : compte de résultat et bilan par rubrique du plan, avec contrôle actif = passif ; rapport financier projet (prévu, engagé, payé, réalisé comptable, écart, financement accordé et reçu, avances non régularisées) ; à-nouveaux générés en brouillard après clôture.

**Limites connues** : pas de tableau des flux de trésorerie ni de notes annexes (modèle à paramétrer) ; les missions ne réservent pas le budget de la ligne dans la situation des réquisitions ; pas de barème de perdiem ; pas de pièces jointes ; ventilation manuelle d'une écriture saisie à la main non disponible à l'écran ; pas de journal d'audit des modifications de paramètres (seuls l'auteur et la date du dernier changement sont gardés).

## Paramètres à faire valider par Impact'Lab (§22.3, §50)

Régime SYCEBNL exact (système normal ou minimal de trésorerie), liste définitive des journaux, matrice de correspondance comptable (C2), axes analytiques et clés de répartition, barèmes de mission, formats des rapports bailleurs.
