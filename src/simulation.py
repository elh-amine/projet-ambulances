
"""
Etape A2 : generation des appels d'urgence.

Unite de temps : minute.
t = 0 : minuit du premier jour.
Type : 0 = ALS, 1 = BLS.
Periode : 0 = jour, 1 = nuit.
"""

from dataclasses import dataclass

import numpy as np
import simpy
from scipy.stats import chisquare

from src.donnees import charger


# ==================================================
# 1. CONSTANTES
# ==================================================

MINUTES_JOUR = 1440

DEBUT_JOUR = 7 * 60       # 07:00 = 420 min
DEBUT_NUIT = 22 * 60      # 22:00 = 1320 min

JOUR = 0
NUIT = 1

ALS = 0
BLS = 1


@dataclass
class Appel:
    """Represente un appel d'urgence."""

    id: int
    type_appel: int
    zone: int
    t_arrivee: float

    # Affectation
    t_affectation: float | None = None
    id_base: int | None = None
    temps_trajet: float | None = None
    couvert: bool | None = None

    # Intervention
    t_arrivee_ambulance: float | None = None
    duree_mission: float | None = None
    t_fin_mission: float | None = None

# ==================================================
# 2. GESTION DU TEMPS
# ==================================================

def periode(t):
    """
    Retourne la periode correspondant au temps t.

    JOUR : de 07:00 inclus a 22:00 exclu.
    NUIT : de 22:00 inclus a 07:00 exclu.
    """

    heure_jour = t % MINUTES_JOUR

    if DEBUT_JOUR <= heure_jour < DEBUT_NUIT:
        return JOUR

    return NUIT


