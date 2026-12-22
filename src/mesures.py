
import os

import numpy as np
import pandas as pd
from scipy.stats import t

from src.main import executer_simulation
from src.simulation import ALS, BLS


N_REPLICATIONS = 30
GRAINE_DEPART = 1000
JOURS_CHAUFFE = 2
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
            "affectes": 0,
            "non_affectes": 0,
            "couverture": 0.0,
            "attente": 0.0,
            "p_attente": 0.0,
            "trajet": 0.0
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
        if a.temps_trajet is not None
    ]

    nombre_avec_attente = sum(
        attente > 1e-9 for attente in attentes
    )

    return {
        "appels": total,
        "affectes": len(affectes),
        "non_affectes": total - len(affectes),
        "couverture": 100 * len(couverts) / total,
        "attente": float(np.mean(attentes)) if attentes else 0.0,
        "p_attente": (
            100 * nombre_avec_attente / len(affectes)
            if affectes else 0.0
        ),
        "trajet": float(np.mean(trajets)) if trajets else 0.0
    }


def intervalle_confiance(valeurs, confiance=0.95):

    valeurs = np.asarray(valeurs, dtype=float)

    moyenne = np.mean(valeurs)
    ecart_type = np.std(valeurs, ddof=1)

    erreur = (
        t.ppf(
            (1 + confiance) / 2,
            len(valeurs) - 1
        )
        * ecart_type
        / np.sqrt(len(valeurs))
    )

    return (
        moyenne,
        ecart_type,
        moyenne - erreur,
        moyenne + erreur
    )


def afficher_synthese(df):

    indicateurs = [
        ("couverture", "%"),
        ("attente", "min"),
        ("p_attente", "%"),
        ("trajet", "min"),
        ("occupation", "%")
    ]

    print("\n" + "=" * 75)
    print("SYNTHESE STATISTIQUE - RETOUR A LA BASE D'ORIGINE")
    print("=" * 75)

    for nom in ("ALS", "BLS"):

        print(f"\n{'-' * 25} {nom} {'-' * 25}")

        for indicateur, unite in indicateurs:

            colonne = f"{nom}_{indicateur}"
            valeurs = df[colonne]

            moyenne, ecart, borne_inf, borne_sup = (
                intervalle_confiance(valeurs)
            )

            print(f"\n{indicateur.capitalize()} :")
            print(f"  Moyenne       : {moyenne:.3f} {unite}")
            print(f"  Écart-type    : {ecart:.3f} {unite}")
            print(
                f"  IC à 95 %     : "
                f"[{borne_inf:.3f} ; {borne_sup:.3f}] {unite}"
            )

    print("\n" + "-" * 75)
    print("SCORE GLOBAL")

    moyenne, ecart, borne_inf, borne_sup = (
        intervalle_confiance(df["score_global"])
    )

    print(f"  Moyenne       : {moyenne:.4f}")
    print(f"  Écart-type    : {ecart:.4f}")
    print(
        f"  IC à 95 %     : "
        f"[{borne_inf:.4f} ; {borne_sup:.4f}]"
    )


def lancer_replications():

    resultats = []

    print("=" * 75)
    print("ETABLISSEMENT DES RESULTATS DE REFERENCE")
    print("=" * 75)

    print(f"Nombre de réplications : {N_REPLICATIONS}")
    print(f"Graine de départ       : {GRAINE_DEPART}")
    print(f"Période de chauffe     : {JOURS_CHAUFFE} jours")
    print(f"Période de mesure      : {JOURS_MESURE} jours")
    print("Politique              : retour à la base d'origine")
    print()

    for i in range(N_REPLICATIONS):

        graine = GRAINE_DEPART + i

        simulation = executer_simulation(
            graine=graine,
            jours_chauffe=JOURS_CHAUFFE,
            jours_mesure=JOURS_MESURE,
            verbeux=False
        )

        appels = simulation["appels_mesures"]
        occupation = simulation["occupation"]

        ligne = {
            "replication": i + 1,
            "graine": graine
        }

        for type_appel in (ALS, BLS):

            nom = NOMS_TYPES[type_appel]

            indicateurs = calculer_indicateurs(
                appels,
                type_appel
            )

            for indicateur, valeur in indicateurs.items():
                ligne[f"{nom}_{indicateur}"] = valeur

            ligne[f"{nom}_occupation"] = (
                occupation[nom]["taux_occupation"]
            )

        # Score global : somme des couvertures exprimées
        # sous forme de proportions.
        ligne["score_global"] = (
            ligne["ALS_couverture"]
            + ligne["BLS_couverture"]
        ) / 100

        resultats.append(ligne)

        print(
            f"Réplication {i + 1:02d}/{N_REPLICATIONS} "
            f"| graine = {graine} | terminée"
        )

    df = pd.DataFrame(resultats)

    os.makedirs("results", exist_ok=True)

    # Conserver le fichier de réplications existant.
    df.to_csv(
        "results/replications.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Fichier principal des résultats de référence.
    df.to_csv(
        "results/reference_retour_base.csv",
        index=False,
        encoding="utf-8-sig"
    )

    afficher_synthese(df)

    print("\n" + "=" * 75)
    print("FICHIERS SAUVEGARDES")
    print("=" * 75)
    print("- results/replications.csv")
    print("- results/reference_retour_base.csv")
    print("\nEtablissement des résultats de référence terminé.")

    return df


if __name__ == "__main__":
    lancer_replications()
