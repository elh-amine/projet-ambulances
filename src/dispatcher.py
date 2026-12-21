
from collections import deque

import numpy as np

from src.donnees import charger
from src.simulation import ALS, BLS, periode
from src.ressources import Ressources


NOM_TYPE = {
    ALS: "ALS",
    BLS: "BLS"
}

SEUIL_COUVERTURE = {
    ALS: 10,
    BLS: 20
}


class Dispatcher:
    def __init__(self, env, ressources=None):
        self.env = env
        self.ressources = ressources or Ressources()

        donnees = charger()
        self.T_bz = donnees["T_bz"]

        # Files FIFO indépendantes pour chaque type
        self.files_attente = {
            "ALS": deque(),
            "BLS": deque()
        }

        self.affectations = []
        self.lanceur_intervention = None
    def definir_lanceur(self, fonction):
    #"""Enregistre la fonction qui lance une intervention SimPy."""
        self.lanceur_intervention = fonction


    def lancer_si_configure(self, appel, ambulance):
    #"""Lance l'intervention si le simulateur est configuré."""
        if self.lanceur_intervention is not None:
         self.lanceur_intervention(appel, ambulance)

    def base_la_plus_proche(self, appel):
        """Retourne la base la plus proche disposant d'une ambulance adaptée."""

        type_ambulance = NOM_TYPE[appel.type_appel]
        p = periode(self.env.now)

        bases_disponibles = [
            base.id
            for base in self.ressources.bases
            if self.ressources.nb_libres[type_ambulance][base.id] > 0
        ]

        if not bases_disponibles:
            return None

        temps = self.T_bz[p, bases_disponibles, appel.zone]
        indice = int(np.argmin(temps))

        return bases_disponibles[indice]

    def _affecter(self, appel, ambulance, base_id, depuis_libres=True):
        """Affecte une ambulance à un appel."""

        type_ambulance = NOM_TYPE[appel.type_appel]

        if depuis_libres:
            self.ressources.libres[type_ambulance][base_id].remove(ambulance)
            self.ressources.nb_libres[type_ambulance][base_id] -= 1

        ambulance.libre = False
        ambulance.base_actuelle = base_id
        ambulance.debut_occupation = self.env.now

        p = periode(self.env.now)
        temps_trajet = float(self.T_bz[p, base_id, appel.zone])

        appel.t_affectation = self.env.now
        appel.id_base = base_id
        appel.temps_trajet = temps_trajet

        attente = appel.t_affectation - appel.t_arrivee
        delai_total = attente + temps_trajet

        appel.couvert = (
            delai_total <= SEUIL_COUVERTURE[appel.type_appel]
        )

        self.affectations.append((appel, ambulance))

        return ambulance

    def sur_appel(self, appel):
        """Traite un nouvel appel : affectation ou mise en attente."""

        base_id = self.base_la_plus_proche(appel)
        type_ambulance = NOM_TYPE[appel.type_appel]

        if base_id is None:
            self.files_attente[type_ambulance].append(appel)
            return None

        ambulance = self.ressources.libres[type_ambulance][base_id][0]

        ambulance = self._affecter(
        appel,
        ambulance,
        base_id,
        depuis_libres=True
        )

        self.lancer_si_configure(appel, ambulance)
        return ambulance

    
    def liberer(self, ambulance):
        """
        Termine l'occupation d'une ambulance.
        Si une demande du même type attend, elle est affectée immédiatement.
        Sinon, l'ambulance redevient disponible dans sa base.
        """

        type_ambulance = ambulance.type
        base_id = ambulance.base_actuelle

        # Calcul du temps total d'occupation
        if ambulance.debut_occupation is not None:
            ambulance.temps_occupe += (
                self.env.now - ambulance.debut_occupation
            )

        ambulance.debut_occupation = None

        # Cas 1 : un appel attend dans la file FIFO
        if self.files_attente[type_ambulance]:
            appel = self.files_attente[type_ambulance].popleft()

            self._affecter(
                appel,
                ambulance,
                base_id,
                depuis_libres=False
            )

            self.lancer_si_configure(appel, ambulance)
            return ambulance

        # Cas 2 : aucun appel en attente
        ambulance.libre = True

        self.ressources.libres[type_ambulance][base_id].append(ambulance)
        self.ressources.nb_libres[type_ambulance][base_id] += 1

        return None


    def verifier_conservation(self):
        """Vérifie que les 57 ambulances sont toujours comptabilisées."""

        libres = sum(
            len(self.ressources.libres[t][b.id])
            for t in ("ALS", "BLS")
            for b in self.ressources.bases
        )

        occupees = sum(not a.libre for a in self.ressources.ambulances)

        assert libres + occupees == 57
        return True
