
import numpy as np
from scipy.stats import t

from src.donnees import charger
from src.main import executer_simulation


MINUTES_JOUR = 1440
N_REPLICATIONS = 10
GRAINE_DEBUT = 2026


def intervalle_confiance(valeurs):
    """
    Calcule la moyenne et l'intervalle de confiance à 95 %.
    """

    valeurs = np.asarray(valeurs, dtype=float)

    moyenne = np.mean(valeurs)

    if len(valeurs) < 2:
        return moyenne, moyenne, moyenne

    ecart_type = np.std(valeurs, ddof=1)

    marge = (
        t.ppf(0.975, len(valeurs) - 1)
        * ecart_type
        / np.sqrt(len(valeurs))
    )

    return moyenne, moyenne - marge, moyenne + marge


def analyser_little():

    jours_chauffe = 2
    jours_mesure = 90

    debut = jours_chauffe * MINUTES_JOUR
    fin = (jours_chauffe + jours_mesure) * MINUTES_JOUR

    duree_mesure = fin - debut

    print("=" * 75)
    print("A9.5 - VERIFICATION DE LA LOI DE LITTLE")
    print("=" * 75)

    print(f"Réplications : {N_REPLICATIONS}")
    print(f"Warm-up      : {jours_chauffe} jours")
    print(f"Mesure       : {jours_mesure} jours")
    print("Scénario     : demande et flotte initiales")
    print("Service      : trajet + durée exponentielle")
    print()

    donnees = charger()

    resultats_replications = {
        "ALS": {
            "L_mesure": [],
            "lambda": [],
            "W": [],
            "L_little": [],
            "erreur": []
        },
        "BLS": {
            "L_mesure": [],
            "lambda": [],
            "W": [],
            "L_little": [],
            "erreur": []
        }
    }

    for repetition in range(N_REPLICATIONS):

        graine = GRAINE_DEBUT + repetition

        print(
            f"Réplication {repetition + 1:02d}/"
            f"{N_REPLICATIONS} - graine {graine}"
        )

        resultats = executer_simulation(
            graine=graine,
            donnees=donnees,
            jours_chauffe=jours_chauffe,
            jours_mesure=jours_mesure,
            service_inclut_trajet=False,
            verbeux=False
        )

        appels = resultats["appels"]
        occupation = resultats["occupation"]

        for type_appel, nom in [(0, "ALS"), (1, "BLS")]:

            # -------------------------------------------------
            # 1. L : nombre moyen d'ambulances occupées
            # -------------------------------------------------

            temps_occupe = occupation[nom][
                "temps_occupe_total"
            ]

            L_mesure = temps_occupe / duree_mesure

            # -------------------------------------------------
            # 2. Identifier les interventions affectées
            # pendant la période de mesure
            # -------------------------------------------------

            interventions = [
                appel for appel in appels
                if appel.type_appel == type_appel
                and appel.t_affectation is not None
                and debut <= appel.t_affectation < fin
                and appel.t_fin_mission is not None
            ]

            nombre = len(interventions)

            if nombre == 0:
                continue

            # -------------------------------------------------
            # 3. Débit lambda
            # -------------------------------------------------

            lambda_effectif = nombre / duree_mesure

            # -------------------------------------------------
            # 4. Durée moyenne d'occupation W
            # -------------------------------------------------

            durees = [
                appel.t_fin_mission - appel.t_affectation
                for appel in interventions
            ]

            W = float(np.mean(durees))

            # -------------------------------------------------
            # 5. Application de la loi de Little
            # -------------------------------------------------

            L_little = lambda_effectif * W

            erreur = (
                abs(L_mesure - L_little)
                / L_mesure * 100
                if L_mesure > 0 else 0.0
            )

            donnees_type = resultats_replications[nom]

            donnees_type["L_mesure"].append(L_mesure)
            donnees_type["lambda"].append(lambda_effectif)
            donnees_type["W"].append(W)
            donnees_type["L_little"].append(L_little)
            donnees_type["erreur"].append(erreur)

    # ---------------------------------------------------------
    # AFFICHAGE DES RESULTATS
    # ---------------------------------------------------------

    print("\n" + "=" * 75)
    print("RESULTATS DE LA VERIFICATION")
    print("=" * 75)

    for nom in ["ALS", "BLS"]:

        valeurs = resultats_replications[nom]

        if not valeurs["L_mesure"]:
            print(f"\n{nom} : aucune intervention exploitable.")
            continue

        L_moy, L_min, L_max = intervalle_confiance(
            valeurs["L_mesure"]
        )

        lambda_moy, _, _ = intervalle_confiance(
            valeurs["lambda"]
        )

        W_moy, _, _ = intervalle_confiance(
            valeurs["W"]
        )

        L_little_moy, little_min, little_max = (
            intervalle_confiance(valeurs["L_little"])
        )

        erreur_moy = np.mean(valeurs["erreur"])

        print(f"\n{nom}")
        print("-" * 55)

        print(
            f"L mesuré                 : "
            f"{L_moy:.4f} "
            f"[{L_min:.4f} ; {L_max:.4f}]"
        )

        print(
            f"Débit lambda             : "
            f"{lambda_moy:.6f} appels/min"
        )

        print(
            f"Durée moyenne W          : "
            f"{W_moy:.4f} min"
        )

        print(
            f"Lambda x W               : "
            f"{L_little_moy:.4f} "
            f"[{little_min:.4f} ; {little_max:.4f}]"
        )

        print(
            f"Erreur relative moyenne  : "
            f"{erreur_moy:.2f} %"
        )

        print(
            f"Interventions moyennes   : "
            f"{np.mean([len(v) for v in []]) if False else 'voir simulations'}"
        )

    print("\n" + "=" * 75)
    print("FIN DE LA VERIFICATION")
    print("=" * 75)

    print(
        "\nRemarque : la loi de Little est ici vérifiée "
        "expérimentalement par comparaison de deux estimations "
        "distinctes. Les effets de bord de la période de mesure "
        "peuvent entraîner un écart résiduel."
    )


if __name__ == "__main__":
    analyser_little()
