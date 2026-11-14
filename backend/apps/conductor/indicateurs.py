"""Règles de calcul du suivi Conductor (sections 4 et 7, annexe B du cahier des charges).

Fonctions pures : elles reçoivent le dictionnaire produit par donnees.charger() et ne lisent pas la base.
"""
from collections import Counter, defaultdict

from .lecture import cle

SEUIL_PRESENCE = 0.70       # valeurs par défaut quand aucune cible n'est saisie pour le Round
SEUIL_INACTIVITE = 30
SEANCES_MIN_RISQUE = 4      # JP à risque : sous le seuil après au moins 4 séances
JOURS_JAMAIS_VENU = 14      # JP jamais venu : inscrit depuis plus de 14 jours sans présence
SEUIL_FORMATION_JL = 0.5    # formation JL en retard : moins de 50 % à mi-cohorte
PROBA_DOUBLON = 0.70
PROBA_DOUBLON_ROUGE = 0.99

CHAMPS_LIGNE_JP = ("id", "id_jp", "nom", "genre", "age", "cohorte", "classe", "pct_presence",
                   "statut", "alerte", "doublon", "jeune_leader", "jl_id")


# ─── Règles élémentaires ──────────────────────────────────────────────────────

def age(naissance, date_ref):
    if not naissance:
        return None
    return date_ref.year - naissance.year - ((date_ref.month, date_ref.day) < (naissance.month, naissance.day))


def tranche_age(valeur):
    if valeur is None:
        return ""
    if valeur < 18 or valeur > 35:
        return "Hors tranche"
    return "18-24" if valeur <= 24 else "25-29" if valeur <= 29 else "30-35"


def statut_calc(jp, seuil=SEUIL_PRESENCE):
    """Statut_calc de l'annexe B.1. Règle « Terminé à partir du seuil » à valider avec DOT."""
    if jp["statut_conductor"] == "Abandonné" or jp["motif_abandon"]:
        return "Abandon"
    presence = jp["pct_presence"] or 0
    if presence == 0:
        return "Non démarré"
    return "Terminé" if presence >= seuil else "En cours"


def ratio(numerateur, denominateur):
    return numerateur / denominateur if denominateur else None


def prorata(cible, debut, fin, date_ref):
    """Cible attendue à la date du relevé : cible × jours écoulés / durée, bornée entre 0 et la cible."""
    duree = (fin - debut).days
    part = 1 if duree <= 0 else (date_ref - debut).days / duree
    return int(cible * max(0, min(1, part)) + 0.5)  # même arrondi que ARRONDI d'Excel


def couleur(valeur, attendu):
    """Vert à 100 % de l'attendu, orange de 85 à 100 %, rouge en dessous ; aucune couleur sans cible."""
    if valeur is None or not attendu:
        return ""
    return "vert" if valeur >= attendu else "orange" if valeur >= 0.85 * attendu else "rouge"


def couleur_seuil(valeur, seuil):
    if valeur is None or seuil is None:
        return ""
    return "vert" if valeur >= seuil else "rouge"


def couleur_zero(nombre):
    """Indicateurs dont la cible est 0 (annexe D.1 : orange dès 1, rouge au-delà de 5)."""
    return "vert" if nombre == 0 else "orange" if nombre <= 5 else "rouge"


def _moyenne(valeurs):
    valeurs = [v for v in valeurs if v is not None]
    return sum(valeurs) / len(valeurs) if valeurs else None


def _pct(valeur):
    return f"{valeur * 100:.0f} %"


def _par_genre(jps):
    return {"total": len(jps),
            "femmes": sum(j["genre"] == "F" for j in jps),
            "hommes": sum(j["genre"] == "M" for j in jps)}


# ─── Colonnes calculées ───────────────────────────────────────────────────────

