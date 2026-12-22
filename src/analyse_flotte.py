
import copy
import numpy as np

from src.donnees import charger
from src.main import executer_simulation


def repartir_flotte_proportionnellement(flotte_initiale, facteur):

    nouvelle_flotte = np.zeros_like(flotte_initiale)

    for i in range(flotte_initiale.shape[0]):

        effectif_initial = int(flotte_initiale[i].sum())
        effectif_cible = int(round(effectif_initial * facteur))

        proportions = flotte_initiale[i] / effectif_initial

        effectifs = proportions * effectif_cible

        nouvelle_flotte[i] = np.floor(effectifs).astype(int)

        reste = effectif_cible - int(nouvelle_flotte[i].sum())

        # Distribuer les ambulances restantes aux bases
        # ayant les plus grandes parties décimales
        indices = np.argsort(-(effectifs - np.floor(effectifs)))

        for j in indices[:reste]:
            nouvelle_flotte[i, j] += 1

    return nouvelle_flotte


def analyser_flotte():

    facteur_demande = 6
    facteurs_flotte = [1, 1.5, 2, 3]

    print("=" * 70)
    print("A9.2 - ANALYSE DE SENSIBILITE : AUGMENTATION DE LA FLOTTE")
    print("=" * 70)

    donnees_initiales = charger()

    for facteur_flotte in facteurs_flotte:

        donnees = copy.deepcopy(donnees_initiales)

        donnees["lam"] = donnees["lam"] * facteur_demande

        donnees["flotte"] = repartir_flotte_proportionnellement(
            donnees_initiales["flotte"],
            facteur_flotte
        )

        nombre_als = int(donnees["flotte"][0].sum())
        nombre_bls = int(donnees["flotte"][1].sum())
        nombre_total = nombre_als + nombre_bls

        print("\n" + "-" * 70)
        print(f"DEMANDE : x{facteur_demande}")
        print(f"FLOTTE : x{facteur_flotte}")
        print("-" * 70)

        print(f"Ambulances ALS : {nombre_als}")
        print(f"Ambulances BLS : {nombre_bls}")
        print(f"Flotte totale  : {nombre_total}")

        resultats = executer_simulation(
            graine=2026,
            donnees=donnees,
            jours_chauffe=2,
            jours_mesure=30,
            verbeux=False
        )

        statistiques = resultats["statistiques"]

        print(
            f"\nOccupation globale : "
            f"{resultats['taux_occupation_global']:.2f} %"
        )

        for type_ambulance in ["ALS", "BLS"]:

            stats = statistiques[type_ambulance]

            print(f"\n{type_ambulance} :")
            print(f"  Appels reçus       : {stats['total']}")
            print(f"  Appels affectés    : {stats['affectes']}")
            print(f"  Appels non affectés: {stats['non_affectes']}")
            print(f"  Taux d'affectation : {stats['taux_affectation']:.2f} %")
            print(f"  Attente moyenne    : {stats['attente_moyenne']:.2f} min")
            print(f"  Trajet moyen       : {stats['trajet_moyen']:.2f} min")
            print(f"  Taux de couverture : {stats['taux_couverture']:.2f} %")


if __name__ == "__main__":
    analyser_flotte()
