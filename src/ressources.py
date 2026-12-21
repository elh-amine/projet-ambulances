
from dataclasses import dataclass, field

from src.donnees import charger


ALS = "ALS"
BLS = "BLS"
TYPES = (ALS, BLS)


@dataclass
class Ambulance:
    id: str
    type: str
    base_origine: int
    base_actuelle: int
    libre: bool = True
    temps_occupe: float = 0.0
    debut_occupation: float | None = None


@dataclass
class Base:
    id: int
    zone: int
    ambulances: list = field(default_factory=list)


class Ressources:
    def __init__(self):
        donnees = charger()

        flotte = donnees["flotte"]
        base_zone = donnees["base_zone"]

        self.bases = [
            Base(id=i, zone=int(base_zone[i]))
            for i in range(len(base_zone))
        ]

        self.ambulances = []

        # Ambulances disponibles, classées par type et par base
        self.libres = {
            ALS: [[] for _ in self.bases],
            BLS: [[] for _ in self.bases]
        }

        for type_index, type_ambulance in enumerate(TYPES):
            for base in self.bases:
                nombre = int(flotte[type_index, base.id])

                for numero in range(nombre):
                    ambulance = Ambulance(
                        id=f"{type_ambulance}_{base.id}_{numero + 1}",
                        type=type_ambulance,
                        base_origine=base.id,
                        base_actuelle=base.id
                    )

                    self.ambulances.append(ambulance)
                    self.libres[type_ambulance][base.id].append(ambulance)
                    base.ambulances.append(ambulance)

        self.nb_libres = {
            type_ambulance: [
                len(self.libres[type_ambulance][i])
                for i in range(len(self.bases))
            ]
            for type_ambulance in TYPES
        }

    def verifier(self):
        total = len(self.ambulances)
        total_als = sum(a.type == ALS for a in self.ambulances)
        total_bls = sum(a.type == BLS for a in self.ambulances)

        assert total == 57, f"Flotte totale incorrecte : {total}"
        assert total_als == 19, f"Nombre ALS incorrect : {total_als}"
        assert total_bls == 38, f"Nombre BLS incorrect : {total_bls}"

        for type_ambulance in TYPES:
            for base in self.bases:
                nombre = len(self.libres[type_ambulance][base.id])
                assert nombre == self.nb_libres[type_ambulance][base.id]

        return True


if __name__ == "__main__":
    ressources = Ressources()
    ressources.verifier()

    print("===== INITIALISATION DES RESSOURCES =====")
    print(f"Nombre de bases : {len(ressources.bases)}")
    print(f"Nombre total d'ambulances : {len(ressources.ambulances)}")
    print(f"Ambulances ALS : {sum(a.type == ALS for a in ressources.ambulances)}")
    print(f"Ambulances BLS : {sum(a.type == BLS for a in ressources.ambulances)}")
    print("Toutes les ambulances sont initialement libres.")

    print("\nRépartition par base :")
    for base in ressources.bases:
        als = len(ressources.libres[ALS][base.id])
        bls = len(ressources.libres[BLS][base.id])
        print(f"Base {base.id:02d} (zone {base.zone:03d}) : ALS={als}, BLS={bls}")

    print("\nValidation A3 réussie.")
