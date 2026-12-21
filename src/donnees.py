"""
Étape A1 : préparation des données (cas 18 bases, flotte option 1).

Lit le fichier Excel du dataset Zenodo une seule fois, extrait les tables
utiles, les convertit en tableaux numpy indexés à partir de 0, contrôle leur
cohérence avec l'énoncé, puis les sauvegarde dans data/processed/.

Conventions (utilisées dans tout le projet) :
    type    : 0 = ALS, 1 = BLS
    période : 0 = jour (7 h - 22 h, 15 h), 1 = nuit (22 h - 7 h, 9 h)
    zone    : 0 .. 198   (zone n° i dans l'Excel -> indice i - 1)
    base    : 0 .. 17    (base n° j dans l'Excel -> indice j - 1)

Sorties :
    data/processed/donnees.npz
        lam          (2, 2, 199)  taux d'arrivée [type, période, zone], appels/heure
        T_bz         (2, 18, 199) temps de trajet base -> zone [période, base, zone], minutes
        T_bb         (2, 18, 18)  temps de trajet base -> base [période, base, base], minutes
        base_zone    (18,)        indice de la zone où se trouve chaque base
        service_moy  (199,)       temps de service moyen (min) selon la province de la zone
        flotte       (2, 18)      ambulances par [type, base] au départ
    data/processed/zones.csv      référentiel des zones (noms, province, population)
    data/processed/bases.csv      référentiel des bases (noms, zone, flotte initiale)

Utilisation :
    python src/donnees.py
"""

from pathlib import Path

import numpy as np
import pandas as pd


# ==================================================
# 1. CHEMINS ET PARAMÈTRES
# ==================================================

ROOT = Path(__file__).resolve().parents[1]
FICHIER_EXCEL = ROOT / "data" / "raw" / "dataset_ambulances.xlsx"
DOSSIER_SORTIE = ROOT / "data" / "processed"

NB_ZONES = 199
NB_BASES = 18

HEURES_JOUR = 15            # 7 h - 22 h
HEURES_NUIT = 9             # 22 h - 7 h

# Flotte option 1 (version de base : flotte constante = valeur de jour)
FLOTTE_TOTALE = {"ALS": 19, "BLS": 38}
MINIMUM_PAR_BASE = {"ALS": 1, "BLS": 2}     # hypothèse : aucune base vide
CAPACITE_PAR_TYPE = 5                       # au plus 5 ambulances de chaque type par base

# Temps de service moyen par province (énoncé), en minutes.
# La Table 6 du dataset n'est PAS utilisée : l'énoncé impose ces moyennes.
SERVICE_MOYEN_PROVINCE = {
    "Fez": 40,
    "Meknes": 40,
    "El Hajeb": 60,
    "Ifrane": 60,
    "Sefrou": 60,
    "Boulemane": 80,
    "Taounate": 80,
    "Taza": 80,
    "Moulay Yacoub": 80,
}

# Feuilles utilisées (noms exacts dans le fichier Excel)
FEUILLES = {
    "t1": "Table1. Indexes of demand areas",
    "t3": "Table 3. Population size in eac",
    "t5": "Table 5. Demand arrival rates",
    "t7": "Table 7.Potential sites",
    "t9": "Table 9. Travel time (18, 199)",
    "t12": "Table 12. Travel time (18,18)",
}


# ==================================================
# 2. LECTURE DE L'EXCEL (UNE SEULE FOIS)
# ==================================================

def lire_excel(chemin=FICHIER_EXCEL):
    """Lit toutes les feuilles utiles en une seule ouverture du fichier."""
    if not chemin.exists():
        raise FileNotFoundError(f"Fichier introuvable : {chemin}")

    feuilles = pd.read_excel(
        chemin,
        sheet_name=list(FEUILLES.values()),
        header=None,
    )
    return {cle: feuilles[nom] for cle, nom in FEUILLES.items()}


# ==================================================
# 3. ZONES ET PROVINCES (TABLES 1 ET 3)
# ==================================================

def extraire_provinces(t1):
    """Dictionnaire {numéro de zone (1..199) : province}."""
    correspondance = {}
    province_actuelle = None

    for _, ligne in t1.iloc[9:19].iterrows():
        province = ligne.iloc[2]
        indices = ligne.iloc[4]

        # Cellules province fusionnées : on garde la dernière province lue
        if pd.notna(province):
            province_actuelle = str(province).strip()

        if pd.isna(indices):
            continue

        for x in str(indices).split(";"):
            if x.strip():
                correspondance[int(x.strip())] = province_actuelle

    assert len(correspondance) == NB_ZONES, "Table 1 : nombre de zones incorrect"
    return correspondance


