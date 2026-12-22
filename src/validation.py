
import copy
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from src.donnees import charger
from src.main import executer_simulation


# ============================================================
# PARAMETRES DE VALIDATION
# ============================================================

GRAINE_DEPART = 2026
N_REPLICATIONS = 10

JOURS_CHAUFFE = 2
JOURS_MESURE = 90

TYPES = ["ALS", "BLS"]

DOSSIER_RESULTATS = Path("results")


# ============================================================
# OUTILS STATISTIQUES
# ============================================================

def calculer_resume(valeurs):
    """
    Calcule la moyenne et l'intervalle de confiance à 95 %.
    Les réplications sont considérées comme indépendantes.
    """

    valeurs = np.asarray(valeurs, dtype=float)

    moyenne = np.mean(valeurs)
    ecart_type = np.std(valeurs, ddof=1)

    n = len(valeurs)

    marge = t.ppf(0.975, df=n - 1) * ecart_type / np.sqrt(n)

    return {
        "moyenne": moyenne,
        "ecart_type": ecart_type,
        "ic95_inf": moyenne - marge,
        "ic95_sup": moyenne + marge
    }


def afficher_resume(titre, resultats):
    """Affiche les moyennes et les intervalles de confiance."""

    print("\n" + "=" * 75)
    print(titre)
    print("=" * 75)

    for indicateur, valeurs in resultats.items():

        resume = calculer_resume(valeurs)

        print(
            f"{indicateur:<25} "
            f"{resume['moyenne']:8.2f} "
            f"[{resume['ic95_inf']:.2f} ; "
            f"{resume['ic95_sup']:.2f}]"
        )


def creer_lignes_csv(nom_experience, scenario, resultats):
    """Prépare les lignes du fichier CSV."""

    lignes = []

    for indicateur, valeurs in resultats.items():

        resume = calculer_resume(valeurs)

        lignes.append({
            "experience": nom_experience,
            "scenario": scenario,
            "indicateur": indicateur,
            "n_replications": len(valeurs),
            "moyenne": resume["moyenne"],
            "ecart_type": resume["ecart_type"],
            "ic95_inf": resume["ic95_inf"],
            "ic95_sup": resume["ic95_sup"]
        })

    return lignes


# ============================================================
# EXTRACTION DES INDICATEURS
# ============================================================

def extraire_indicateurs(resultats):
    """
    Extrait les couvertures ALS et BLS et calcule le score global.

    Les taux de couverture sont exprimés en pourcentage
    dans executer_simulation.
    """

    statistiques = resultats["statistiques"]

    couverture_als = statistiques["ALS"]["taux_couverture"]
    couverture_bls = statistiques["BLS"]["taux_couverture"]

    return {
        "couverture_ALS_pct": couverture_als,
        "couverture_BLS_pct": couverture_bls,
        "score_global": (couverture_als + couverture_bls) / 100
    }


# ============================================================
# EXPERIENCE 1 : VALIDATION DE LA FLOTTE
# ============================================================

def valider_flotte(donnees_initiales):

    print("\n\n")
    print("#" * 75)
    print("VALIDATION 1 : NOMBRE D'AMBULANCES PAR BASE")
    print("#" * 75)

    lignes_csv = []

    for k in [1, 2, 3, 4]:

        print(f"\nSCENARIO : {k} ambulance(s) de chaque type par base")

        donnees = copy.deepcopy(donnees_initiales)

        # k ALS et k BLS dans chacune des 18 bases
        donnees["flotte"] = np.full((2, 18), k, dtype=int)

        valeurs = {
            "couverture_ALS_pct": [],
            "couverture_BLS_pct": [],
            "score_global": []
        }

        for repetition in range(N_REPLICATIONS):

            graine = GRAINE_DEPART + repetition

            resultats = executer_simulation(
                graine=graine,
                donnees=donnees,
                jours_chauffe=JOURS_CHAUFFE,
                jours_mesure=JOURS_MESURE,
                verbeux=False
            )

            indicateurs = extraire_indicateurs(resultats)

            for nom, valeur in indicateurs.items():
                valeurs[nom].append(valeur)

            print(
                f"  Réplication {repetition + 1:02d}/"
                f"{N_REPLICATIONS} terminée",
                end="\r"
            )

        afficher_resume(
            f"RESULTATS POUR k = {k}",
            valeurs
        )

        lignes_csv.extend(
            creer_lignes_csv(
                "validation_flotte",
                f"k={k}",
                valeurs
            )
        )

    return lignes_csv


# ============================================================
# EXPERIENCE 2 : AUGMENTATION DE LA DEMANDE
# ============================================================

