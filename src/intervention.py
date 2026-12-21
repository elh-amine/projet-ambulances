
import numpy as np

from src.donnees import charger


DONNEES = charger()
SERVICE_MOYEN = DONNEES["service_moy"]


def processus_intervention(env, dispatcher, appel, ambulance, rng):
    """
    Processus d'intervention d'une ambulance :
    1. Déplacement vers la zone.
    2. Durée de mission selon la province de la zone.
    3. Fin de mission et transmission à A6.
    """

    # Déplacement vers la zone d'intervention
    temps_trajet = appel.temps_trajet
    yield env.timeout(temps_trajet)

    appel.t_arrivee_ambulance = env.now

    # Durée de mission : loi exponentielle de moyenne 40, 60 ou 80 min
    moyenne = float(SERVICE_MOYEN[appel.zone])
    duree_mission = float(rng.exponential(moyenne))

    appel.duree_mission = duree_mission
    appel.t_fin_mission = env.now + duree_mission

    yield env.timeout(duree_mission)

    # A6 prendra en charge le retour et la libération de l'ambulance.
    dispatcher.liberer(ambulance)


def demarrer_intervention(env, dispatcher, appel, ambulance, rng):
    """Lance le processus d'intervention dans l'environnement SimPy."""
    return env.process(
        processus_intervention(env, dispatcher, appel, ambulance, rng)
    )