def extraire_zones(t1, t3):
    """Référentiel des zones : id_zone (1..199), nom, province, population."""
    zones = t3.iloc[12:211, [2, 3, 4]].copy()
    zones.columns = ["nom_zone", "id_zone", "population"]

    zones["id_zone"] = pd.to_numeric(zones["id_zone"], errors="coerce")
    zones["population"] = pd.to_numeric(zones["population"], errors="coerce")
    zones = zones.dropna(subset=["nom_zone", "id_zone", "population"]).copy()

    zones["id_zone"] = zones["id_zone"].astype(int)
    zones["nom_zone"] = zones["nom_zone"].astype(str).str.strip()
    zones["province"] = zones["id_zone"].map(extraire_provinces(t1))

    zones = zones[["id_zone", "nom_zone", "province", "population"]]
    zones = zones.sort_values("id_zone").reset_index(drop=True)

    assert len(zones) == NB_ZONES, "Table 3 : nombre de zones incorrect"
    assert zones["id_zone"].tolist() == list(range(1, NB_ZONES + 1))
    assert zones["province"].notna().all(), "Zone sans province"
    return zones


def temps_service_par_zone(zones):
    """Temps de service moyen (min) de chaque zone, selon sa province."""
    service = zones["province"].str.strip().map(SERVICE_MOYEN_PROVINCE)
    assert service.notna().all(), "Province sans temps de service"
    return service.to_numpy(dtype=float)


# ==================================================
# 4. TAUX D'ARRIVÉE (TABLE 5)
# ==================================================

def extraire_taux_arrivee(t5):
    """Taux par zone (appels/heure) : als_jour, als_nuit, bls_jour, bls_nuit."""
    taux = t5.iloc[11:210, 1:6].copy()
    taux.columns = ["id_zone", "als_jour", "als_nuit", "bls_jour", "bls_nuit"]

    # "i=12" -> 12
    taux["id_zone"] = taux["id_zone"].astype(str).str.extract(r"(\d+)")[0].astype(int)

    for col in ["als_jour", "als_nuit", "bls_jour", "bls_nuit"]:
        taux[col] = pd.to_numeric(taux[col], errors="coerce")

    taux = taux.sort_values("id_zone").reset_index(drop=True)

    assert len(taux) == NB_ZONES, "Table 5 : nombre de zones incorrect"
    assert taux["id_zone"].tolist() == list(range(1, NB_ZONES + 1))
    assert taux.notna().all().all(), "Table 5 : valeurs manquantes"
    assert (taux.iloc[:, 1:] >= 0).all().all(), "Table 5 : taux négatif"
    return taux


# ==================================================
# 5. BASES (TABLE 7)
# ==================================================

def extraire_bases(t7):
    """Bases du cas 1 (18 bases) : id_base (1..18), nom, id_zone (1..199)."""
    bases = t7.iloc[9:27, [2, 3, 4]].copy()
    bases.columns = ["nom_base", "indice_j", "indice_i"]

    bases["id_base"] = bases["indice_j"].astype(str).str.extract(r"j=(\d+)")[0].astype(int)
    bases["id_zone"] = bases["indice_i"].astype(str).str.extract(r"i=(\d+)")[0].astype(int)
    bases["nom_base"] = bases["nom_base"].astype(str).str.strip()

    bases = bases[["id_base", "nom_base", "id_zone"]]
    bases = bases.sort_values("id_base").reset_index(drop=True)

    assert bases["id_base"].tolist() == list(range(1, NB_BASES + 1))
    assert bases["id_zone"].between(1, NB_ZONES).all()
    assert bases["id_zone"].nunique() == NB_BASES
    return bases


# ==================================================
# 6. TEMPS DE TRAJET (TABLES 9 ET 12)
# ==================================================

def _matrice(bloc, nb_lignes, nb_colonnes, nom):
    """Convertit un bloc de DataFrame en matrice numpy et la contrôle."""
    m = bloc.apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    assert m.shape == (nb_lignes, nb_colonnes), f"{nom} : dimensions {m.shape}"
    assert not np.isnan(m).any(), f"{nom} : valeurs manquantes"
    assert (m >= 0).all(), f"{nom} : temps négatif"
    return m


def _verifier_ids_bases(colonne, nom):
    ids = pd.to_numeric(colonne, errors="coerce")
    assert ids.notna().all(), f"{nom} : identifiants de bases manquants"
    assert ids.astype(int).tolist() == list(range(1, NB_BASES + 1)), \
        f"{nom} : bases dans un ordre inattendu"


