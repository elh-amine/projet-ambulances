"""
Étape A8 : traçage des événements.

Vérifie que la trace est cohérente : temps croissants, et pour chaque appel
servi la chaîne appel -> affectation -> arrivée sur place, avec un écart
affectation -> arrivée égal au temps de trajet.
"""

import pytest

from src.main import executer_simulation


@pytest.fixture(scope="module")
def resultats():
    return executer_simulation(
        graine=7, jours_chauffe=0, jours_mesure=3, verbeux=False, trace=True
    )


def test_trace_desactivee_par_defaut():
    r = executer_simulation(graine=7, jours_chauffe=0, jours_mesure=1, verbeux=False)
    assert r["dispatcher"].trace is None


def test_trace_temps_croissants(resultats):
    trace = resultats["dispatcher"].trace
    assert len(trace) > 0
    temps = [e["t"] for e in trace]
    assert temps == sorted(temps)


def test_trace_chaine_complete_par_appel(resultats):
    trace = resultats["dispatcher"].trace
    appels = {a.id: a for a in resultats["appels"]}

    evenements = {}
    for e in trace:
        if e["appel"] is not None:
            evenements.setdefault(e["appel"], []).append(e)

    # Chaque appel généré apparaît dans la trace
    assert set(evenements) == set(appels)

    for id_appel, liste in evenements.items():
        noms = [e["evenement"] for e in liste]
        appel = appels[id_appel]

        assert noms[0] == "appel"

        if appel.t_affectation is not None:
            assert "affectation" in noms
            affectation = next(e for e in liste if e["evenement"] == "affectation")
            assert affectation["base"] == appel.id_base

            if appel.t_arrivee_ambulance is not None:
                arrivee = next(e for e in liste if e["evenement"] == "arrivee_sur_place")
                assert noms.index("affectation") < noms.index("arrivee_sur_place")
                assert arrivee["t"] - affectation["t"] == pytest.approx(
                    appel.temps_trajet, abs=1e-2
                )


def test_trace_chaque_fin_de_mission_suivie_d_un_retour_ou_d_une_affectation(resultats):
    trace = resultats["dispatcher"].trace

    for i, e in enumerate(trace):
        if e["evenement"] != "fin_mission":
            continue
        suivant = trace[i + 1]
        assert suivant["ambulance"] == e["ambulance"]
        assert suivant["evenement"] in ("retour_base", "affectation")