def preparer(d):
    """Ajoute à chaque JP et à chaque JL ses colonnes calculées. Sans effet au second appel."""
    if d.get("pret"):
        return d
    ref = d["date_ref"]
    cible = d["cibles"][0] if d["cibles"] else {}
    d["seuil_presence"] = cible.get("seuil_presence") or SEUIL_PRESENCE
    d["seuil_inactivite"] = cible.get("seuil_inactivite_jours") or SEUIL_INACTIVITE

    for jl in d["jls"]:
        jl["cle"] = cle(jl["nom"])
        jl["deploye"] = jl["statut"] == "Déployé"
        jl["formation"] = ratio(jl["modules_faits"] or 0, jl["modules_total"])
        jl["jours_inactif"] = (ref - jl["derniere_utilisation"]).days if jl["derniere_utilisation"] else None
        if jl["jours_inactif"] is not None:
            jl["inactif"] = jl["deploye"] and jl["jours_inactif"] > d["seuil_inactivite"]
        else:
            # sans date d'utilisation, on suit le libellé de Conductor
            jl["inactif"] = jl["deploye"] and cle(jl["activite"]) in ("gonequiet", "neversignedin")
    jl_par_cle = {jl["cle"]: jl for jl in d["jls"]}

    # Doublon : fiche d'un groupe non traité, retrouvée par e-mail (Est_doublon, annexe B.1)
    proba = {}
    for fiche in d["doublons"]:
        if fiche["email"] and not fiche["traite"] and (fiche["probabilite"] or 0) >= PROBA_DOUBLON:
            email = fiche["email"].lower()
            proba[email] = max(proba.get(email, 0), fiche["probabilite"])

    d["par_jl"] = defaultdict(list)
    for jp in d["jps"]:
        jp["age"] = age(jp["date_naissance"], ref)
        jp["tranche"] = tranche_age(jp["age"])
        jp["inscrit"] = bool(jp["classe"])
        jp["statut"] = statut_calc(jp, d["seuil_presence"])
        jp["cle_jl"] = cle(jp["jeune_leader"])
        jl = jl_par_cle.get(jp["cle_jl"])
        jp["jl_id"] = jl["id"] if jl else None
        jp["doublon"] = proba.get(jp["email"].lower()) if jp["email"] else None
        jp["alerte"] = ""
        if jp["inscrit"] and jp["statut"] == "Non démarré":
            enregistre = jp["date_enregistrement"]
            if not enregistre or (ref - enregistre).days > JOURS_JAMAIS_VENU:
                jp["alerte"] = "Jamais venu"
        elif jp["inscrit"] and jp["statut"] == "En cours":
            # on n'écarte que les JP dont on sait qu'ils ont eu moins de 4 séances :
            # sans présence quotidienne pour ce JP, le nombre est inconnu et l'alerte est maintenue
            nb_seances = d["seances"].get(jp["id_jp"])
            if nb_seances is None or nb_seances >= SEANCES_MIN_RISQUE:
                jp["alerte"] = "Présence < 70 %"
        d["par_jl"][jp["cle_jl"]].append(jp)

    # Totaux du Round : un JP présent dans deux cohortes compte une fois (on garde sa dernière cohorte)
    d["uniques"] = list({jp["id_jp"]: jp for jp in sorted(d["jps"], key=lambda j: j["cohorte"] or 0)}.values())
    d["pret"] = True
    return d


def ligne_jp(jp):
    return {champ: jp[champ] for champ in CHAMPS_LIGNE_JP}


# ─── Synthèse du Round ────────────────────────────────────────────────────────

def cohortes(d):
    """Avancement de chaque cohorte face à sa cible et à la cible attendue au prorata (JP2)."""
    preparer(d)
    lignes = []
    for cible in d["cibles"]:
        jps = [j for j in d["jps"] if j["cohorte"] == cible["cohorte"]]
        attendu = prorata(cible["cible_jp"], cible["date_debut"], cible["date_fin"], d["date_ref"])
        lignes.append({
            "cohorte": cible["cohorte"], "date_debut": cible["date_debut"], "date_fin": cible["date_fin"],
            "cible": cible["cible_jp"], "traites": len(jps), "attendu": attendu, "ecart": len(jps) - attendu,
            "taux": ratio(len(jps), cible["cible_jp"]), "couleur": couleur(len(jps), attendu),
            "femmes": sum(j["genre"] == "F" for j in jps), "hommes": sum(j["genre"] == "M" for j in jps),
        })
    return lignes


