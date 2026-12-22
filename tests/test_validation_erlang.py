
import math

import numpy as np
import pytest

from src.main import executer_simulation


# ==================================================
# 1. FORMULES THEORIQUES ERLANG-C
# ==================================================

def erlang_c(c, a):
    """
    Probabilite qu'un appel attende dans une file M/M/c.

    c : nombre de serveurs
    a : charge offerte = lambda / mu
    """

    if c <= 0 or a < 0 or a >= c:
        raise ValueError("Le systeme doit etre stable : 0 <= a < c.")

    somme = sum(
        a**k / math.factorial(k)
        for k in range(c)
    )

    terme = (
        (a**c / math.factorial(c))
        * c / (c - a)
    )

    return terme / (somme + terme)


def attente_moyenne(c, lam, mu):
    """
    Temps moyen d'attente dans la file, en minutes
    si lam et mu sont exprimes par minute.
    """

    a = lam / mu
    probabilite_attente = erlang_c(c, a)

    return probabilite_attente / (c * mu - lam)


def probabilite_couverture(c, lam, mu, seuil):
    """
    Probabilite que l'attente soit inferieure au seuil.

    Le temps de trajet est suppose nul.
    """

    probabilite_attente = erlang_c(c, lam / mu)

    return 1 - probabilite_attente * math.exp(
        -(c * mu - lam) * seuil
    )


# ==================================================
# 2. DONNEES ARTIFICIELLES M/M/3
# ==================================================

def construire_donnees_mmc():

    return {
        # 2 appels/heure pour chaque type et periode
        "lam": np.full((2, 2, 1), 2.0),

        # Temps de trajet nul : jour et nuit
        "T_bz": np.zeros((2, 1, 1)),

        # Une seule base
        "T_bb": np.zeros((2, 1, 1)),

        "base_zone": np.array([0]),

        # Temps moyen de service : 60 minutes
        "service_moy": np.array([60.0]),

        # 3 ALS et 3 BLS dans la base unique
        "flotte": np.array([
            [3],
            [3]
        ])
    }


# ==================================================
# 3. TEST DES VALEURS THEORIQUES
# ==================================================

def test_formules_erlang():

    c = 3
    lam = 2 / 60
    mu = 1 / 60

    p_attente = erlang_c(c, lam / mu)
    attente = attente_moyenne(c, lam, mu)

    couverture_als = probabilite_couverture(
        c, lam, mu, 10
    )

    couverture_bls = probabilite_couverture(
        c, lam, mu, 20
    )

    utilisation = lam / (c * mu)

    assert p_attente == pytest.approx(0.444444, abs=1e-5)
    assert attente == pytest.approx(26.666667, abs=1e-4)

    assert couverture_als == pytest.approx(
        0.6238, abs=0.001
    )

    assert couverture_bls == pytest.approx(
        0.6816, abs=0.001
    )

    assert utilisation == pytest.approx(2 / 3)

    print("\n===== REFERENCE THEORIQUE M/M/3 =====")
    print(f"Probabilite d'attente : {100 * p_attente:.2f} %")
    print(f"Attente moyenne : {attente:.2f} min")
    print(f"Utilisation : {100 * utilisation:.2f} %")
    print(f"Couverture ALS : {100 * couverture_als:.2f} %")
    print(f"Couverture BLS : {100 * couverture_bls:.2f} %")


# ==================================================
# 4. CALCUL DE L'OCCUPATION SUR UNE PERIODE
# ==================================================

def calculer_utilisation(ressources, type_ambulance, debut, fin, env):

    temps_occupe = 0.0
    nombre_ambulances = sum(
        ambulance.type == type_ambulance
        for ambulance in ressources.ambulances
    )

    for ambulance in ressources.ambulances:

        if ambulance.type != type_ambulance:
            continue

        intervalles = list(ambulance.intervalles_occupation)

        # Prendre en compte une occupation encore en cours
        if ambulance.debut_occupation is not None:
            intervalles.append(
                (ambulance.debut_occupation, env.now)
            )

        for debut_occ, fin_occ in intervalles:

            intersection_debut = max(debut_occ, debut)
            intersection_fin = min(fin_occ, fin)

            if intersection_fin > intersection_debut:
                temps_occupe += (
                    intersection_fin - intersection_debut
                )

    capacite_totale = nombre_ambulances * (fin - debut)

    return temps_occupe / capacite_totale


