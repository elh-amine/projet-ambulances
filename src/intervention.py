
from src.donnees import charger


def processus_intervention(
    env,
    dispatcher,
    appel,
    ambulance,
    rng,
    service_moy=None,
    service_inclut_trajet=False
):
    """
    Processus d'intervention d'une ambulance.

    service_inclut_trajet=False :
        Trajet aller + durée exponentielle de service.

    service_inclut_trajet=True :
        Durée exponentielle considérée comme durée totale
        de mission, trajet compris.
    """

    if service_moy is None:
        service_moy = charger()["service_moy"]

    temps_trajet = float(appel.temps_trajet)

    

    # Déplacement vers la zone d'intervention
    yield env.timeout(temps_trajet)

    appel.t_arrivee_ambulance = env.now

    dispatcher.tracer("arrivee_sur_place", appel, ambulance, appel.id_base)
    # Tirage de la durée exponentielle
    moyenne = float(service_moy[appel.zone])

    duree_tiree = float(rng.exponential(moyenne))
    # Variante 1 : le service ne comprend pas le trajet
    if not service_inclut_trajet:

        duree_mission = duree_tiree

    # Variante 2 : la durée totale comprend le trajet
    else:

        duree_mission = max(
            0.0,
            duree_tiree - temps_trajet
        )

    appel.duree_mission = duree_mission
    appel.t_fin_mission = env.now + duree_mission

    yield env.timeout(duree_mission)

    # Libération de l'ambulance
    dispatcher.tracer("fin_mission", appel, ambulance, ambulance.base_actuelle)

    dispatcher.liberer(ambulance)


def demarrer_intervention(
    env,
    dispatcher,
    appel,
    ambulance,
    rng,
    service_moy=None,
    service_inclut_trajet=False
):
    """Lance le processus d'intervention dans SimPy."""

    return env.process(
        processus_intervention(
            env,
            dispatcher,
            appel,
            ambulance,
            rng,
            service_moy,
            service_inclut_trajet
        )
    )
