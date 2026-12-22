
import simpy
import numpy as np

from src.donnees import charger
from src.simulation import (
    ALS,
    BLS,
    MINUTES_JOUR,
    creer_generateurs,
    construire_probabilites,
    generer_appels,
)
from src.ressources import Ressources
from src.dispatcher import Dispatcher, retour_base_origine
from src.intervention import demarrer_intervention


# ==================================================
# 1. PARAMETRES PAR DEFAUT
# ==================================================

GRAINE = 42

JOURS_CHAUFFE = 2
JOURS_MESURE = 90

NOMS_TYPES = {
    ALS: "ALS",
    BLS: "BLS"
}


# ==================================================
# 2. MESURE DU TAUX D'OCCUPATION
# ==================================================

def mesurer_occupation(ressources, debut_mesure, fin_mesure):
    """
    Calcule le taux d'occupation de chaque type
    d'ambulance sur la période de mesure.

    Les intervalles sont tronqués aux limites
    de la période.

    Les interventions encore en cours à la fin
    de la simulation sont comptabilisées.
    """

    duree_mesure = fin_mesure - debut_mesure
    resultats = {}

    for type_ambulance in ("ALS", "BLS"):

        ambulances = [
            a for a in ressources.ambulances
            if a.type == type_ambulance
        ]

        temps_occupe_total = 0.0

        for ambulance in ambulances:

            intervalles = list(ambulance.intervalles_occupation)

            # Ajouter l'intervention encore en cours
            if ambulance.debut_occupation is not None:
                intervalles.append(
                    (ambulance.debut_occupation, fin_mesure)
                )

            # Calcul du temps réellement occupé
            for debut, fin in intervalles:

                debut_effectif = max(debut, debut_mesure)
                fin_effectif = min(fin, fin_mesure)

                temps_occupe_total += max(
                    0.0,
                    fin_effectif - debut_effectif
                )

        nombre_ambulances = len(ambulances)

        capacite_totale = nombre_ambulances * duree_mesure

        taux = (
            100 * temps_occupe_total / capacite_totale
            if capacite_totale > 0 else 0.0
        )

        temps_moyen = (
            temps_occupe_total / nombre_ambulances
            if nombre_ambulances > 0 else 0.0
        )

        resultats[type_ambulance] = {
            "temps_occupe_total": temps_occupe_total,
            "taux_occupation": taux,
            "temps_moyen_par_ambulance": temps_moyen,
            "nombre_ambulances": nombre_ambulances
        }

    return resultats


# ==================================================
# 3. AFFICHAGE DES RESULTATS
# ==================================================

def afficher_resultats(resultats):
    """Affiche les résultats d'une simulation."""

    parametres = resultats["parametres"]
    statistiques = resultats["statistiques"]
    occupation = resultats["occupation"]

    print("=" * 55)
    print("SIMULATION DU SYSTEME D'AMBULANCES")
    print("=" * 55)

    print(f"\nDuree totale : {parametres['jours_total']} jours")
    print(f"Periode de chauffe : {parametres['jours_chauffe']} jours")
    print(f"Periode de mesure : {parametres['jours_mesure']} jours")

    print("\n" + "=" * 55)
    print("RESULTATS DE LA SIMULATION")
    print("=" * 55)

    print(
        f"Temps final : "
        f"{resultats['temps_final_jours']:.2f} jours"
    )

    print(
        f"Nombre total d'appels générés : "
        f"{len(resultats['appels'])}"
    )

    print(
        f"Appels pendant les {parametres['jours_mesure']} "
        f"jours mesurés : {len(resultats['appels_mesures'])}"
    )

    # Statistiques par type
    for type_ambulance in ("ALS", "BLS"):

        stats = statistiques[type_ambulance]

        print(f"\n--- {type_ambulance} ---")
        print(f"Appels reçus : {stats['total']}")
        print(f"Appels affectés : {stats['affectes']}")
        print(f"Appels non affectés à la fin : {stats['non_affectes']}")
        print(f"Taux d'affectation : {stats['taux_affectation']:.2f} %")
        print(f"Appels couverts : {stats['couverts']}")

        print(
            f"Couverture / appels reçus : "
            f"{stats['taux_couverture']:.2f} %"
        )

        print(
            f"Couverture / appels affectés : "
            f"{stats['taux_couverture_affectes']:.2f} %"
        )

        print(
            f"Attente moyenne avant affectation : "
            f"{stats['attente_moyenne']:.2f} min"
        )

        print(f"Trajet moyen : {stats['trajet_moyen']:.2f} min")

    # Files d'attente
    print("\n--- FILES D'ATTENTE A LA FIN ---")

    for type_ambulance in ("ALS", "BLS"):

        print(
            f"{type_ambulance} : "
            f"{resultats['files_attente'][type_ambulance]} appels"
        )

    # Etat des ambulances
    print("\n--- ETAT DES AMBULANCES ---")

    for type_ambulance in ("ALS", "BLS"):

        etat = resultats["etat_ambulances"][type_ambulance]

        print(
            f"{type_ambulance} : "
            f"{etat['libres']} libres | "
            f"{etat['occupees']} occupées"
        )

    # Occupation
    print(
        f"\n--- TAUX D'OCCUPATION SUR "
        f"LES {parametres['jours_mesure']} JOURS ---"
    )

    for type_ambulance in ("ALS", "BLS"):

        stats = occupation[type_ambulance]

        print(f"\n{type_ambulance} :")

        print(
            f"Nombre d'ambulances : "
            f"{stats['nombre_ambulances']}"
        )

        print(
            f"Temps total occupé : "
            f"{stats['temps_occupe_total']:.2f} min"
        )

        print(
            f"Taux d'occupation : "
            f"{stats['taux_occupation']:.2f} %"
        )

        print(
            f"Temps moyen occupé par ambulance : "
            f"{stats['temps_moyen_par_ambulance']:.2f} min"
        )

    print(
        f"\nTaux d'occupation global : "
        f"{resultats['taux_occupation_global']:.2f} %"
    )

    print(
        f"\nConservation des "
        f"{len(resultats['ressources'].ambulances)} ambulances : OK"
    )

    print("Simulation terminée.")


