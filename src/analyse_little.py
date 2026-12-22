
from src.donnees import charger
from src.main import executer_simulation


MINUTES_JOUR = 1440


def analyser_little():

    jours_chauffe = 2
    jours_mesure = 90

    debut = jours_chauffe * MINUTES_JOUR
    fin = (jours_chauffe + jours_mesure) * MINUTES_JOUR
    duree = fin - debut

    print("=" * 70)
    print("A9.5 - VERIFICATION DE LA LOI DE LITTLE")
    print("=" * 70)

    donnees = charger()
    donnees["lam"] = donnees["lam"] * 6

    resultats = executer_simulation(
        graine=2026,
        donnees=donnees,
        jours_chauffe=jours_chauffe,
        jours_mesure=jours_mesure,
        verbeux=False
    )

    appels = resultats["appels"]

    for type_appel, nom in [(0, "ALS"), (1, "BLS")]:

        # Appels dont l'attente commence et se termine
        # dans la periode de mesure
        appels_valides = [
            appel for appel in appels
            if appel.type_appel == type_appel
            and appel.t_arrivee >= debut
            and appel.t_affectation is not None
            and debut <= appel.t_affectation <= fin
        ]

        nombre = len(appels_valides)

        if nombre == 0:
            print(f"\n{nom} : aucun appel affecte pendant la mesure.")
            continue

        temps_attente_total = 0.0
        aire_file = 0.0

        for appel in appels_valides:

            attente = appel.t_affectation - appel.t_arrivee
            temps_attente_total += attente

            # Aire sous la courbe du nombre d'appels en attente
            debut_attente = max(debut, appel.t_arrivee)
            fin_attente = min(fin, appel.t_affectation)

            aire_file += max(0.0, fin_attente - debut_attente)

        # Debit moyen des appels affectes
        lambda_effectif = nombre / duree

        # Temps moyen d'attente
        Wq = temps_attente_total / nombre

        # Nombre moyen d'appels en attente
        Lq_mesure = aire_file / duree

        # Valeur theorique selon Little
        Lq_little = lambda_effectif * Wq

        erreur = abs(Lq_mesure - Lq_little)

        print(f"\n{nom}")
        print("-" * 45)
        print(f"Appels pris en compte       : {nombre}")
        print(f"Debit lambda                : {lambda_effectif:.6f} appels/min")
        print(f"Attente moyenne Wq          : {Wq:.4f} min")
        print(f"Lq mesure                   : {Lq_mesure:.6f}")
        print(f"Lq = lambda x Wq            : {Lq_little:.6f}")
        print(f"Erreur absolue              : {erreur:.10f}")

        if erreur < 1e-8:
            print("Verification : REUSSIE")
        else:
            print("Verification : ECHEC")

    print("\n" + "=" * 70)
    print("FIN DE LA VERIFICATION")
    print("=" * 70)


if __name__ == "__main__":
    analyser_little()
