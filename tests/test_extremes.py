"""
Étape A8 : cas extrêmes.

1. Flotte très grande : il y a toujours une ambulance libre dans chaque base.
   Chaque appel est donc servi sans attente, depuis la base la plus proche,
   et la couverture tend vers le plafond théorique (donnees.plafond_couverture).
2. Une seule ambulance de chaque type : la charge dépasse 1, la file
   s'allonge et l'attente moyenne augmente avec la durée simulée.
"""

import copy

import numpy as np
import pytest

from src.donnees import charger, plafond_couverture
from src.main import executer_simulation
from src.simulation import ALS, BLS, periode


@pytest.fixture(scope="module")
def donnees():
    return charger()


def test_grande_flotte_attente_nulle_et_base_la_plus_proche(donnees):
    d = copy.deepcopy(donnees)
    d["flotte"] = np.full((2, 18), 50)          # contrainte de capacité levée volontairement

    resultats = executer_simulation(
        graine=11, donnees=d, jours_chauffe=2, jours_mesure=90, verbeux=False
    )
    appels = resultats["appels_mesures"]
    T_bz = d["T_bz"]

    # Chaque appel : aucune attente, trajet minimal possible
    for appel in appels:
        assert appel.t_affectation == pytest.approx(appel.t_arrivee)
        p = periode(appel.t_affectation)
        assert appel.temps_trajet == T_bz[p, :, appel.zone].min()

    # Couverture proche du plafond théorique (41,0 % ALS ; 65,8 % BLS)
    plafond = plafond_couverture(d)
    for k, nom in ((ALS, "ALS"), (BLS, "BLS")):
        selection = [a for a in appels if a.type_appel == k]
        couverture = np.mean([a.couvert is True for a in selection])
        assert couverture == pytest.approx(plafond[nom], abs=0.03)


def test_une_seule_ambulance_file_qui_s_allonge(donnees):
    d = copy.deepcopy(donnees)
    flotte = np.zeros((2, 18), dtype=int)
    flotte[:, 0] = 1                             # 1 ALS et 1 BLS, à Agdal
    d["flotte"] = flotte

    attentes = []
    for jours in (5, 20):
        resultats = executer_simulation(
            graine=11, donnees=d, jours_chauffe=0, jours_mesure=jours, verbeux=False
        )
        stats = resultats["statistiques"]["ALS"]
        attentes.append(stats["attente_moyenne"])

        # Beaucoup d'appels restent en file à la fin
        assert resultats["files_attente"]["ALS"] > 0
        assert stats["non_affectes"] > 0

    # Même graine, horizon 4 fois plus long : l'attente moyenne augmente
    assert attentes[1] > attentes[0]
