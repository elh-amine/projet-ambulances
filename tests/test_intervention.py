
import simpy
import numpy as np

from src.simulation import Appel, ALS
from src.ressources import Ressources
from src.dispatcher import Dispatcher
from src.intervention import demarrer_intervention, SERVICE_MOYEN


def test_processus_intervention():
    env = simpy.Environment()
    ressources = Ressources()
    dispatcher = Dispatcher(env, ressources)
    rng = np.random.default_rng(123)

    appel = Appel(
        id=1,
        type_appel=ALS,
        zone=0,
        t_arrivee=0
    )

    ambulance = dispatcher.sur_appel(appel)
    assert ambulance is not None

    processus = demarrer_intervention(
        env, dispatcher, appel, ambulance, rng
    )

    env.run(until=processus)

    assert hasattr(appel, "t_arrivee_ambulance")
    assert hasattr(appel, "duree_mission")
    assert hasattr(appel, "t_fin_mission")

    assert appel.t_arrivee_ambulance >= appel.temps_trajet
    assert appel.duree_mission > 0
    assert appel.t_fin_mission > appel.t_arrivee_ambulance

    assert dispatcher.verifier_conservation()



def test_moyennes_service():
    assert len(SERVICE_MOYEN) == 199
    assert set(np.unique(SERVICE_MOYEN)).issubset({40, 60, 80})

