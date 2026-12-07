# M21 — Éthique, alertes et conflits d'intérêts (IMPACT'LAB 360)

## But

Donner à IMPACT'LAB un dispositif d'alerte confidentiel, un registre des conflits d'intérêts qui écarte automatiquement la personne concernée des décisions, et le suivi annuel des engagements éthiques (code éthique, politique PEAS, formations). Exigences M21-01 à M21-07 du cahier des charges.

## Périmètre retenu (« Tout, simplifié »)

- Dispositif d'alerte : canal public sans connexion, anonyme possible, numéro de suivi et code secret, messagerie avec le lanceur d'alerte, traitement par le référent et le comité d'éthique, délais du code, fiche d'enquête, registre et statistiques anonymisées.
- Conflits d'intérêts : déclarations annuelles et ponctuelles ; exclusion automatique à trois endroits (vote d'une résolution, actions sur une réquisition dont le fournisseur retenu est concerné, validation d'un livrable de l'intervenant concerné).
- Campagnes : une signature par compte et par an pour le code éthique et pour la politique PEAS ; formations notées à la main.
- Hors périmètre : envoi de courriel ou de SMS (seules des notifications internes sont déposées), jours fériés (non déduits), signature des bénévoles (charte déjà suivie en M29) et des consultants sans compte.

## Données (`apps.ethique`)

- `Reglage` (ligne unique) : fichiers du code éthique et de la politique PEAS.
- `Habilitation` : compte (unique), qualité `referent` ou `comite`, accordée par, date.
- `Alerte` : numéro `AL-AAAA-NNN`, code secret haché, catégorie (fraude ou corruption, PEAS, harcèlement, discrimination, conflit d'intérêts, sécurité, autre), faits, lieu, date des faits, personnes visées (texte du lanceur), anonyme, nom, contact ; statut (`recue`, `accusee`, `enquete`, `conclue`, `decidee`, `close`) ; dates de réception, d'accusé, de recevabilité, de conclusions, de décision, de recours, de clôture ; recevable, motif ; mesures conservatoires ; conclusions, niveau de faute 1 à 5, sanction ; réponse du mis en cause ; décision ; recours, issue du recours ; comptes mis en cause.
- `Message` (alerte, auteur — vide pour le lanceur —, texte, date), `Piece` (fichier hors du dossier public `media`, libellé, déposée par), `Audition` (date, personne, qualité, compte rendu, auteur), `Acces` (journal : compte, action, date).
- `Declaration` : type annuelle ou ponctuelle ; déclarant = un compte ou un mandat de gouvernance (exactement un) ; année ; « aucun conflit » ; intérêts ou nature du lien ; objet ponctuel : résolution (mandat) ou fournisseur / intervenant (compte) ; saisie par.
- `Signature` : compte, année, document (`code`, `peas`), date ; unique (compte, année, document).
- `Formation` : compte, thème (PEAS, éthique, fraude et corruption, autre), intitulé, date, organisme, saisie par.

## Règles

1. Le signalement public n'exige aucune connexion, ignore tout jeton envoyé et est limité à 5 envois par heure et par adresse ; le suivi et les messages du lanceur à 30 par heure.
2. Un signalement non anonyme exige un nom ; un signalement anonyme ne garde ni nom ni contact. Au plus 5 pièces de 10 Mo, aux formats PDF, images, Word, texte, audio ou vidéo courants.
3. Le code secret (12 caractères sans ambiguïté) n'est montré qu'une fois et n'est conservé que haché ; un numéro ou un code faux donne la même réponse.
4. Seuls les comptes habilités voient les alertes, sauf celles où ils sont mis en cause ; chaque consultation, modification ou ouverture de pièce est inscrite au journal. La Direction gère les habilitations.
5. Délais : accusé de réception sous 3 jours ouvrés et recevabilité sous 10 jours ouvrés après la réception ; conclusions sous 60 jours après la recevabilité ; droit de réponse de 10 jours ouvrés après les conclusions ; recours sous 15 jours ouvrés après la décision. Jours ouvrés : du lundi au vendredi. Les trois premiers délais sont ceux du référent : leur dépassement marque l'alerte « en retard ».
6. Circuit : accuser réception → recevable (enquête) ou irrecevable (close) → conclure (conclusions exigées ; niveau 1 à 5 et sanction si les faits sont établis) → décider (après la réponse du mis en cause ou la fin du droit de réponse) → recours éventuel dans le délai → clore (après le délai de recours, ou avec l'issue du recours s'il y en a un).
7. L'accusé de réception et les messages du référent apparaissent au lanceur sur la page de suivi ; ses messages et pièces notifient les habilités non mis en cause.
8. Une déclaration annuelle par déclarant et par an ; elle porte « aucun conflit » ou la liste des intérêts. Une déclaration ponctuelle exige la nature du lien et un seul objet : une résolution pour un mandat, un fournisseur ou un intervenant pour un compte.
9. Chaque compte déclare pour lui-même ; la Direction et les habilités déclarent pour un mandataire. Seule la Direction supprime une déclaration (erreur de saisie) : le déclarant ne peut pas lever lui-même son exclusion.
10. Exclusion : le vote d'un mandataire qui a déclaré un conflit sur la résolution est refusé ; toute action sur une réquisition dont l'offre retenue (ou en passe de l'être) est celle d'un fournisseur sur lequel le compte a déclaré un conflit est refusée ; la validation ou le rejet d'un livrable par un compte en conflit avec l'intervenant est refusé.
11. Signature : un compte actif signe une fois par an chaque document, à condition que le document soit déposé.
12. Campagne : pour l'année, taux de signature de chaque document, taux de déclaration annuelle et part des comptes formés à la PEAS, sur les comptes actifs.
13. Statistiques anonymisées (Direction et habilités) : nombre d'alertes par catégorie, statut et niveau, nombre en retard, délais moyens d'accusé et de traitement ; aucun numéro ni nom.

## API (`/api/ethique/`)

Public : `signalements/` (POST), `signalements/suivi/` (POST numéro + code), `signalements/message/` (POST numéro + code + texte et pièces).
Interne : `reglage/`, `moi/`, `signatures/`, `habilitations/` (+ `<id>/`), `comptes/`, `alertes/` (+ `<id>/`, `<id>/<action>/`, `<id>/messages/`, `<id>/pieces/`, `<id>/auditions/`), `pieces/<id>/`, `statistiques/`, `declarations/` (+ `<id>/`, `options/`), `campagne/`, `formations/` (+ `<id>/`).

## Écrans

- Public : `/signaler` (formulaire, puis numéro et code à noter) et `/signaler/suivi` ; lien « Signaler en toute confidentialité » sur la page de connexion.
- `/ethique` : Mon espace (signatures, déclarations, formations), Alertes (registre), Conflits d'intérêts, Campagne, Statistiques, Habilitations — selon les droits.
- `/ethique/alertes/:id` : fiche d'enquête avec échéance, actions du circuit, mis en cause, mesures conservatoires, auditions, pièces, messagerie, journal d'accès.

## Tests

Signalement public (anonymat, code haché, limites de pièces, suivi et message), droits et récusation, journal, délais et circuit, déclarations et leurs contrôles, les trois exclusions, signatures et campagne, statistiques.

## Questions ouvertes

- Délais de 10 jours ouvrés (recevabilité) et 60 jours (enquête) choisis dans les fourchettes du cahier des charges.
- Jours fériés non déduits des délais.
- Signataires limités aux comptes de la plateforme.