# ==================================================
# 4. MOTEUR PRINCIPAL PARAMETRABLE
# ==================================================

def executer_simulation(
    graine=GRAINE,
    donnees=None,
    jours_chauffe=JOURS_CHAUFFE,
    jours_mesure=JOURS_MESURE,
    politique=retour_base_origine,
    service_inclut_trajet=False,
    verbeux=True,
    trace=False
):
    """
    Exécute une simulation du système d'ambulances.

    Paramètres
    ----------
    graine : int
        Graine aléatoire.

    donnees : dict ou None
        Données du modèle. Si None, chargement du dataset initial.

    jours_chauffe : int ou float
        Durée de la période de chauffe en jours.

    jours_mesure : int ou float
        Durée de la période de mesure en jours.

    politique : fonction
        Politique de retour des ambulances.

    service_inclut_trajet : bool
        Indique si la durée de service comprend le trajet aller.

    verbeux : bool
        Affiche les résultats si True.
    """

    # ----------------------------------------------
    # Vérification des paramètres
    # ----------------------------------------------

    if jours_chauffe < 0:
        raise ValueError("La durée de chauffe doit être positive ou nulle.")

    if jours_mesure <= 0:
        raise ValueError("La durée de mesure doit être strictement positive.")

    if not isinstance(service_inclut_trajet, bool):
        raise TypeError("service_inclut_trajet doit être un booléen.")

    if donnees is None:
        donnees = charger()

    if politique is None:
        politique = retour_base_origine

    jours_total = jours_chauffe + jours_mesure

    duree = jours_total * MINUTES_JOUR
    debut_mesure = jours_chauffe * MINUTES_JOUR

    lam = donnees["lam"]

    # ----------------------------------------------
    # Environnement SimPy
    # ----------------------------------------------

    env = simpy.Environment()

    # ----------------------------------------------
    # Générateurs aléatoires indépendants
    # ----------------------------------------------

    generateurs = creer_generateurs(graine)

    # ----------------------------------------------
    # Probabilités de sélection des zones
    # ----------------------------------------------

    probabilites = construire_probabilites(lam)

    # ----------------------------------------------
    # Ressources
    # ----------------------------------------------

    ressources = Ressources(donnees=donnees)

    # ----------------------------------------------
    # Dispatcher
    # ----------------------------------------------

    dispatcher = Dispatcher(
        env,
        ressources,
        donnees,
        politique=politique,
        trace=trace
    )

    appels = []

    # ----------------------------------------------
    # Lancement des interventions
    # ----------------------------------------------

    def lancer_intervention(appel, ambulance):

        demarrer_intervention(
            env,
            dispatcher,
            appel,
            ambulance,
            generateurs["service"],
            donnees["service_moy"],
            service_inclut_trajet
        )

    dispatcher.definir_lanceur(lancer_intervention)

    # ----------------------------------------------
    # Réception des appels
    # ----------------------------------------------

    def recevoir_appel(appel):

        appels.append(appel)
        dispatcher.sur_appel(appel)

    compteur = [0]

    # ----------------------------------------------
    # Générateur ALS
    # ----------------------------------------------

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

    # ----------------------------------------------
    # Générateur BLS
    # ----------------------------------------------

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

    # ----------------------------------------------
    # Exécution de la simulation
    # ----------------------------------------------

    env.run(until=duree)

    # ----------------------------------------------
    # Calcul de l'occupation
    # ----------------------------------------------

    occupation = mesurer_occupation(
        ressources,
        debut_mesure,
        duree
    )

    # ----------------------------------------------
    # Extraction des appels mesurés
    # ----------------------------------------------

    appels_mesures = [
        a for a in appels
        if a.t_arrivee >= debut_mesure
    ]

    # ----------------------------------------------
    # Statistiques par type d'appel
    # ----------------------------------------------

    statistiques = {}

    for type_appel in (ALS, BLS):

        nom_type = NOMS_TYPES[type_appel]

        selection = [
            a for a in appels_mesures
            if a.type_appel == type_appel
        ]

        total = len(selection)

        affectes = [
            a for a in selection
            if a.t_affectation is not None
        ]

        non_affectes = total - len(affectes)

        couverts = [
            a for a in affectes
            if a.couvert
        ]

        attente_moyenne = (
            float(np.mean([
                a.t_affectation - a.t_arrivee
                for a in affectes
            ]))
            if affectes else 0.0
        )

        trajet_moyen = (
            float(np.mean([
                a.temps_trajet
                for a in affectes
            ]))
            if affectes else 0.0
        )

        taux_affectation = (
            100 * len(affectes) / total
            if total else 0.0
        )

        taux_couverture = (
            100 * len(couverts) / total
            if total else 0.0
        )

        taux_couverture_affectes = (
            100 * len(couverts) / len(affectes)
            if affectes else 0.0
        )

        statistiques[nom_type] = {
            "total": total,
            "affectes": len(affectes),
            "non_affectes": non_affectes,
            "couverts": len(couverts),
            "taux_affectation": taux_affectation,
            "taux_couverture": taux_couverture,
            "taux_couverture_affectes": taux_couverture_affectes,
            "attente_moyenne": attente_moyenne,
            "trajet_moyen": trajet_moyen
        }

    # ----------------------------------------------
    # Files d'attente finales
    # ----------------------------------------------

    files_attente = {
        type_ambulance: len(dispatcher.files_attente[type_ambulance])
        for type_ambulance in ("ALS", "BLS")
    }

    # ----------------------------------------------
    # Etat final des ambulances
    # ----------------------------------------------

    etat_ambulances = {}

    for type_ambulance in ("ALS", "BLS"):

        libres = sum(
            len(ressources.libres[type_ambulance][base.id])
            for base in ressources.bases
        )

        occupees = sum(
            1 for a in ressources.ambulances
            if a.type == type_ambulance and not a.libre
        )

        etat_ambulances[type_ambulance] = {
            "libres": libres,
            "occupees": occupees
        }

    # ----------------------------------------------
    # Taux d'occupation global
    # ----------------------------------------------

    temps_occupe_global = sum(
        occupation[t]["temps_occupe_total"]
        for t in ("ALS", "BLS")
    )

    capacite_globale = (
        len(ressources.ambulances) * (duree - debut_mesure)
    )

    taux_global = (
        100 * temps_occupe_global / capacite_globale
        if capacite_globale > 0 else 0.0
    )

    # ----------------------------------------------
    # Vérification de conservation
    # ----------------------------------------------

    assert dispatcher.verifier_conservation()

    # ----------------------------------------------
    # Résultats retournés
    # ----------------------------------------------

    resultats = {
        "appels": appels,
        "appels_mesures": appels_mesures,
        "ressources": ressources,
        "dispatcher": dispatcher,
        "environnement": env,
        "occupation": occupation,
        "statistiques": statistiques,
        "files_attente": files_attente,
        "etat_ambulances": etat_ambulances,
        "taux_occupation_global": taux_global,
        "temps_final_jours": env.now / MINUTES_JOUR,
        "parametres": {
            "graine": graine,
            "jours_chauffe": jours_chauffe,
            "jours_mesure": jours_mesure,
            "jours_total": jours_total,
            "service_inclut_trajet": service_inclut_trajet,
            "politique": politique.__name__
        }
    }

    if verbeux:
        afficher_resultats(resultats)

    return resultats


# ==================================================
# 5. EXECUTION DU PROGRAMME
# ==================================================

if __name__ == "__main__":

    resultats = executer_simulation()