def groupes_doublons(d):
    groupes = defaultdict(list)
    for fiche in d["doublons"]:
        groupes[fiche["groupe"]].append(fiche)
    resultat = [{
        "groupe": groupe,
        "probabilite": max(f["probabilite"] or 0 for f in fiches),
        "type_correspondance": fiches[0]["type_correspondance"],
        "traite": all(f["traite"] for f in fiches),
        "fiches": [{champ: f[champ] for champ in
                    ("nom", "jeune_leader", "organisation", "cohorte", "pct_presence", "autre_partenaire")}
                   for f in fiches],
    } for groupe, fiches in groupes.items()]
    return sorted(resultat, key=lambda g: (g["traite"], -g["probabilite"], g["groupe"]))


def _kpi(code, libelle, valeur, fmt="nb", cible="—", couleur_="", detail=""):
    return {"code": code, "libelle": libelle, "valeur": valeur, "format": fmt,
            "cible": cible, "couleur": couleur_, "detail": detail}


def synthese(d):
    """Indicateurs JP1 à DQ1 (section 4) et données des graphiques de la synthèse."""
    preparer(d)
    ref, cibles = d["date_ref"], d["cibles"]

    def cible(champ):
        return next((c[champ] for c in cibles if c[champ]), None)

    enregistres = d["uniques"]
    inscrits = [j for j in enregistres if j["inscrit"]]
    statuts = Counter(j["statut"] for j in inscrits)
    termines = [j for j in inscrits if j["statut"] == "Terminé"]
    tranches = Counter(j["tranche"] for j in inscrits)
    motifs = Counter(j["motif_abandon"] or "Non renseigné" for j in inscrits if j["statut"] == "Abandon")
    lignes_cohortes = cohortes(d)

    cible_round = sum(c["cible_jp"] for c in cibles) or None
    attendu_round = sum(c["attendu"] for c in lignes_cohortes)
    cible_femmes = cible("cible_femmes")
    cible_pdh = cible("cible_pdh")
    cible_achevement = cible("cible_achevement_jp")
    cible_deploiement = cible("cible_deploiement_jl")

    femmes = sum(j["genre"] == "F" for j in enregistres)
    part_femmes = ratio(femmes, len(enregistres))
    pdh = sum(j["pdh"] for j in enregistres)
    attendu_pdh = prorata(cible_pdh, min(c["date_debut"] for c in cibles),
                          max(c["date_fin"] for c in cibles), ref) if cible_pdh else None
    achevement = ratio(len(termines), len(inscrits))
    rural, deplaces, refugies = (sum(j[champ] for j in inscrits) for champ in ("rural", "deplace", "refugie"))

    jls = d["jls"]
    deployes = [j for j in jls if j["deploye"]]
    deployees = sum(j["genre"] == "F" for j in deployes)
    part_deployees = ratio(deployees, len(deployes))
    deploiement = ratio(len(deployes), len(jls))
    formation = _moyenne(j["formation"] for j in jls)
    complets = sum(j["formation"] == 1 for j in jls)
    # JL4 n'a de sens que si le rapport « Login Activity » a été importé
    connexion_connue = any(j["activite"] or j["derniere_utilisation"] for j in deployes)
    inactifs = sum(j["inactif"] for j in deployes)
    actifs = ratio(len(deployes) - inactifs, len(deployes)) if connexion_connue else None
    charges = [sum(jp["inscrit"] for jp in d["par_jl"].get(j["cle"], [])) for j in deployes]
    places = [j for j in deployes if j["organisation_hote"]]
    organisations = {cle(j["organisation_hote"]) for j in places}

    anomalies = d["anomalies"]
    non_saisies = sum(a["type"] == "Présence non saisie" for a in anomalies)
    jl_en_anomalie = len({cle(a["nom_jl"]) for a in anomalies})
    non_traites = [g for g in groupes_doublons(d) if not g["traite"]]
    fiches_doublons = sum(len(g["fiches"]) for g in non_traites)

    def fixee(valeur):
        return _pct(valeur) if valeur else "À fixer"

    kpi = [
        _kpi("JP1", "Taux d'enregistrement JP", ratio(len(enregistres), cible_round), "pct",
             f"100 % ({cible_round})" if cible_round else "À fixer", couleur(len(enregistres), attendu_round),
             f"{len(enregistres)} enregistrés, {attendu_round} attendus à ce jour"),
        _kpi("JP3", "Taux d'achèvement", achevement, "pct", fixee(cible_achevement),
             couleur(achevement, cible_achevement), f"{len(termines)} terminés sur {len(inscrits)} inscrits"),
        _kpi("JP4", "JP en cours sous le seuil de présence", statuts["En cours"], cible="Le plus bas possible"),
        _kpi("JP5", "Inscrits non démarrés", statuts["Non démarré"], cible="0",
             couleur_=couleur_zero(statuts["Non démarré"])),
        _kpi("JP6", "Taux d'attrition", ratio(statuts["Abandon"], len(inscrits)), "pct",
             "Le plus bas possible", detail=f"{statuts['Abandon']} abandons"),
        _kpi("JP7", "Part de femmes JP", part_femmes, "pct",
             f"≥ {_pct(cible_femmes)}" if cible_femmes else "À fixer",
             couleur_seuil(part_femmes, cible_femmes), f"{femmes} femmes sur {len(enregistres)}"),
        _kpi("JP8", "JP en situation de handicap", ratio(pdh, cible_pdh) if cible_pdh else pdh,
             "pct" if cible_pdh else "nb", f"100 % ({cible_pdh})" if cible_pdh else "À fixer",
             couleur(pdh, attendu_pdh), f"{pdh} PDH"),
        _kpi("JP9", "Rural / déplacés / réfugiés (inscrits)", f"{rural} / {deplaces} / {refugies}", "texte"),
        _kpi("JP10", "Âge 18-24 / 25-29 / 30-35 (inscrits)",
             f"{tranches['18-24']} / {tranches['25-29']} / {tranches['30-35']}", "texte"),
        _kpi("JL1", "Taux de déploiement JL", deploiement, "pct", fixee(cible_deploiement),
             couleur(deploiement, cible_deploiement), f"{len(deployes)} déployés sur {len(jls)} recrutés"),
        _kpi("JL2", "Part de femmes JL déployées", part_deployees, "pct",
             f"≥ {_pct(cible_femmes)}" if cible_femmes else "À fixer",
             couleur_seuil(part_deployees, cible_femmes), f"{deployees} sur {len(deployes)}"),
        _kpi("JL3", "Achèvement de la formation JL", formation, "pct", "100 %", couleur(formation, 1),
             f"{complets} JL ont tout complété"),
        _kpi("JL4", "JL actifs sur Conductor", actifs, "pct", "100 %", couleur(actifs, 1),
             f"{len(deployes) - inactifs} sur {len(deployes)}" if connexion_connue else "Login Activity non importé"),
        _kpi("JL5", "Anomalies de saisie", len(anomalies), cible="0", couleur_=couleur_zero(len(anomalies)),
             detail=f"{jl_en_anomalie} JL concernés"),
        _kpi("JL6", "Charge par JL (JP inscrits)", f"{min(charges)} à {max(charges)}" if charges else "—", "texte"),
        _kpi("ORG1", "Capacité d'accueil", f"{len(places)} JL / {len(organisations)} OH", "texte"),
        _kpi("DQ1", "Doublons potentiels (groupes)", len(non_traites), cible="0",
             couleur_=couleur_zero(len(non_traites)), detail=f"{fiches_doublons} fiches"),
    ]

    releve = {k["code"]: k["valeur"] for k in kpi if isinstance(k["valeur"], (int, float))}
    releve.update(JP_ENREGISTRES=len(enregistres), JP_INSCRITS=len(inscrits), JP_TERMINES=len(termines))

    return {
        "round": d["round"], "date_ref": ref, "kpi": kpi, "releve": releve, "cohortes": lignes_cohortes,
        "jp": {
            "enregistres": _par_genre(enregistres), "inscrits": _par_genre(inscrits),
            "termines": _par_genre(termines), "en_cours": statuts["En cours"],
            "non_demarres": statuts["Non démarré"], "abandons": statuts["Abandon"],
            "pdh": pdh, "pdh_inscrits": sum(j["pdh"] for j in inscrits),
            "rural": rural, "deplaces": deplaces, "refugies": refugies,
            "tranches": {t: tranches[t] for t in ("18-24", "25-29", "30-35")},
            "motifs_abandon": [{"motif": m, "nb": n} for m, n in motifs.most_common()],
        },
        "jl": {
            "recrutes": len(jls), "deployes": len(deployes), "deployees": deployees,
            "par_statut": [{"statut": s or "Non renseigné", "nb": n}
                           for s, n in Counter(j["statut"] for j in jls).most_common()],
            "formation_complete": complets, "inactifs": inactifs,
        },
        "anomalies": {"total": len(anomalies), "jl_concernes": jl_en_anomalie,
                      "presence_non_saisie": non_saisies, "plus_3_modules": len(anomalies) - non_saisies},
        "doublons": {"groupes": len(non_traites), "fiches": fiches_doublons},
    }


