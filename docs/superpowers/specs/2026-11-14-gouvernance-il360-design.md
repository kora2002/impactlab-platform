# IMPACT'LAB 360 — Gouvernance statutaire (M01 à M03), première version

Date : 14/11/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc A. Désigné « le CDC » ci-dessous.

## But

Tenir dans la plateforme les organes, leurs mandats, leurs réunions et leurs décisions, en appliquant les règles des statuts. Cette version couvre le deuxième scénario de démonstration du CDC (§16.4) : tenir une réunion du CA avec procurations, calcul du quorum, vote d'une résolution à égalité des voix départagée par le président, production du PV et création d'une action de suivi.

## Périmètre

| Module du CDC | Couvert ici | Reporté |
|---|---|---|
| M01 Organes et mandats | organes et comités avec leurs règles, registre des mandataires, échéance calculée, alertes à 6, 3 et 1 mois, nominations provisoires à ratifier | incompatibilités, organigramme, déclarations d'intérêts, fins de mandat |
| M02 Réunions | planification, ordre du jour, présences, procurations avec plafond, quorum en direct, blocage des votes sans quorum, vote nominatif avec voix prépondérante | calendrier généré et synchronisé, modèles d'ordre du jour, dossier de séance, convocations par e-mail, SMS ou WhatsApp, vote à bulletin secret, exclusion pour conflit d'intérêts, visioconférence, jetons de présence |
| M03 PV et décisions | PV imprimable généré depuis les données, résolutions numérotées et typées, actions de suivi avec responsable, échéance et retard | signature électronique et circuit de validation du PV, relances automatiques, effets des résolutions sur les autres modules, registre légal certifié, aide à la rédaction par IA |
| M04 Conformité | règles portées par chaque organe en champs modifiables ; tableau de bord (réunions tenues, mandats à échéance, décisions en retard) | moteur de règles versionné et relié aux articles des textes |

## Données

Application Django `apps.gouvernance`.

- `Organe` : code, nom, réunions par an, quorum (fraction des membres, stricte ou non), règle de majorité, voix par personne (la sienne comprise), voix prépondérante du président, durée de mandat.
- `Mandat` : organe, personne, fonction, président ou non, dates, statut (actif, provisoire, démissionnaire, terminé), résolution de référence.
- `Reunion` : organe, type, date, lieu, statut (planifiée, convoquée, tenue), ordre du jour, président et secrétaire de séance, notes du PV.
- `Participation` : un mandataire dans une réunion, avec sa présence (non pointé, présent, représenté, excusé, absent) et son mandataire s'il est représenté.
- `Resolution` (numéro, type, libellé, texte), `Vote` (participation, pour / contre / abstention), `ActionSuivi` (libellé, responsable, échéance, statut).

Les organes statutaires sont préchargés par migration avec les règles du CDC (§3, M02) : AG (1 session par an, quorum des 2/3, majorité des voix présentes ou représentées, 2 voix par personne), CA (4 par an, majorité des membres, voix prépondérante du président, mandat de 5 ans), BE (12 par an, mandat de 4 ans), commissariat aux comptes (mandat de 5 ans).

La personne d'un mandat est un nom libre, à relier à la fiche personne unique quand le socle existera. En attendant le registre des membres (M12), les votants de l'AG se saisissent comme mandataires de l'organe AG.

## Règles

Module `regles.py`.

- **Votants d'une réunion** : les mandataires actifs ou provisoires de l'organe à sa création.
- **Voix** : un participant présent a une voix ; un participant représenté a une voix si son mandataire est présent.
- **Quorum** : voix ≥ membres × fraction, ou strictement supérieur pour une « majorité des membres ». Sans quorum, aucun vote n'est accepté.
- **Procuration** : le mandataire doit être présent, et le nombre de voix qu'il porte, la sienne comprise, ne dépasse pas le plafond de l'organe.
- **Résultat d'un vote** : selon la règle de l'organe, soit plus de voix pour que contre, soit plus de la moitié des voix présentes ou représentées. À égalité pour / contre, la voix du président décide si l'organe le prévoit.
- **Numéro de résolution** : `ORGANE-ANNÉE-RNN`, dans l'ordre de création pour l'organe et l'année (ex. `CA-2027-R02`).
- **Échéance d'un mandat** : date de début + durée de mandat de l'organe, modifiable ; alerte à moins de 6, 3 et 1 mois, puis « échu ».
- **Clôture** : une réunion au statut « tenue » n'accepte plus ni pointage, ni vote, ni résolution.

## API

Sous `/api/gouvernance/` : `organes/`, `mandats/`, `reunions/`, `reunions/<id>/` (détail calculé : présences, quorum, résolutions et résultats), `participations/<id>/`, `resolutions/`, `resolutions/<id>/votes/`, `actions/`, `tableau-de-bord/`.

Accès réservé au rôle direction dans cette version, faute de profils Gouvernance (administrateurs, secrétaire général) : ils viendront avec le socle.

## Écrans

- `/gouvernance` : onglets Tableau de bord, Organes et mandats, Réunions, Décisions.
- `/gouvernance/reunions/:id` : la séance (présences et procurations, quorum, résolutions et votes, actions de suivi), imprimable comme PV.

## Tests

Tests avec base sur le scénario de démonstration : quorum du CA, plafond de procurations, vote bloqué sans quorum, égalité départagée par le président, numérotation, clôture, échéances de mandat, actions en retard, droits.

## Questions ouvertes

- Majorité de l'AG : le CDC dit « majorité des voix des présents ou représentés » ; on l'applique comme plus de la moitié des voix présentes ou représentées, abstentions comprises au dénominateur. À confirmer.
- Procurations au CA : « paramétrable » dans le CDC ; préchargé à 2 voix par personne comme pour l'AG.
