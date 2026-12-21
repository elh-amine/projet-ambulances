from src.donnees import charger


def processus_intervention(
    env,
    dispatcher,
    appel,
    ambulance,
    rng,
    service_moy=None
):
    """
    Processus d'intervention d'une ambulance :
    1. Déplacement vers la zone.
    2. Durée de mission selon la province de la zone.
    3. Fin de mission et libération de l'ambulance.
    """

    # Chargement de secours si les données ne sont pas transmises
    if service_moy is None:
        service_moy = charger()["service_moy"]

    # Déplacement vers la zone d'intervention
    temps_trajet = appel.temps_trajet
    yield env.timeout(temps_trajet)

    appel.t_arrivee_ambulance = env.now

    # Durée de mission selon la zone : loi exponentielle
    moyenne = float(service_moy[appel.zone])
    duree_mission = float(rng.exponential(moyenne))

    appel.duree_mission = duree_mission
    appel.t_fin_mission = env.now + duree_mission

    yield env.timeout(duree_mission)

    # Libération de l'ambulance
    dispatcher.liberer(ambulance)


def demarrer_intervention(
    env,
    dispatcher,
    appel,
    ambulance,
    rng,
    service_moy=None
):
    """Lance le processus d'intervention dans l'environnement SimPy."""

    return env.process(
        processus_intervention(
            env,
            dispatcher,
            appel,
            ambulance,
            rng,
            service_moy
        )
    )