
import simpy
import pytest

from src.simulation import Appel, ALS, BLS
from src.ressources import Ressources
from src.dispatcher import Dispatcher


@pytest.fixture
def systeme():
    env = simpy.Environment()
    ressources = Ressources()
    dispatcher = Dispatcher(env, ressources)
    return env, ressources, dispatcher


def creer_appel(identifiant, type_appel, zone, arrivee=0):
    return Appel(
        id=identifiant,
        type_appel=type_appel,
        zone=zone,
        t_arrivee=arrivee
    )


def test_initialisation(systeme):
    _, ressources, dispatcher = systeme

    assert len(ressources.ambulances) == 57
    assert dispatcher.verifier_conservation()


def test_base_la_plus_proche(systeme):
    _, _, dispatcher = systeme

    appel = creer_appel(1, ALS, 0)
    base = dispatcher.base_la_plus_proche(appel)

    assert base is not None
    assert dispatcher.ressources.nb_libres["ALS"][base] > 0


def test_affectation_ambulance(systeme):
    _, ressources, dispatcher = systeme

    appel = creer_appel(1, ALS, 0)
    ambulance = dispatcher.sur_appel(appel)

    assert ambulance is not None
    assert ambulance.type == "ALS"
    assert ambulance.libre is False
    assert appel.id_base == ambulance.base_actuelle
    assert appel.temps_trajet >= 0
    assert dispatcher.verifier_conservation()


def test_type_correct(systeme):
    _, _, dispatcher = systeme

    appel = creer_appel(1, BLS, 0)
    ambulance = dispatcher.sur_appel(appel)

    assert ambulance is not None
    assert ambulance.type == "BLS"


def test_file_attente(systeme):
    _, ressources, dispatcher = systeme

    # On rend temporairement toutes les ALS indisponibles.
    for ambulance in ressources.ambulances:
        if ambulance.type == "ALS":
            ambulance.libre = False

    for base in ressources.bases:
        ressources.libres["ALS"][base.id].clear()
        ressources.nb_libres["ALS"][base.id] = 0

    appel = creer_appel(1, ALS, 0)
    resultat = dispatcher.sur_appel(appel)

    assert resultat is None
    assert len(dispatcher.files_attente["ALS"]) == 1
    assert dispatcher.files_attente["ALS"][0].id == 1

def test_fifo_et_reaffectation(systeme):
    _, ressources, dispatcher = systeme

    # Rendre toutes les ALS indisponibles
    for ambulance in ressources.ambulances:
        if ambulance.type == "ALS":
            ambulance.libre = False
            ambulance.debut_occupation = 0

    for base in ressources.bases:
        ressources.libres["ALS"][base.id].clear()
        ressources.nb_libres["ALS"][base.id] = 0

    # Trois appels ALS arrivent dans cet ordre
    appels = [
        creer_appel(101, ALS, 0),
        creer_appel(102, ALS, 1),
        creer_appel(103, ALS, 2)
    ]

    for appel in appels:
        assert dispatcher.sur_appel(appel) is None

    assert len(dispatcher.files_attente["ALS"]) == 3

    # On libère une ambulance : elle prend le premier appel
    ambulance = next(
        a for a in ressources.ambulances
        if a.type == "ALS" and a.base_origine == 0
    )

    dispatcher.liberer(ambulance)
    assert dispatcher.affectations[-1][0].id == 101

    # On la libère à nouveau : elle prend le deuxième appel
    dispatcher.liberer(ambulance)
    assert dispatcher.affectations[-1][0].id == 102

    assert len(dispatcher.files_attente["ALS"]) == 1
    assert dispatcher.files_attente["ALS"][0].id == 103

    assert dispatcher.verifier_conservation()


# ==================================================
# TESTS RENFORCES : BASE LA PLUS PROCHE ET PERIODE (A8)
# ==================================================

import numpy as np

from src.simulation import periode, JOUR, NUIT


def test_base_la_plus_proche_est_le_minimum(systeme):
    env, _, dispatcher = systeme

    # t = 0 correspond a minuit : periode de nuit
    p = periode(env.now)
    assert p == NUIT

    # Toutes les bases ont au moins une ALS libre au depart :
    # la base choisie doit etre le minimum de la matrice, pour chaque zone.
    for zone in range(199):
        appel = creer_appel(zone + 1, ALS, zone)
        attendu = int(np.argmin(dispatcher.T_bz[p, :, zone]))
        assert dispatcher.base_la_plus_proche(appel) == attendu


def test_base_la_plus_proche_vide_ignoree(systeme):
    env, ressources, dispatcher = systeme

    zone = 0
    p = periode(env.now)
    temps = dispatcher.T_bz[p, :, zone].copy()
    plus_proche = int(np.argmin(temps))

    # On vide la base la plus proche : la suivante doit etre choisie
    ressources.libres["ALS"][plus_proche].clear()
    ressources.nb_libres["ALS"][plus_proche] = 0
    temps[plus_proche] = np.inf

    appel = creer_appel(1, ALS, zone)
    assert dispatcher.base_la_plus_proche(appel) == int(np.argmin(temps))


def test_trajet_lu_dans_la_matrice_de_la_periode(systeme):
    env, _, dispatcher = systeme
    zone = 50

    # Appel de nuit (t = 0)
    appel_nuit = creer_appel(1, BLS, zone, arrivee=env.now)
    dispatcher.sur_appel(appel_nuit)
    assert appel_nuit.temps_trajet == dispatcher.T_bz[NUIT, appel_nuit.id_base, zone]

    # Appel de jour (8 h)
    env.run(until=8 * 60)
    assert periode(env.now) == JOUR

    appel_jour = creer_appel(2, BLS, zone, arrivee=env.now)
    dispatcher.sur_appel(appel_jour)
    assert appel_jour.temps_trajet == dispatcher.T_bz[JOUR, appel_jour.id_base, zone]