# ==================================================
# 5. VALIDATION SIMULATION M/M/3
# ==================================================

def test_simulation_mmc():

    donnees = construire_donnees_mmc()

    jours_chauffe = 1
    jours_mesure = 90

    minutes_jour = 1440

    debut_mesure = jours_chauffe * minutes_jour

    # On simule 2 jours supplementaires pour laisser
    # les appels de la periode mesuree etre traites.
    jours_simules_apres_chauffe = jours_mesure + 2

    resultats = executer_simulation(
        graine=2026,
        donnees=donnees,
        jours_chauffe=jours_chauffe,
        jours_mesure=jours_simules_apres_chauffe,
        service_inclut_trajet=False,
        verbeux=False
    )

    fin_mesure = debut_mesure + jours_mesure * minutes_jour

    appels = [
        appel
        for appel in resultats["appels_mesures"]
        if debut_mesure <= appel.t_arrivee < fin_mesure
    ]

    ressources = resultats["ressources"]
    env = resultats["environnement"]

    assert len(appels) > 0

    # Tous les appels de la periode doivent avoir ete affectes.
    assert all(
        appel.t_affectation is not None
        for appel in appels
    )

    # Parametres theoriques
    c = 3
    lam = 2 / 60
    mu = 1 / 60

    p_attente_theorique = erlang_c(c, lam / mu)

    attente_theorique = attente_moyenne(
        c, lam, mu
    )

    utilisation_theorique = lam / (c * mu)

    seuils = {
        "ALS": 10,
        "BLS": 20
    }

    print("\n===== VALIDATION SIMULATION M/M/3 =====")
    print(f"Appels mesures : {len(appels)}")
    print(f"Periode mesuree : {jours_mesure} jours")

    for type_appel, nom in ((0, "ALS"), (1, "BLS")):

        selection = [
            appel
            for appel in appels
            if appel.type_appel == type_appel
        ]

        attentes = np.array([
            appel.t_affectation - appel.t_arrivee
            for appel in selection
        ])

        probabilite_attente_observee = np.mean(
            attentes > 1e-9
        )

        attente_observee = np.mean(attentes)

        couverture_observee = np.mean([
            appel.couvert
            for appel in selection
        ])

        utilisation_observee = calculer_utilisation(
            ressources,
            nom,
            debut_mesure,
            fin_mesure,
            env
        )

        couverture_theorique = probabilite_couverture(
            c,
            lam,
            mu,
            seuils[nom]
        )

        print(f"\n--- {nom} ---")
        print(f"Nombre d'appels : {len(selection)}")

        print(
            f"Probabilite d'attente : "
            f"{100 * probabilite_attente_observee:.2f} % "
            f"(theorie : {100 * p_attente_theorique:.2f} %)"
        )

        print(
            f"Attente moyenne : "
            f"{attente_observee:.2f} min "
            f"(theorie : {attente_theorique:.2f} min)"
        )

        print(
            f"Couverture : "
            f"{100 * couverture_observee:.2f} % "
            f"(theorie : {100 * couverture_theorique:.2f} %)"
        )

        print(
            f"Utilisation : "
            f"{100 * utilisation_observee:.2f} % "
            f"(theorie : {100 * utilisation_theorique:.2f} %)"
        )

        # Comparaison avec des tolerances statistiques
        assert len(selection) > 4000

        assert probabilite_attente_observee == pytest.approx(
            p_attente_theorique,
            abs=0.04
        )

        assert attente_observee == pytest.approx(
            attente_theorique,
            abs=5.0
        )

        assert couverture_observee == pytest.approx(
            couverture_theorique,
            abs=0.04
        )

        assert utilisation_observee == pytest.approx(
            utilisation_theorique,
            abs=0.04
        )

    assert resultats["dispatcher"].verifier_conservation()

    print("\nValidation M/M/3 reussie.")