def augmenter_demande(donnees_initiales):
    """
    Ajoute 1,5 appel/h à chacun des quatre taux régionaux.

    La répartition spatiale initiale entre les 199 zones
    est conservée pour chaque type et chaque période.
    """

    donnees = copy.deepcopy(donnees_initiales)

    lam = donnees["lam"]

    # Total régional pour chaque combinaison :
    # ALS jour, ALS nuit, BLS jour, BLS nuit.
    L = lam.sum(axis=2, keepdims=True)

    # Ajout de 1,5 appel/h à chacun des quatre totaux.
    facteur = np.divide(
        L + 1.5,
        L,
        out=np.ones_like(L, dtype=float),
        where=L != 0
    )

    donnees["lam"] = lam * facteur

    return donnees


def valider_augmentation_demande(donnees_initiales):

    print("\n\n")
    print("#" * 75)
    print("VALIDATION 2 : AUGMENTATION DE LA DEMANDE DE 1,5 APPEL/H")
    print("#" * 75)

    donnees_augmentee = augmenter_demande(donnees_initiales)

    # Vérification des taux régionaux avant/après.
    print("\nTaux régionaux initiaux et augmentés :")

    lam_initial = donnees_initiales["lam"].sum(axis=2)
    lam_augmente = donnees_augmentee["lam"].sum(axis=2)

    for i, nom_type in enumerate(TYPES):
        for j, nom_periode in enumerate(["Jour", "Nuit"]):

            print(
                f"{nom_type} {nom_periode:<5} : "
                f"{lam_initial[i, j]:.4f} -> "
                f"{lam_augmente[i, j]:.4f} appels/h"
            )

    valeurs_initiales = {
        "couverture_ALS_pct": [],
        "couverture_BLS_pct": [],
        "score_global": []
    }

    valeurs_augmentees = {
        "couverture_ALS_pct": [],
        "couverture_BLS_pct": [],
        "score_global": []
    }

    for repetition in range(N_REPLICATIONS):

        graine = GRAINE_DEPART + repetition

        # Scénario initial
        resultat_initial = executer_simulation(
            graine=graine,
            donnees=donnees_initiales,
            jours_chauffe=JOURS_CHAUFFE,
            jours_mesure=JOURS_MESURE,
            verbeux=False
        )

        indicateurs_initial = extraire_indicateurs(resultat_initial)

        # Scénario avec +1,5 appel/h
        resultat_augmente = executer_simulation(
            graine=graine,
            donnees=donnees_augmentee,
            jours_chauffe=JOURS_CHAUFFE,
            jours_mesure=JOURS_MESURE,
            verbeux=False
        )

        indicateurs_augmente = extraire_indicateurs(resultat_augmente)

        for nom, valeur in indicateurs_initial.items():
            valeurs_initiales[nom].append(valeur)

        for nom, valeur in indicateurs_augmente.items():
            valeurs_augmentees[nom].append(valeur)

        print(
            f"  Réplication {repetition + 1:02d}/"
            f"{N_REPLICATIONS} terminée"
        )

    afficher_resume(
        "SCENARIO INITIAL",
        valeurs_initiales
    )

    afficher_resume(
        "SCENARIO AVEC +1,5 APPEL/H",
        valeurs_augmentees
    )

    lignes_csv = []

    lignes_csv.extend(
        creer_lignes_csv(
            "validation_demande",
            "initial",
            valeurs_initiales
        )
    )

    lignes_csv.extend(
        creer_lignes_csv(
            "validation_demande",
            "+1.5_appel_h",
            valeurs_augmentees
        )
    )

    return lignes_csv


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================

def main():

    DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)

    print("=" * 75)
    print("VALIDATION DU MODELE DE SIMULATION")
    print("=" * 75)

    print(f"Réplications : {N_REPLICATIONS}")
    print(f"Warm-up      : {JOURS_CHAUFFE} jours")
    print(f"Mesure       : {JOURS_MESURE} jours")
    print(f"Graines      : {GRAINE_DEPART} à "
          f"{GRAINE_DEPART + N_REPLICATIONS - 1}")

    donnees_initiales = charger()

    # Expérience 1
    lignes_flotte = valider_flotte(donnees_initiales)

    # Expérience 2
    lignes_demande = valider_augmentation_demande(donnees_initiales)

    # Export des résultats
    fichier_flotte = DOSSIER_RESULTATS / "validation_flotte.csv"
    fichier_demande = DOSSIER_RESULTATS / "validation_demande.csv"

    pd.DataFrame(lignes_flotte).to_csv(
        fichier_flotte,
        index=False,
        encoding="utf-8-sig"
    )

    pd.DataFrame(lignes_demande).to_csv(
        fichier_demande,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 75)
    print("VALIDATIONS TERMINEES")
    print("=" * 75)

    print(f"\nFichier créé : {fichier_flotte}")
    print(f"Fichier créé : {fichier_demande}")


if __name__ == "__main__":
    main()
