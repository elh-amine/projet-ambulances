
import copy

from src.donnees import charger
from src.main import executer_simulation


def analyser_demande():
    facteurs = [1, 2, 4, 6, 8]

    print("=" * 65)
    print("A9.1 - ANALYSE DE SENSIBILITE : AUGMENTATION DE LA DEMANDE")
    print("=" * 65)

    donnees_initiales = charger()

    for facteur in facteurs:

        # Copier les donnees pour ne pas modifier le jeu original
        donnees = copy.deepcopy(donnees_initiales)

        # Augmenter les taux d'arrivee
        donnees["lam"] = donnees["lam"] * facteur

        print("\n" + "-" * 65)
        print(f"SCENARIO : DEMANDE MULTIPLIEE PAR {facteur}")
        print("-" * 65)

        resultats = executer_simulation(
            graine=2026,
            donnees=donnees,
            jours_chauffe=2,
            jours_mesure=30,
            verbeux=False
        )

        statistiques = resultats["statistiques"]

        print(
            f"Taux d'occupation global : "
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
    analyser_demande()