# ─── Jeunes Leaders ───────────────────────────────────────────────────────────

def classement(d, tous=False):
    """Tous les JL côte à côte, classés par taux d'achèvement. Par défaut : déployés ou ayant des JP."""
    preparer(d)
    anomalies = Counter(cle(a["nom_jl"]) for a in d["anomalies"])
    lignes = []
    for jl in d["jls"]:
        jps = d["par_jl"].get(jl["cle"], [])
        if not (tous or jl["deploye"] or jps):
            continue
        inscrits = [j for j in jps if j["inscrit"]]
        statuts = Counter(j["statut"] for j in inscrits)
        lignes.append({
            "id": jl["id"], "nom": jl["nom"], "statut": jl["statut"], "genre": jl["genre"],
            # « enregistrés » (rapport JL) et « inscrits » (rattachés à une classe) ne se mélangent pas
            "nb_jp_rapport": jl["nb_jp"], "enregistres": len(jps), "inscrits": len(inscrits),
            "termines": statuts["Terminé"], "en_cours": statuts["En cours"],
            "non_demarres": statuts["Non démarré"], "abandons": statuts["Abandon"],
            "taux_achevement": ratio(statuts["Terminé"], len(inscrits)),
            "presence_moyenne": _moyenne(j["pct_presence"] for j in jps),
            "modules_faits": jl["modules_faits"], "modules_total": jl["modules_total"],
            "formation": jl["formation"], "anomalies": anomalies[jl["cle"]],
            "jours_inactif": jl["jours_inactif"], "inactif": jl["inactif"],
        })
    # Même règle que EQUATION.RANG : les ex æquo partagent le rang
    taux = sorted((l["taux_achevement"] for l in lignes if l["taux_achevement"] is not None), reverse=True)
    for ligne in lignes:
        ligne["rang"] = taux.index(ligne["taux_achevement"]) + 1 if ligne["taux_achevement"] is not None else None
    return sorted(lignes, key=lambda l: (l["rang"] is None, l["rang"] or 0, l["nom"]))


