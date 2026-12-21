
import numpy as np
import pytest

from src.donnees import charger
from src.simulation import (
    ALS,
    BLS,
    JOUR,
    NUIT,
    MINUTES_JOUR,
    periode,
    prochain_changement,
    creer_generateurs,
    construire_probabilites,
    tirer_zone,
    simuler_arrivees,
)


# ==================================================
# 1. TEST DE L'HORLOGE
# ==================================================

def test_horloge():

    tests = [
        (419, NUIT, 420),
        (420, JOUR, 1320),
        (1319, JOUR, 1320),
        (1320, NUIT, 1860),
        (1440, NUIT, 1860),
    ]

    for t, periode_attendue, changement_attendu in tests:
        assert periode(t) == periode_attendue
        assert prochain_changement(t) == changement_attendu


# ==================================================
# 2. TEST DES GENERATEURS ALEATOIRES
# ==================================================

def test_reproductibilite_generateurs():

    rng1 = creer_generateurs(42)
    rng2 = creer_generateurs(42)

    for nom in rng1:
        valeurs1 = rng1[nom].random(5)
        valeurs2 = rng2[nom].random(5)

        assert np.array_equal(valeurs1, valeurs2)


def test_graines_differentes():

    rng1 = creer_generateurs(42)
    rng2 = creer_generateurs(123)

    valeurs1 = rng1["delais_ALS"].random(10)
    valeurs2 = rng2["delais_ALS"].random(10)

    assert not np.array_equal(valeurs1, valeurs2)


# ==================================================
# 3. TEST DES PROBABILITES GEOGRAPHIQUES
# ==================================================

def test_probabilites_zones():

    donnees = charger()
    lam = donnees["lam"]

    probabilites = construire_probabilites(lam)

    assert probabilites.shape == (2, 2, 199)

    for k in (ALS, BLS):
        for p in (JOUR, NUIT):

            cdf = probabilites[k, p]

            assert len(cdf) == 199
            assert np.all(np.diff(cdf) >= 0)
            assert np.isclose(cdf[-1], 1.0)

            assert np.all(lam[k, p] > 0)


def test_tirage_zone():

    donnees = charger()
    probabilites = construire_probabilites(donnees["lam"])

    rng = np.random.default_rng(42)

    for _ in range(1000):
        zone = tirer_zone(probabilites[ALS, JOUR], rng)

        assert isinstance(zone, int)
        assert 0 <= zone < 199


# ==================================================
# 4. TEST DE GENERATION DES APPELS
# ==================================================

def test_generation_appels():

    donnees = charger()

    appels = simuler_arrivees(
        lam=donnees["lam"],
        jours=10,
        graine=42
    )

    assert len(appels) > 0

    assert any(a.type_appel == ALS for a in appels)
    assert any(a.type_appel == BLS for a in appels)

    identifiants = [a.id for a in appels]

    assert len(identifiants) == len(set(identifiants))

    assert all(0 <= a.zone < 199 for a in appels)

    assert all(a.t_arrivee >= 0 for a in appels)


# ==================================================
# 5. SIMULATION DE REFERENCE POUR LES TESTS
# ==================================================

@pytest.fixture(scope="module")
def simulation_90_jours():

    donnees = charger()

    appels = simuler_arrivees(
        lam=donnees["lam"],
        jours=92,
        graine=123
    )

    debut_mesure = 2 * MINUTES_JOUR

    appels_mesures = [
        a for a in appels
        if a.t_arrivee >= debut_mesure
    ]

    return appels_mesures


# ==================================================
# 6. TEST DES VOLUMES D'APPELS
# ==================================================

def test_volumes_appels(simulation_90_jours):

    appels = simulation_90_jours

    nb_als = sum(a.type_appel == ALS for a in appels)
    nb_bls = sum(a.type_appel == BLS for a in appels)

    total = len(appels)

    moyenne_journaliere = total / 90

    part_als = 100 * nb_als / total
    part_bls = 100 * nb_bls / total

    assert 100 <= moyenne_journaliere <= 112

    assert 33 <= part_als <= 37
    assert 63 <= part_bls <= 67


# ==================================================
# 7. TEST DE LA REPARTITION JOUR / NUIT
# ==================================================

def test_repartition_jour_nuit(simulation_90_jours):

    appels = simulation_90_jours

    nb_jour = sum(
        periode(a.t_arrivee) == JOUR
        for a in appels
    )

    nb_nuit = sum(
        periode(a.t_arrivee) == NUIT
        for a in appels
    )

    total = len(appels)

    part_jour = 100 * nb_jour / total
    part_nuit = 100 * nb_nuit / total

    assert 68.5 <= part_jour <= 71.5
    assert 28.5 <= part_nuit <= 31.5
