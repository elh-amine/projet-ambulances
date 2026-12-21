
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
from src.dispatcher import Dispatcher
from src.intervention import demarrer_intervention


# ==================================================
# 1. PARAMETRES DE SIMULATION
# ==================================================

GRAINE = 42

JOURS_CHAUFFE = 2
JOURS_MESURE = 90
JOURS_TOTAL = JOURS_CHAUFFE + JOURS_MESURE

DUREE = JOURS_TOTAL * MINUTES_JOUR
DEBUT_MESURE = JOURS_CHAUFFE * MINUTES_JOUR

NOMS_TYPES = {
    ALS: "ALS",
    BLS: "BLS"
}


# ==================================================
# 2. MOTEUR PRINCIPAL
# ==================================================

def executer_simulation(graine=GRAINE):

    print("=" * 55)
    print("SIMULATION DU SYSTEME D'AMBULANCES")
    print("=" * 55)

    # Donnees
    donnees = charger()
    lam = donnees["lam"]

    # Environnement SimPy
    env = simpy.Environment()

    # Generateurs aleatoires independants
    generateurs = creer_generateurs(graine)

    # Probabilites de selection des zones
    probabilites = construire_probabilites(lam)

    # Ressources : 18 bases et 57 ambulances
    ressources = Ressources()

    # Dispatcher
    dispatcher = Dispatcher(env, ressources)

    # Liste de tous les appels generes
    appels = []

    # Fonction de lancement des interventions
    def lancer_intervention(appel, ambulance):
        demarrer_intervention(
            env,
            dispatcher,
            appel,
            ambulance,
            generateurs["service"]
        )

    dispatcher.definir_lanceur(lancer_intervention)

    # Reception des appels
    def recevoir_appel(appel):
        appels.append(appel)
        dispatcher.sur_appel(appel)

    compteur = [0]

    # Generateur ALS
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

    # Generateur BLS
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

    # Execution
    print(f"\nDuree totale : {JOURS_TOTAL} jours")
    print(f"Periode de chauffe : {JOURS_CHAUFFE} jours")
    print(f"Periode de mesure : {JOURS_MESURE} jours")

    env.run(until=DUREE)

    # ==================================================
    # 3. EXTRACTION DES APPELS DE LA PERIODE MESUREE
    # ==================================================

    appels_mesures = [
        a for a in appels
        if a.t_arrivee >= DEBUT_MESURE
    ]

    print("\n" + "=" * 55)
    print("RESULTATS DE LA SIMULATION")
    print("=" * 55)

    print(f"Temps final : {env.now / MINUTES_JOUR:.2f} jours")
    print(f"Nombre total d'appels générés : {len(appels)}")
    print(f"Appels pendant les 90 jours mesurés : {len(appels_mesures)}")

    # ==================================================
    # 4. STATISTIQUES PAR TYPE
    # ==================================================

    for type_appel in (ALS, BLS):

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
            np.mean([
                a.t_affectation - a.t_arrivee
                for a in affectes
            ])
            if affectes else 0
        )

        trajet_moyen = (
            np.mean([
                a.temps_trajet
                for a in affectes
            ])
            if affectes else 0
        )

        taux_affectation = (
            100 * len(affectes) / total
            if total else 0
        )

        taux_couverture = (
            100 * len(couverts) / total
            if total else 0
        )

        taux_couverture_affectes = (
            100 * len(couverts) / len(affectes)
            if affectes else 0
        )

        print(f"\n--- {NOMS_TYPES[type_appel]} ---")
        print(f"Appels reçus : {total}")
        print(f"Appels affectés : {len(affectes)}")
        print(f"Appels non affectés à la fin : {non_affectes}")
        print(f"Taux d'affectation : {taux_affectation:.2f} %")
        print(f"Appels couverts : {len(couverts)}")
        print(f"Couverture / appels reçus : {taux_couverture:.2f} %")
        print(
            f"Couverture / appels affectés : "
            f"{taux_couverture_affectes:.2f} %"
        )
        print(f"Attente moyenne avant affectation : {attente_moyenne:.2f} min")
        print(f"Trajet moyen : {trajet_moyen:.2f} min")

    # ==================================================
    # 5. FILES D'ATTENTE
    # ==================================================

    print("\n--- FILES D'ATTENTE A LA FIN ---")

    for type_ambulance in ("ALS", "BLS"):
        print(
            f"{type_ambulance} : "
            f"{len(dispatcher.files_attente[type_ambulance])} appels"
        )

    # ==================================================
    # 6. ETAT DES RESSOURCES
    # ==================================================

    print("\n--- ETAT DES AMBULANCES ---")

    for type_ambulance in ("ALS", "BLS"):

        libres = sum(
            len(ressources.libres[type_ambulance][base.id])
            for base in ressources.bases
        )

        occupees = sum(
            1 for a in ressources.ambulances
            if a.type == type_ambulance and not a.libre
        )

        print(
            f"{type_ambulance} : "
            f"{libres} libres | {occupees} occupées"
        )

    assert dispatcher.verifier_conservation()

    print("\nConservation des 57 ambulances : OK")
    print("Simulation terminée.")

    return {
        "appels": appels,
        "appels_mesures": appels_mesures,
        "ressources": ressources,
        "dispatcher": dispatcher,
        "environnement": env
    }


# ==================================================
# 7. EXECUTION
# ==================================================

if __name__ == "__main__":
    resultats = executer_simulation()