def _couleur_activite(jl):
    if jl["jours_inactif"] is None:
        return "rouge" if cle(jl["activite"]) == "neversignedin" else ""
    return "rouge" if jl["jours_inactif"] > 30 else "orange" if jl["jours_inactif"] > 14 else "vert"


def fiche_jl(d, jl_id, seances=()):
    """Fiche d'un Jeune Leader (section 6.1). `seances` : couples (date, présent) de ses classes."""
    lignes = classement(d, tous=True)
    resultats = next((l for l in lignes if l["id"] == jl_id), None)
    if resultats is None:
        return None
    jl = next(j for j in d["jls"] if j["id"] == jl_id)
    jps = sorted(d["par_jl"].get(jl["cle"], []), key=lambda j: (j["pct_presence"] or 0, j["nom"]))
    inscrits = [j for j in jps if j["inscrit"]]
    tranches = Counter(j["tranche"] for j in inscrits)

    semaines = defaultdict(lambda: [0, 0])
    for jour, present in seances:
        annee, semaine, _ = jour.isocalendar()
        semaines[(annee, semaine)][0] += bool(present)
        semaines[(annee, semaine)][1] += 1

    achevement_moyen = _moyenne(l["taux_achevement"] for l in lignes)
    presence_moyenne = _moyenne(l["presence_moyenne"] for l in lignes)

    def ecart(valeur, moyenne):
        return None if valeur is None or moyenne is None else valeur - moyenne

    return {
        "id": jl_id, "round": d["round"], "date_ref": d["date_ref"],
        "identite": {
            **{champ: jl[champ] for champ in (
                "nom", "email", "genre", "pdh", "statut", "organisation_hote", "date_enregistrement",
                "code_conduite", "protection_enfant", "contrat_jl")},
            "classes": sorted({j["classe"] for j in inscrits}),
            "cohortes": sorted({j["cohorte"] for j in jps if j["cohorte"]}),
        },
        "formation": {champ: jl[champ] for champ in (
            "modules_faits", "modules_total", "formation", "nb_en_cours", "nb_non_commences")},
        "activite": {
            "libelle": jl["activite"], "derniere_connexion": jl["derniere_connexion"],
            "derniere_utilisation": jl["derniere_utilisation"], "jours": jl["jours_inactif"],
            "couleur": _couleur_activite(jl),
        },
        "resultats": resultats,
        "comparaison": {
            "nb_classes": sum(l["rang"] is not None for l in lignes),
            "achevement_moyen": achevement_moyen, "presence_moyenne": presence_moyenne,
            "ecart_achevement": ecart(resultats["taux_achevement"], achevement_moyen),
            "ecart_presence": ecart(resultats["presence_moyenne"], presence_moyenne),
        },
        "profil": {
            "inscrits": len(inscrits),
            "femmes": sum(j["genre"] == "F" for j in inscrits),
            "pdh": sum(j["pdh"] for j in inscrits),
            "rural": sum(j["rural"] for j in inscrits),
            "refugies": sum(j["refugie"] for j in inscrits),
            "tranches": {t: tranches[t] for t in ("18-24", "25-29", "30-35")},
        },
        "presence_semaine": [{"semaine": f"{annee}-S{semaine:02d}", "taux": presents / total}
                             for (annee, semaine), (presents, total) in sorted(semaines.items())],
        "anomalies": sorted(({"date": a["date"], "type": a["type"], "classe": a["classe"]}
                             for a in d["anomalies"] if cle(a["nom_jl"]) == jl["cle"]), key=lambda a: a["date"]),
        "doublons": sum(1 for f in d["doublons"] if not f["traite"] and cle(f["jeune_leader"]) == jl["cle"]),
        "alertes": [a for a in alertes(d) if a.get("jl_id") == jl_id and "jp_id" not in a],
        "jps": [ligne_jp(j) for j in jps],
    }