def extraire_trajets_base_zone(t9):
    """T_bz[période, base, zone] en minutes, forme (2, 18, 199).

    Table 9 : 18 lignes, la période 1 (199 colonnes) puis la période 2
    (199 colonnes) côte à côte.
    """
    _verifier_ids_bases(t9.iloc[9:27, 1], "Table 9")
    jour = _matrice(t9.iloc[9:27, 3:202], NB_BASES, NB_ZONES, "Table 9 jour")
    nuit = _matrice(t9.iloc[9:27, 202:401], NB_BASES, NB_ZONES, "Table 9 nuit")
    return np.stack([jour, nuit])


def extraire_trajets_base_base(t12):
    """T_bb[période, base, base] en minutes, forme (2, 18, 18)."""
    _verifier_ids_bases(t12.iloc[11:29, 1], "Table 12")
    jour = _matrice(t12.iloc[11:29, 3:21], NB_BASES, NB_BASES, "Table 12 jour")
    nuit = _matrice(t12.iloc[11:29, 21:39], NB_BASES, NB_BASES, "Table 12 nuit")
    return np.stack([jour, nuit])


# ==================================================
# 7. RÉPARTITION INITIALE DE LA FLOTTE
# ==================================================

def poids_bassins(T_jour, demande_zone):
    """Demande totale des zones dont chaque base est la plus proche (de jour)."""
    base_proche = np.asarray(T_jour, dtype=float).argmin(axis=0)
    return np.bincount(base_proche, weights=demande_zone, minlength=T_jour.shape[0])


def repartir_flotte(poids, total, minimum, maximum=CAPACITE_PAR_TYPE):
    """
    Donne `minimum` ambulances à chaque base, puis attribue les suivantes une
    par une à la base qui a le plus grand rapport poids / (ambulances + 1)
    (méthode des plus forts quotients, dite de D'Hondt), sans dépasser `maximum`.
    """
    poids = np.asarray(poids, dtype=float)
    allocation = np.full(len(poids), minimum, dtype=int)

    if total < allocation.sum():
        raise ValueError("Le minimum demandé dépasse la flotte disponible.")
    if total > len(poids) * maximum:
        raise ValueError("La capacité maximale des bases est dépassée.")

    for _ in range(total - allocation.sum()):
        score = np.where(allocation < maximum, poids / (allocation + 1), -np.inf)
        allocation[np.argmax(score)] += 1

    assert allocation.sum() == total
    assert allocation.min() >= minimum
    assert allocation.max() <= maximum
    return allocation


# ==================================================
# 8. ASSEMBLAGE
# ==================================================

def construire_donnees_modele(chemin=FICHIER_EXCEL):
    """Retourne (donnees, zones, bases) : tableaux numpy + référentiels."""
    t = lire_excel(chemin)

    zones = extraire_zones(t["t1"], t["t3"])
    taux = extraire_taux_arrivee(t["t5"])
    bases = extraire_bases(t["t7"])
    T_bz = extraire_trajets_base_zone(t["t9"])
    T_bb = extraire_trajets_base_base(t["t12"])

    # Taux d'arrivée [type, période, zone]
    lam = np.array([
        [taux["als_jour"].to_numpy(), taux["als_nuit"].to_numpy()],
        [taux["bls_jour"].to_numpy(), taux["bls_nuit"].to_numpy()],
    ], dtype=float)

    base_zone = bases["id_zone"].to_numpy() - 1          # indices 0..198
    service_moy = temps_service_par_zone(zones)

    # Demande moyenne par jour et par zone, pour chaque type
    demande = lam[:, 0] * HEURES_JOUR + lam[:, 1] * HEURES_NUIT     # (2, 199)

    flotte = np.array([
        repartir_flotte(poids_bassins(T_bz[0], demande[0]),
                        FLOTTE_TOTALE["ALS"], MINIMUM_PAR_BASE["ALS"]),
        repartir_flotte(poids_bassins(T_bz[0], demande[1]),
                        FLOTTE_TOTALE["BLS"], MINIMUM_PAR_BASE["BLS"]),
    ])

    donnees = {
        "lam": lam,
        "T_bz": T_bz,
        "T_bb": T_bb,
        "base_zone": base_zone,
        "service_moy": service_moy,
        "flotte": flotte,
    }

    bases = bases.assign(nb_ALS=flotte[0], nb_BLS=flotte[1])
    return donnees, zones, bases


# ==================================================
# 9. CONTRÔLES DE COHÉRENCE (VALIDATION A1)
# ==================================================