def prochain_changement(t):
    """
    Retourne l'instant absolu du prochain changement
    de periode : 07:00 ou 22:00.
    """

    jour_actuel = int(t // MINUTES_JOUR)
    heure_jour = t % MINUTES_JOUR

    if heure_jour < DEBUT_JOUR:
        return jour_actuel * MINUTES_JOUR + DEBUT_JOUR

    if heure_jour < DEBUT_NUIT:
        return jour_actuel * MINUTES_JOUR + DEBUT_NUIT

    return (jour_actuel + 1) * MINUTES_JOUR + DEBUT_JOUR

# ==================================================
# 3. GENERATEURS ALEATOIRES INDEPENDANTS
# ==================================================

def creer_generateurs(graine):
    """
    Cree cinq generateurs aleatoires independants
    a partir d'une seule graine.

    Ordre :
    1. Delais ALS
    2. Zones ALS
    3. Delais BLS
    4. Zones BLS
    5. Temps de service
    """

    sequence = np.random.SeedSequence(graine)
    sous_sequences = sequence.spawn(5)

    generateurs = {
        "delais_ALS": np.random.default_rng(sous_sequences[0]),
        "zones_ALS": np.random.default_rng(sous_sequences[1]),
        "delais_BLS": np.random.default_rng(sous_sequences[2]),
        "zones_BLS": np.random.default_rng(sous_sequences[3]),
        "service": np.random.default_rng(sous_sequences[4]),
    }

    return generateurs

# ==================================================
# 4. PROBABILITES DE SELECTION DES ZONES
# ==================================================

def construire_probabilites(lam):
    """
    Construit les probabilites cumulees de selection des zones.

    lam : tableau (2, 2, 199)
          [type, periode, zone]

    Retourne un tableau (2, 2, 199).
    """

    probabilites = np.zeros_like(lam, dtype=float)

    for type_appel in (ALS, BLS):
        for p in (JOUR, NUIT):

            taux = lam[type_appel, p]
            total = taux.sum()

            if total <= 0:
                raise ValueError(
                    f"Taux total nul pour type={type_appel}, periode={p}"
                )

            probabilites[type_appel, p] = np.cumsum(taux / total)

            # Evite les erreurs d'arrondi sur la derniere valeur
            probabilites[type_appel, p, -1] = 1.0

    return probabilites


def tirer_zone(probabilites_cumulees, rng):
    u = rng.random()
    zone = np.searchsorted(probabilites_cumulees, u, side="right")
    return int(min(zone, len(probabilites_cumulees) - 1))

def generer_appels(
    env,
    type_appel,
    lam,
    probabilites,
    rng_delais,
    rng_zones,
    sur_appel,
    compteur
):
    """
    Génère les appels d'un type (ALS ou BLS).
    Unité de temps : minute.
    """

    while True:

        # 1. Identifier la période actuelle
        p = periode(env.now)

        # 2. Calculer le taux total d'arrivée (appels/heure)
        taux_total = lam[type_appel, p].sum()

        if taux_total <= 0:
            changement = prochain_changement(env.now)
            yield env.timeout(changement - env.now)
            continue

        # 3. Tirer le délai selon une loi exponentielle
        delai = rng_delais.exponential(60 / taux_total)

        # 4. Vérifier le prochain changement de période
        changement = prochain_changement(env.now)

        if env.now + delai >= changement:
            yield env.timeout(changement - env.now)
            continue

        # 5. Attendre l'arrivée du prochain appel
        yield env.timeout(delai)

        # 6. Sélectionner une zone
        zone = tirer_zone(
            probabilites[type_appel, p],
            rng_zones
        )

        # 7. Créer l'appel
        compteur[0] += 1

        appel = Appel(
            id=compteur[0],
            type_appel=type_appel,
            zone=zone,
            t_arrivee=env.now
        )

        # 8. Transmettre l'appel au système
        sur_appel(appel)

def simuler_arrivees(lam, jours, graine=42):
    """
    Simule la génération des appels ALS et BLS.

    Paramètres :
        lam : taux d'arrivée par type, période et zone
        jours : durée totale de simulation en jours
        graine : graine aléatoire

    Retour :
        Liste des appels générés
    """

    # 1. Créer l'environnement SimPy
    env = simpy.Environment()

    # 2. Préparer les générateurs aléatoires
    generateurs = creer_generateurs(graine)

    # 3. Construire les probabilités cumulées des zones
    probabilites = construire_probabilites(lam)

    # 4. Créer la liste des appels
    appels = []

    # Compteur commun pour garantir des identifiants uniques
    compteur = [0]

    # Fonction de réception des appels
    def recevoir_appel(appel):
        appels.append(appel)

    # 5. Lancer le générateur ALS
    env.process(
        generer_appels(
            env,
            ALS,
            lam,
            probabilites,
            generateurs["delais_ALS"],
            generateurs["zones_ALS"],
            recevoir_appel,
            compteur
        )
    )

    # 6. Lancer le générateur BLS
    env.process(
        generer_appels(
            env,
            BLS,
            lam,
            probabilites,
            generateurs["delais_BLS"],
            generateurs["zones_BLS"],
            recevoir_appel,
            compteur
        )
    )

    # 7. Exécuter la simulation
    duree = jours * MINUTES_JOUR
    env.run(until=duree)

    return appels

# ==================================================
# 3. OBJET APPEL
# ==================================================




if __name__ == "__main__":

    # ==================================================
    # 1. TEST DE L'HORLOGE
    # ==================================================

    print("===== TEST DE L'HORLOGE =====")

    tests = [
        (419, NUIT, 420),
        (420, JOUR, 1320),
        (1319, JOUR, 1320),
        (1320, NUIT, 1860),
        (1440, NUIT, 1860),
    ]

    for t, periode_attendue, changement_attendu in tests:
        p = periode(t)
        changement = prochain_changement(t)

        assert p == periode_attendue
        assert changement == changement_attendu

        print(
            f"t={t:4} min | periode={p} | "
            f"prochain changement={changement} min | OK"
        )

    print("\nTous les tests de l'horloge sont reussis.")

    # ==================================================
    # 2. TEST DES GENERATEURS ALEATOIRES
    # ==================================================

    print("\n===== TEST DES GENERATEURS ALEATOIRES =====")

    rng1 = creer_generateurs(42)
    rng2 = creer_generateurs(42)

    for nom in rng1:
        valeurs1 = rng1[nom].random(5)
        valeurs2 = rng2[nom].random(5)

        assert np.array_equal(valeurs1, valeurs2)
        print(f"{nom} : reproductibilite OK")

    rng3 = creer_generateurs(123)

    assert not np.array_equal(
        rng1["delais_ALS"].random(5),
        rng3["delais_ALS"].random(5)
    )

    print("\nTous les tests des generateurs sont reussis.")

    # ==================================================
    # 3. TEST DES PROBABILITES DES ZONES
    # ==================================================

    print("\n===== TEST DES PROBABILITES DES ZONES =====")

    donnees = charger()
    lam = donnees["lam"]

    probabilites = construire_probabilites(lam)

    print("Dimensions :", probabilites.shape)

    for k, nom_type in ((ALS, "ALS"), (BLS, "BLS")):
        for p, nom_periode in ((JOUR, "Jour"), (NUIT, "Nuit")):

            cdf = probabilites[k, p]

            assert len(cdf) == 199
            assert np.all(np.diff(cdf) >= 0)
            assert np.isclose(cdf[-1], 1.0)

            print(
                f"{nom_type} {nom_periode} : "
                f"{np.count_nonzero(lam[k, p])} zones avec demande | OK"
            )

    generateurs = creer_generateurs(42)
    rng = generateurs["zones_ALS"]

    tirages = np.array([
        tirer_zone(probabilites[ALS, JOUR], rng)
        for _ in range(10000)
    ])

    frequences = np.bincount(tirages, minlength=199) / 10000

    probabilites_attendues = lam[ALS, JOUR] / lam[ALS, JOUR].sum()

    erreur_moyenne = np.abs(
        frequences - probabilites_attendues
    ).mean()

    print("Erreur moyenne des frequences :", round(erreur_moyenne, 4))

    assert erreur_moyenne < 0.005

    print("\nTous les tests des probabilites sont reussis.")

    # ==================================================
    # 4. TEST DE GENERATION DES APPELS
    # ==================================================

    print("\n===== TEST DE GENERATION DES APPELS =====")

    appels = simuler_arrivees(
        lam=lam,
        jours=10,
        graine=42
    )

    nb_als = sum(a.type_appel == ALS for a in appels)
    nb_bls = sum(a.type_appel == BLS for a in appels)

    print("Duree : 10 jours")
    print("Nombre total d'appels :", len(appels))
    print("Appels ALS :", nb_als)
    print("Appels BLS :", nb_bls)

    print("Premier appel :", appels[0])
    print("Dernier appel :", appels[-1])

    assert len(appels) > 0
    assert nb_als > 0
    assert nb_bls > 0

    identifiants = [a.id for a in appels]

    assert len(identifiants) == len(set(identifiants))
    assert all(0 <= a.zone < 199 for a in appels)

    print("\nGeneration des appels reussie.")

    # ==================================================
    # 5. VALIDATION STATISTIQUE SUR 90 JOURS
    # ==================================================

    print("\n===== VALIDATION STATISTIQUE SUR 90 JOURS =====")

    appels = simuler_arrivees(
        lam=lam,
        jours=92,
        graine=123
    )

    DEBUT_MESURE = 2 * MINUTES_JOUR

    appels_mesures = [
        a for a in appels
        if a.t_arrivee >= DEBUT_MESURE
    ]

    nb_als = sum(a.type_appel == ALS for a in appels_mesures)
    nb_bls = sum(a.type_appel == BLS for a in appels_mesures)

    total = len(appels_mesures)

    print("Duree mesuree : 90 jours")
    print("Total des appels :", total)
    print("ALS :", nb_als)
    print("BLS :", nb_bls)

    print("Moyenne journaliere :", round(total / 90, 2))

    print("Part ALS :", round(100 * nb_als / total, 2), "%")
    print("Part BLS :", round(100 * nb_bls / total, 2), "%")

    assert 100 <= total / 90 <= 112
    assert 33 <= 100 * nb_als / total <= 37
    assert 63 <= 100 * nb_bls / total <= 67

    print("\nValidation statistique reussie.")

    # ==================================================
    # 6. VALIDATION JOUR / NUIT
    # ==================================================

    print("\n===== VALIDATION JOUR / NUIT =====")

    nb_jour = sum(
        periode(a.t_arrivee) == JOUR
        for a in appels_mesures
    )

    nb_nuit = sum(
        periode(a.t_arrivee) == NUIT
        for a in appels_mesures
    )

    part_jour = 100 * nb_jour / total
    part_nuit = 100 * nb_nuit / total

    print("Appels de jour :", nb_jour)
    print("Appels de nuit :", nb_nuit)

    print("Part jour :", round(part_jour, 2), "%")
    print("Part nuit :", round(part_nuit, 2), "%")

    assert 68.5 <= part_jour <= 71.5
    assert 28.5 <= part_nuit <= 31.5

    print("\nValidation Jour / Nuit reussie.")

    # ==================================================
    # 7. TEST DU KHI-DEUX : DISTRIBUTION GEOGRAPHIQUE
    # ==================================================

    from scipy.stats import chisquare

    print("\n===== TEST DU KHI-DEUX : DISTRIBUTION GEOGRAPHIQUE =====")

    for k, nom_type in ((ALS, "ALS"), (BLS, "BLS")):
        for p, nom_periode in ((JOUR, "Jour"), (NUIT, "Nuit")):

            appels_selectionnes = [
                a for a in appels_mesures
                if a.type_appel == k
                and periode(a.t_arrivee) == p
            ]

            observe = np.bincount(
                [a.zone for a in appels_selectionnes],
                minlength=199
            )

            total_selection = observe.sum()

            taux = lam[k, p]
            attendu = total_selection * taux / taux.sum()

            # Regroupement des zones avec effectif attendu < 5
            masque = attendu >= 5

            observe_groupes = list(observe[masque])
            attendu_groupes = list(attendu[masque])

            observe_rares = observe[~masque].sum()
            attendu_rares = attendu[~masque].sum()

            if attendu_rares > 0:
                observe_groupes.append(observe_rares)
                attendu_groupes.append(attendu_rares)

            resultat = chisquare(
                f_obs=observe_groupes,
                f_exp=attendu_groupes
            )

            print(
                f"{nom_type} {nom_periode} : "
                f"Chi2 = {resultat.statistic:.2f} | "
                f"p-value = {resultat.pvalue:.4f}"
            )

            if resultat.pvalue <= 0.01:
                print("ATTENTION : resultat a examiner.")
            else:
                print("Distribution compatible avec le modele.")

    # ==================================================
    # 8. CONTROLE INDEPENDANT BLS NUIT
    # ==================================================

    print("\n===== CONTROLE SUPPLEMENTAIRE BLS NUIT =====")

    appels_2 = simuler_arrivees(
        lam=lam,
        jours=92,
        graine=456
    )

    appels_2_mesures = [
        a for a in appels_2
        if a.t_arrivee >= 2 * MINUTES_JOUR
    ]

    selection = [
        a for a in appels_2_mesures
        if a.type_appel == BLS
        and periode(a.t_arrivee) == NUIT
    ]

    observe = np.bincount(
        [a.zone for a in selection],
        minlength=199
    )

    taux = lam[BLS, NUIT]
    attendu = len(selection) * taux / taux.sum()

    masque = attendu >= 5

    observe_groupes = list(observe[masque])
    attendu_groupes = list(attendu[masque])

    observe_rares = observe[~masque].sum()
    attendu_rares = attendu[~masque].sum()

    if attendu_rares > 0:
        observe_groupes.append(observe_rares)
        attendu_groupes.append(attendu_rares)

    resultat = chisquare(
        f_obs=observe_groupes,
        f_exp=attendu_groupes
    )

    print("Nombre d'appels BLS nuit :", len(selection))
    print("Chi2 :", round(resultat.statistic, 2))
    print("p-value :", round(resultat.pvalue, 4))

    if resultat.pvalue > 0.01:
        print("Deuxieme simulation : resultat compatible.")
    else:
        print("Deuxieme simulation : resultat encore a examiner.")

        # ==================================================
    # 9. CONTROLE DES DELAIS ENTRE APPELS
    # ==================================================

    print("\n===== CONTROLE DES DELAIS ENTRE APPELS =====")

    for k, nom_type in ((ALS, "ALS"), (BLS, "BLS")):
        for p, nom_periode in ((JOUR, "Jour"), (NUIT, "Nuit")):

            appels_type = sorted(
                [a for a in appels_mesures if a.type_appel == k],
                key=lambda a: a.t_arrivee
            )

            intervalles = []
            moyennes_conditionnelles = []

            taux_min = lam[k, p].sum() / 60

            for precedent, suivant in zip(
                appels_type[:-1], appels_type[1:]
            ):

                changement = prochain_changement(
                    precedent.t_arrivee
                )

                meme_periode = (
                    periode(precedent.t_arrivee) == p
                    and periode(suivant.t_arrivee) == p
                )

                avant_changement = suivant.t_arrivee < changement

                if meme_periode and avant_changement:

                    intervalle = (
                        suivant.t_arrivee - precedent.t_arrivee
                    )

                    reste = changement - precedent.t_arrivee
                    x = taux_min * reste

                    if x < 1e-4:
                        moyenne_conditionnelle = reste / 2
                    else:
                        moyenne_conditionnelle = (
                            1 / taux_min
                            - reste / np.expm1(x)
                        )

                    intervalles.append(intervalle)
                    moyennes_conditionnelles.append(
                        moyenne_conditionnelle
                    )

            intervalles = np.array(intervalles)
            moyennes_conditionnelles = np.array(
                moyennes_conditionnelles
            )

            moyenne_observee = np.mean(intervalles)
            moyenne_theorique = np.mean(
                moyennes_conditionnelles
            )

            erreur = (
                abs(moyenne_observee - moyenne_theorique)
                / moyenne_theorique * 100
            )

            print(
                f"{nom_type} {nom_periode} : "
                f"{len(intervalles)} intervalles | "
                f"Observee = {moyenne_observee:.2f} min | "
                f"Theorique corrigee = {moyenne_theorique:.2f} min | "
                f"Erreur = {erreur:.2f} %"
            )

            assert len(intervalles) > 100
            assert erreur < 10

    print("\nControle des delais reussi.")
        # ==================================================
    # 10. CONTROLE DU PROFIL HORAIRE
    # ==================================================

    print("\n===== CONTROLE DU PROFIL HORAIRE =====")

    nombres_horaires = np.zeros(24)

    for appel in appels_mesures:
        heure = int((appel.t_arrivee % MINUTES_JOUR) // 60)
        nombres_horaires[heure] += 1

    jours_mesures = 90
    moyennes_horaires = nombres_horaires / jours_mesures

    for heure in range(24):
        print(
            f"{heure:02d}h - {moyennes_horaires[heure]:.2f} "
            f"appels/heure"
        )

    moyenne_jour = np.mean(moyennes_horaires[7:22])
    moyenne_nuit = np.mean(
        np.concatenate((
            moyennes_horaires[22:24],
            moyennes_horaires[0:7]
        ))
    )

    theorie_jour = lam[:, JOUR, :].sum()
    theorie_nuit = lam[:, NUIT, :].sum()

    print("\nMoyenne jour observée :", round(moyenne_jour, 2))
    print("Moyenne jour théorique :", round(theorie_jour, 2))

    print("Moyenne nuit observée :", round(moyenne_nuit, 2))
    print("Moyenne nuit théorique :", round(theorie_nuit, 2))

    assert abs(moyenne_jour - theorie_jour) / theorie_jour < 0.05
    assert abs(moyenne_nuit - theorie_nuit) / theorie_nuit < 0.05

    print("\nControle du profil horaire reussi.")
    print("\n===== FIN DES TESTS A2 =====")