# ─── Jeunes Pairs ─────────────────────────────────────────────────────────────

def fiche_jp(d, jp_id, seances=()):
    """Fiche d'un Jeune Pair (section 6.2). `seances` : dictionnaires date, present, module."""
    preparer(d)
    jp = next((j for j in d["jps"] if j["id"] == jp_id), None)
    if jp is None:
        return None
    jl = next((j for j in d["jls"] if j["id"] == jp["jl_id"]), None)
    email = (jp["email"] or "").lower()
    groupes = {f["groupe"] for f in d["doublons"] if email and f["email"].lower() == email and not f["traite"]}
    autres = [{champ: f[champ] for champ in (
        "groupe", "probabilite", "type_correspondance", "nom", "jeune_leader", "organisation", "pct_presence")}
        for f in d["doublons"] if f["groupe"] in groupes and f["email"].lower() != email]

    signalements = []
    if jp["alerte"]:
        signalements.append({"niveau": "rouge" if jp["alerte"] == "Jamais venu" else "orange",
                             "libelle": jp["alerte"]})
    if jp["doublon"]:
        signalements.append({"niveau": "rouge" if jp["doublon"] >= PROBA_DOUBLON_ROUGE else "orange",
                             "libelle": f"Doublon potentiel à {_pct(jp['doublon'])}"})
    return {
        "id": jp_id, "round": d["round"], "date_ref": d["date_ref"],
        "identite": {champ: jp[champ] for champ in (
            "nom", "genre", "age", "date_naissance", "telephone", "email", "consentement",
            "pdh", "deplace", "refugie", "rural", "nb_enfants")},
        "parcours": {
            **{champ: jp[champ] for champ in (
                "jeune_leader", "jl_id", "classe", "cohorte", "date_enregistrement",
                "statut", "statut_conductor", "motif_abandon")},
            "organisation": jl["organisation_hote"] if jl else "",
        },
        "presence": {"taux": jp["pct_presence"], "seuil": d["seuil_presence"], "seances": list(seances)},
        "alertes": signalements,
        "doublons": autres,
    }


