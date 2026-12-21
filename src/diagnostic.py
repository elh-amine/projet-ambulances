
import os
import numpy as np
import pandas as pd

from src.donnees import charger


def analyser_bases():
    donnees = charger()

    lam = donnees["lam"]
    T_bz = donnees["T_bz"]
    base_zone = donnees["base_zone"]
    flotte = donnees["flotte"]

    noms_types = ["ALS", "BLS"]
    noms_periodes = ["Jour", "Nuit"]

    # Durées des périodes en heures
    heures = np.array([15, 9])

    # Demande journalière par zone et par type
    demande = np.zeros((2, 199))

    for type_appel in range(2):
        for periode in range(2):
            demande[type_appel] += (
                lam[type_appel, periode] * heures[periode]
            )

    demande_totale = demande.sum(axis=0)

    # Temps moyen base-zone pondéré par les arrivées
    # Chaque période est pondérée par la demande correspondante.
    poids_periodes = np.zeros((2, 199))

    for periode in range(2):
        poids_periodes[periode] = (
            lam[:, periode, :].sum(axis=0) * heures[periode]
        )

    temps_moyens = np.zeros((18, 199))

    for base in range(18):
        numerateur = np.zeros(199)

        for periode in range(2):
            numerateur += (
                T_bz[periode, base, :] * poids_periodes[periode]
            )

        temps_moyens[base] = np.divide(
            numerateur,
            poids_periodes.sum(axis=0),
            out=np.zeros(199),
            where=poids_periodes.sum(axis=0) > 0
        )

    # Affectation théorique de chaque zone à sa base la plus proche
    base_responsable = np.argmin(temps_moyens, axis=0)

    # Construction du tableau des bases
    lignes = []

    for base in range(18):
        zones = np.where(base_responsable == base)[0]

        demande_als = demande[0, zones].sum()
        demande_bls = demande[1, zones].sum()
        demande_base = demande_als + demande_bls

        nb_als = int(flotte[0, base])
        nb_bls = int(flotte[1, base])

        temps_pondere = (
            np.average(
                temps_moyens[base, zones],
                weights=demande_totale[zones]
            )
            if len(zones) > 0 and demande_base > 0
            else 0
        )

        lignes.append({
            "Base": base,
            "Zone_base": int(base_zone[base]),
            "Zones_responsabilite": len(zones),
            "Demande_ALS_jour": demande_als,
            "Demande_BLS_jour": demande_bls,
            "Demande_totale_jour": demande_base,
            "Ambulances_ALS": nb_als,
            "Ambulances_BLS": nb_bls,
            "Demande_par_ALS": (
                demande_als / nb_als if nb_als else np.nan
            ),
            "Demande_par_BLS": (
                demande_bls / nb_bls if nb_bls else np.nan
            ),
            "Temps_moyen_pondere_min": temps_pondere
        })

    df = pd.DataFrame(lignes)

    # Tableau des zones
    df_zones = pd.DataFrame({
        "Zone": np.arange(199),
        "Base_responsable": base_responsable,
        "Demande_ALS_jour": demande[0],
        "Demande_BLS_jour": demande[1],
        "Demande_totale_jour": demande_totale,
    })

    os.makedirs("results", exist_ok=True)

    df.to_csv(
        "results/diagnostic_bases.csv",
        index=False,
        encoding="utf-8-sig"
    )

    df_zones.to_csv(
        "results/diagnostic_zones.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Charge par type d'ambulance et par base
    lignes_charge = []

    for base in range(18):
        zones = np.where(base_responsable == base)[0]

        demande_als = demande[0, zones].sum()
        demande_bls = demande[1, zones].sum()

        nb_als = int(flotte[0, base])
        nb_bls = int(flotte[1, base])

        lignes_charge.append({
            "Base": base,
            "Demande_ALS": demande_als,
            "Demande_BLS": demande_bls,
            "ALS_disponibles": nb_als,
            "BLS_disponibles": nb_bls,
            "Charge_par_ALS": (
                demande_als / nb_als if nb_als else 0
            ),
            "Charge_par_BLS": (
                demande_bls / nb_bls if nb_bls else 0
            )
        })

    df_charge = pd.DataFrame(lignes_charge)

    print("\n--- CHARGE PAR TYPE D'AMBULANCE ---")
    print(
        df_charge.to_string(
            index=False,
            formatters={
                "Demande_ALS": "{:.2f}".format,
                "Demande_BLS": "{:.2f}".format,
                "Charge_par_ALS": "{:.2f}".format,
                "Charge_par_BLS": "{:.2f}".format
            }
        )
    )

    df_charge.to_csv(
        "results/charge_par_base.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Affichage des résultats
    print("=" * 75)
    print("DIAGNOSTIC DES 18 BASES D'AMBULANCES")
    print("=" * 75)

    print(
        f"\nDemande journalière ALS : {demande[0].sum():.2f}"
        f"\nDemande journalière BLS : {demande[1].sum():.2f}"
        f"\nDemande journalière totale : {demande_totale.sum():.2f}"
    )

    print("\n--- REPARTITION PAR BASE ---")
    colonnes = [
        "Base",
        "Zone_base",
        "Zones_responsabilite",
        "Demande_totale_jour",
        "Ambulances_ALS",
        "Ambulances_BLS",
        "Temps_moyen_pondere_min"
    ]

    print(
        df[colonnes].to_string(
            index=False,
            formatters={
                "Demande_totale_jour": "{:.2f}".format,
                "Temps_moyen_pondere_min": "{:.2f}".format
            }
        )
    )

    print("\n--- BASES PAR DEMANDE JOURNALIERE ---")
    print(
        df.sort_values(
            "Demande_totale_jour",
            ascending=False
        )[["Base", "Demande_totale_jour"]].to_string(
            index=False
        )
    )

    print("\n--- BASES PAR TEMPS MOYEN D'ACCES ---")
    print(
        df.sort_values(
            "Temps_moyen_pondere_min"
        )[["Base", "Temps_moyen_pondere_min"]].to_string(
            index=False
        )
    )

    print("\n--- VERIFICATION DE LA FLOTTE ---")
    print(f"ALS : {df['Ambulances_ALS'].sum()}")
    print(f"BLS : {df['Ambulances_BLS'].sum()}")
    print(f"Total : {df['Ambulances_ALS'].sum() + df['Ambulances_BLS'].sum()}")

    print("\nFichiers enregistrés :")
    print(" - results/diagnostic_bases.csv")
    print(" - results/diagnostic_zones.csv")

    return df, df_zones


if __name__ == "__main__":
    analyser_bases()