def controler(d):
    """Vérifie les dimensions et les chiffres de l'énoncé. Lève une erreur sinon."""
    lam, T_bz, T_bb = d["lam"], d["T_bz"], d["T_bb"]
    base_zone, service_moy, flotte = d["base_zone"], d["service_moy"], d["flotte"]
    bases = np.arange(NB_BASES)

    # Dimensions
    assert lam.shape == (2, 2, NB_ZONES)
    assert T_bz.shape == (2, NB_BASES, NB_ZONES)
    assert T_bb.shape == (2, NB_BASES, NB_BASES)
    assert base_zone.shape == (NB_BASES,)
    assert service_moy.shape == (NB_ZONES,)
    assert flotte.shape == (2, NB_BASES)

    # Taux régionaux (énoncé : ALS 1,7 / 1,2 ; BLS 3,2 / 2,3 appels/heure)
    sommes = lam.sum(axis=2)
    assert np.allclose(sommes, [[1.7, 1.2], [3.2, 2.3]], atol=0.05), sommes

    # Volumes : ~105 appels/jour, 35 % ALS, 70 % le jour
    par_type = lam[:, 0].sum(axis=1) * HEURES_JOUR + lam[:, 1].sum(axis=1) * HEURES_NUIT
    total = par_type.sum()
    assert abs(total - 105) < 2, total
    assert abs(par_type[0] / total - 0.35) < 0.01
    assert abs(lam[:, 0].sum() * HEURES_JOUR / total - 0.70) < 0.01

    # Alignement bases / zones : une base vers sa propre zone = 3 min le jour, 0 la nuit
    assert (T_bz[0, bases, base_zone] == 3).all()
    assert (T_bz[1, bases, base_zone] == 0).all()
    assert (np.diag(T_bb[0]) == 3).all() and (np.diag(T_bb[1]) == 0).all()

    # Temps de service et flotte
    assert np.isin(service_moy, [40, 60, 80]).all()
    assert flotte[0].sum() == FLOTTE_TOTALE["ALS"]
    assert flotte[1].sum() == FLOTTE_TOTALE["BLS"]
    assert flotte[0].min() >= MINIMUM_PAR_BASE["ALS"]
    assert flotte[1].min() >= MINIMUM_PAR_BASE["BLS"]
    assert flotte.max() <= CAPACITE_PAR_TYPE

    return {"appels_jour": total, "appels_ALS": par_type[0], "appels_BLS": par_type[1]}


def plafond_couverture(d):
    """Couverture maximale théorique : une ambulance toujours libre à la base la plus proche."""
    lam, T_bz = d["lam"], d["T_bz"]
    resultat = {}
    for k, nom, seuil in ((0, "ALS", 10), (1, "BLS", 20)):
        couvert = 0.0
        for p, heures in ((0, HEURES_JOUR), (1, HEURES_NUIT)):
            proche = T_bz[p].min(axis=0) <= seuil
            couvert += (lam[k, p] * heures)[proche].sum()
        total = lam[k, 0].sum() * HEURES_JOUR + lam[k, 1].sum() * HEURES_NUIT
        resultat[nom] = couvert / total
    return resultat


# ==================================================
# 10. SAUVEGARDE ET CHARGEMENT
# ==================================================

def sauvegarder(donnees, zones, bases, dossier=DOSSIER_SORTIE):
    dossier.mkdir(parents=True, exist_ok=True)
    np.savez(dossier / "donnees.npz", **donnees)
    zones.to_csv(dossier / "zones.csv", index=False)
    bases.to_csv(dossier / "bases.csv", index=False)


def charger(dossier=DOSSIER_SORTIE):
    """À utiliser dans la simulation : charge les tableaux sans relire l'Excel."""
    with np.load(dossier / "donnees.npz") as f:
        return {cle: f[cle] for cle in f.files}


# ==================================================
# 11. PROGRAMME PRINCIPAL
# ==================================================

if __name__ == "__main__":

    print("Lecture de", FICHIER_EXCEL.name, "...")
    donnees, zones, bases = construire_donnees_modele()

    volumes = controler(donnees)
    print("Toutes les vérifications sont réussies.\n")

    print("Dimensions")
    for cle, valeur in donnees.items():
        print(f"  {cle:<12} {valeur.shape}")

    print("\nVolumes moyens")
    print(f"  Appels par jour : {volumes['appels_jour']:.1f} "
          f"(ALS {volumes['appels_ALS']:.1f}, BLS {volumes['appels_BLS']:.1f})")
    print(f"  Appels par an   : {volumes['appels_jour'] * 365:,.0f}")

    print("\nZones par province")
    print(zones.groupby("province").size().to_string())

    print("\nFlotte initiale par base")
    print(bases.to_string(index=False))

    plafond = plafond_couverture(donnees)
    print("\nPlafond théorique de couverture (ambulance toujours libre à la base la plus proche)")
    print(f"  ALS (<= 10 min) : {plafond['ALS']:.1%}")
    print(f"  BLS (<= 20 min) : {plafond['BLS']:.1%}")

    sauvegarder(donnees, zones, bases)
    print("\nDonnées sauvegardées dans", DOSSIER_SORTIE)
