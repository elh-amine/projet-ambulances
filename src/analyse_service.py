
import copy

from src.donnees import charger
from src.main import executer_simulation


def analyser_service():

    facteurs_service = [1, 1.5, 2, 3]

    print("=" * 70)
    print("A9.3 - ANALYSE DE SENSIBILITE : AUGMENTATION DU SERVICE")
    print("=" * 70)

    donnees_initiales = charger()

    for facteur in facteurs_service:

        donnees = copy.deepcopy(donnees_initiales)

        # Augmenter les durees moyennes de service
        donnees["service_moy"] = (
            donnees["service_moy"] * facteur
        )

        print("\n" + "-" * 70)
        print(f"DUREE MOYENNE DE SERVICE : x{facteur}")
        print("-" * 70)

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
    analyser_service()
