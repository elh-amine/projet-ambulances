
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
# 3. MOTEUR PRINCIPAL
# ==================================================

def executer_simulation(graine=GRAINE):

    print("=" * 55)
    print("SIMULATION DU SYSTEME D'AMBULANCES")
    print("=" * 55)

    # ----------------------------------------------
    # Chargement des données
    # ----------------------------------------------

    donnees = charger()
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
    # Ressources : bases et ambulances
    # ----------------------------------------------

    ressources = Ressources(donnees=donnees)

    # ----------------------------------------------
    # Dispatcher
    # ----------------------------------------------

    dispatcher = Dispatcher(env, ressources, donnees)

    # Liste de tous les appels générés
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
            donnees["service_moy"]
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

    # ==================================================
    # 4. EXECUTION DE LA SIMULATION
    # ==================================================

    print(f"\nDuree totale : {JOURS_TOTAL} jours")
    print(f"Periode de chauffe : {JOURS_CHAUFFE} jours")
    print(f"Periode de mesure : {JOURS_MESURE} jours")

    env.run(until=DUREE)

    # Calcul du taux d'occupation
    occupation = mesurer_occupation(
        ressources,
        DEBUT_MESURE,
        DUREE
    )

    # ==================================================
    # 5. EXTRACTION DES APPELS DE LA PERIODE MESUREE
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
    print(
        f"Appels pendant les {JOURS_MESURE} jours mesurés : "
        f"{len(appels_mesures)}"
    )

    # ==================================================
    # 6. STATISTIQUES PAR TYPE D'APPEL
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
            if affectes else 0.0
        )

        trajet_moyen = (
            np.mean([
                a.temps_trajet
                for a in affectes
            ])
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
        print(
            f"Attente moyenne avant affectation : "
            f"{attente_moyenne:.2f} min"
        )
        print(f"Trajet moyen : {trajet_moyen:.2f} min")

    # ==================================================
    # 7. FILES D'ATTENTE
    # ==================================================

    print("\n--- FILES D'ATTENTE A LA FIN ---")

    for type_ambulance in ("ALS", "BLS"):

        print(
            f"{type_ambulance} : "
            f"{len(dispatcher.files_attente[type_ambulance])} appels"
        )

    # ==================================================
    # 8. ETAT DES AMBULANCES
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

    # ==================================================
    # 9. TAUX D'OCCUPATION
    # ==================================================

    print(
        f"\n--- TAUX D'OCCUPATION SUR "
        f"LES {JOURS_MESURE} JOURS ---"
    )

    for type_ambulance in ("ALS", "BLS"):

        resultat = occupation[type_ambulance]

        print(f"\n{type_ambulance} :")

        print(
            f"Nombre d'ambulances : "
            f"{resultat['nombre_ambulances']}"
        )

        print(
            f"Temps total occupé : "
            f"{resultat['temps_occupe_total']:.2f} min"
        )

        print(
            f"Taux d'occupation : "
            f"{resultat['taux_occupation']:.2f} %"
        )

        print(
            f"Temps moyen occupé par ambulance : "
            f"{resultat['temps_moyen_par_ambulance']:.2f} min"
        )

    # Taux d'occupation global
    temps_occupe_global = sum(
        occupation[t]["temps_occupe_total"]
        for t in ("ALS", "BLS")
    )

    capacite_globale = (
        len(ressources.ambulances) * (DUREE - DEBUT_MESURE)
    )

    taux_global = (
        100 * temps_occupe_global / capacite_globale
        if capacite_globale > 0 else 0.0
    )

    print(f"\nTaux d'occupation global : {taux_global:.2f} %")

    # ==================================================
    # 10. VERIFICATION DE CONSERVATION
    # ==================================================

    assert dispatcher.verifier_conservation()

    print(
        f"\nConservation des {len(ressources.ambulances)} "
        f"ambulances : OK"
    )

    print("Simulation terminée.")

    # ==================================================
    # 11. RESULTATS RETOURNES
    # ==================================================

    return {
        "appels": appels,
        "appels_mesures": appels_mesures,
        "ressources": ressources,
        "dispatcher": dispatcher,
        "environnement": env,
        "occupation": occupation
    }


# ==================================================
# 12. EXECUTION DU PROGRAMME
# ==================================================

if __name__ == "__main__":

    resultats = executer_simulation()
