
import os
import io
from contextlib import redirect_stdout

import numpy as np
import pandas as pd
from scipy.stats import t

from src.main import executer_simulation
from src.simulation import ALS, BLS


N_REPLICATIONS = 30
GRAINE_DEPART = 1000
JOURS_MESURE = 90

NOMS_TYPES = {
    ALS: "ALS",
    BLS: "BLS"
}


def calculer_indicateurs(appels, type_appel):
    selection = [
        a for a in appels
        if a.type_appel == type_appel
    ]

    total = len(selection)

    if total == 0:
        return {
            "appels": 0,
            "couverture": 0,
            "attente": 0,
            "trajet": 0
        }

    affectes = [
        a for a in selection
        if a.t_affectation is not None
    ]

    couverts = [
        a for a in selection
        if a.couvert is True
    ]

    attentes = [
        a.t_affectation - a.t_arrivee
        for a in affectes
    ]

    trajets = [
        a.temps_trajet
        for a in affectes
    ]

    return {
        "appels": total,
        "couverture": 100 * len(couverts) / total,
        "attente": float(np.mean(attentes)) if attentes else 0,
        "trajet": float(np.mean(trajets)) if trajets else 0
    }


def intervalle_confiance(valeurs, confiance=0.95):
    valeurs = np.asarray(valeurs, dtype=float)

    moyenne = np.mean(valeurs)
    ecart_type = np.std(valeurs, ddof=1)
    erreur = t.ppf(
        (1 + confiance) / 2,
        len(valeurs) - 1
    ) * ecart_type / np.sqrt(len(valeurs))

    return moyenne, ecart_type, moyenne - erreur, moyenne + erreur


def lancer_replications():
    resultats = []

    print("=" * 60)
    print("VALIDATION STATISTIQUE DU SYSTEME D'AMBULANCES")
    print("=" * 60)

    for i in range(N_REPLICATIONS):
        graine = GRAINE_DEPART + i

        # Masquer les affichages détaillés de chaque simulation
        with redirect_stdout(io.StringIO()):
            simulation = executer_simulation(graine=graine)

        appels = simulation["appels_mesures"]

        ligne = {"replication": i + 1, "graine": graine}

        for type_appel in (ALS, BLS):
            indicateurs = calculer_indicateurs(
                appels, type_appel
            )

            nom = NOMS_TYPES[type_appel]

            for indicateur, valeur in indicateurs.items():
                ligne[f"{nom}_{indicateur}"] = valeur

        resultats.append(ligne)

        print(
            f"Réplication {i + 1:02d}/{N_REPLICATIONS} "
            f"| graine = {graine} | terminée"
        )

    df = pd.DataFrame(resultats)

    os.makedirs("results", exist_ok=True)
    df.to_csv(
        "results/replications.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("SYNTHESE STATISTIQUE")
    print("=" * 60)

    for nom in ("ALS", "BLS"):
        print(f"\n--- {nom} ---")

        for indicateur, unite in [
            ("couverture", "%"),
            ("attente", "min"),
            ("trajet", "min")
        ]:
            valeurs = df[f"{nom}_{indicateur}"]

            moyenne, ecart, borne_inf, borne_sup = (
                intervalle_confiance(valeurs)
            )

            print(f"\n{indicateur.capitalize()} :")
            print(f"  Moyenne : {moyenne:.2f} {unite}")
            print(f"  Écart-type : {ecart:.2f} {unite}")
            print(
                f"  IC à 95 % : "
                f"[{borne_inf:.2f} ; {borne_sup:.2f}] {unite}"
            )

    print("\nFichier sauvegardé : results/replications.csv")
    print("Validation statistique terminée.")

    return df


if __name__ == "__main__":
    lancer_replications()