# ─── Alertes et contrôles ─────────────────────────────────────────────────────

def _mi_cohorte_atteinte(d):
    """Vrai si le relevé a dépassé le milieu de la dernière cohorte commencée."""
    commencees = [c for c in d["cibles"] if c["date_debut"] <= d["date_ref"]]
    if not commencees:
        return False
    derniere = max(commencees, key=lambda c: c["date_debut"])
    return d["date_ref"] >= derniere["date_debut"] + (derniere["date_fin"] - derniere["date_debut"]) / 2


def alertes(d):
    """Liste des alertes de la section 7, avec leur niveau et la personne qui doit agir."""
    preparer(d)
    resultat = []

    def ajouter(type_, niveau, qui_agit, libelle, detail="", **liens):
        resultat.append({"type": type_, "niveau": niveau, "qui_agit": qui_agit,
                         "libelle": libelle, "detail": detail, **liens})

    for c in cohortes(d):
        if c["traites"] < c["attendu"]:
            ajouter("Cohorte en retard", "rouge", "Coordination", f"Cohorte {c['cohorte']}",
                    f"{c['traites']} JP traités pour {c['attendu']} attendus à ce jour ({c['ecart']})")

    cible_femmes = next((c["cible_femmes"] for c in d["cibles"] if c["cible_femmes"]), None)
    deployes = [j for j in d["jls"] if j["deploye"]]
    for population, groupe in (("JP", d["uniques"]), ("JL déployés", deployes)):
        part = ratio(sum(x["genre"] == "F" for x in groupe), len(groupe))
        if couleur_seuil(part, cible_femmes) == "rouge":
            ajouter("Cible genre manquée", "rouge", "Coordination", f"Part de femmes {population}",
                    f"{_pct(part)} pour une cible de {_pct(cible_femmes)}")

    mi_cohorte = _mi_cohorte_atteinte(d)
    for jl in d["jls"]:
        if jl["inactif"]:
            depuis = f"{jl['jours_inactif']} jours sans utilisation" if jl["jours_inactif"] is not None \
                else (jl["activite"] or "Jamais connecté")
            ajouter("JL inactif", "orange", "Superviseur", jl["nom"], depuis, jl_id=jl["id"])
        if jl["deploye"] and mi_cohorte and jl["formation"] is not None and jl["formation"] < SEUIL_FORMATION_JL:
            ajouter("Formation JL en retard", "orange", "Formation", jl["nom"],
                    f"{jl['modules_faits'] or 0} modules sur {jl['modules_total']}", jl_id=jl["id"])

    jl_par_cle = {jl["cle"]: jl for jl in d["jls"]}
    for a in d["anomalies"]:
        jl = jl_par_cle.get(cle(a["nom_jl"]))
        anormale = a["type"] == "Plus de 3 modules"
        ajouter("Saisie anormale" if anormale else "Présence non saisie", "orange",
                "MERL" if anormale else "JL", a["nom_jl"],
                f"{a['date']:%d/%m/%Y}" + (f" · {a['classe']}" if a["classe"] else ""),
                jl_id=jl["id"] if jl else None)

    for jp in d["jps"]:
        liens = {"jp_id": jp["id"], "jl_id": jp["jl_id"], "jl": jp["jeune_leader"]}
        if jp["alerte"] == "Jamais venu":
            ajouter("JP jamais venu", "rouge", "JL", jp["nom"], "Inscrit sans aucune présence", **liens)
        elif jp["alerte"]:
            ajouter("JP à risque", "orange", "JL + superviseur", jp["nom"],
                    f"Présence {_pct(jp['pct_presence'])}", **liens)
        if jp["doublon"]:
            ajouter("Doublon potentiel", "rouge" if jp["doublon"] >= PROBA_DOUBLON_ROUGE else "orange",
                    "MERL", jp["nom"], f"Probabilité {_pct(jp['doublon'])}", **liens)
    return sorted(resultat, key=lambda a: a["niveau"] != "rouge")  # les actions requises d'abord


