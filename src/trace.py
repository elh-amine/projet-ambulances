"""
Étape A8 : trace d'événements à vérifier à la main.

Lance une courte simulation avec la trace activée, affiche les premiers
événements et la chaîne complète de quelques appels, puis sauvegarde
la trace dans results/trace_exemple.csv (à joindre au rapport).

Utilisation :
    python -m src.trace
"""

import os

import pandas as pd

from src.main import executer_simulation
from src.simulation import MINUTES_JOUR, periode


NB_EVENEMENTS = 20
NB_APPELS_DETAILLES = 3


def horloge(t):
    """Minutes depuis le début -> 'J1 07:42'."""
    jour = int(t // MINUTES_JOUR) + 1
    minutes = t % MINUTES_JOUR
    return f"J{jour} {int(minutes // 60):02d}:{int(minutes % 60):02d}"


def main():
    resultats = executer_simulation(
        graine=42, jours_chauffe=0, jours_mesure=1, verbeux=False, trace=True
    )

    trace = pd.DataFrame(resultats["dispatcher"].trace)
    trace.insert(1, "heure", trace["t"].map(horloge))
    for colonne in ("appel", "zone", "base"):
        trace[colonne] = trace[colonne].astype("Int64")

    os.makedirs("results", exist_ok=True)
    trace.to_csv("results/trace_exemple.csv", index=False, encoding="utf-8-sig")

    print("=" * 80)
    print(f"LES {NB_EVENEMENTS} PREMIERS EVENEMENTS")
    print("=" * 80)
    print(trace.head(NB_EVENEMENTS).to_string(index=False))

    appels = {a.id: a for a in resultats["appels"]}
    servis = [a for a in appels.values() if a.t_fin_mission is not None]

    print("\n" + "=" * 80)
    print(f"CHAINE COMPLETE DE {NB_APPELS_DETAILLES} APPELS (à vérifier à la main)")
    print("=" * 80)

    T_bz = resultats["dispatcher"].T_bz

    for appel in servis[:NB_APPELS_DETAILLES]:
        print(f"\nAppel {appel.id} | type {'ALS' if appel.type_appel == 0 else 'BLS'}"
              f" | zone {appel.zone} | arrivé à {horloge(appel.t_arrivee)}")
        print(f"  Base choisie        : {appel.id_base}"
              f" (base la plus proche dans la matrice : {int(T_bz[periode(appel.t_affectation), :, appel.zone].argmin())})")
        print(f"  Attente             : {appel.t_affectation - appel.t_arrivee:.2f} min")
        print(f"  Trajet (matrice)    : {appel.temps_trajet:.0f} min")
        print(f"  Couvert             : {appel.couvert}")
        print(f"  Durée de mission    : {appel.duree_mission:.2f} min")

        evenements = trace[trace["appel"] == appel.id]
        print(evenements[["heure", "t", "evenement", "ambulance", "base"]].to_string(index=False))

    print("\nTrace complète sauvegardée : results/trace_exemple.csv")


if __name__ == "__main__":
    main()