def _totaux_conductor(presence_jl):
    """Totaux du « Résumé de la présence » (lignes du sexe T) pour les comparer aux nôtres."""
    mots = {"inscrits": "inscrit", "termines": "termin", "abandons": "abandon"}
    totaux = defaultdict(dict)
    for ligne in presence_jl:
        if cle(ligne["sexe"]) not in ("t", "total"):
            continue
        indicateur = cle(ligne["indicateur"])
        for nom, mot in mots.items():
            if mot in indicateur:
                # max et non somme : « abandons » et « total des abandons » peuvent coexister pour un même JL
                identite = (cle(ligne["nom_jl"]), ligne["cohorte"])
                totaux[nom][identite] = max(totaux[nom].get(identite, 0), ligne["valeur"])
    return {nom: sum(valeurs.values()) for nom, valeurs in totaux.items()}


def controles(d):
    """Contrôles automatiques à chaque import (section 7) : écarts avec Conductor et fiches à corriger."""
    preparer(d)
    inscrits = [j for j in d["uniques"] if j["inscrit"]]
    statuts = Counter(j["statut"] for j in inscrits)
    calcules = {"inscrits": len(inscrits), "termines": statuts["Terminé"], "abandons": statuts["Abandon"]}
    ecarts = [{"indicateur": nom, "calcule": calcules[nom], "conductor": total, "ecart": calcules[nom] - total}
              for nom, total in _totaux_conductor(d["presence_jl"]).items()]

    def a_corriger(condition):
        fiches = [j for j in d["uniques"] if condition(j)]
        return {"nb": len(fiches), "exemples": [{"id": j["id"], "nom": j["nom"]} for j in fiches[:20]]}

    return {
        "ecarts_conductor": ecarts,
        "tests_exclus": d["nb_tests"],
        "qualite": {
            "age_hors_tranche": a_corriger(lambda j: j["tranche"] == "Hors tranche"),
            "naissance_manquante": a_corriger(lambda j: not j["date_naissance"]),
            "genre_vide": a_corriger(lambda j: not j["genre"]),
            "sans_jl": a_corriger(lambda j: j["jl_id"] is None),
        },
    }
