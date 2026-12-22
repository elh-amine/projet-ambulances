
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


# ==================================================
# 1. POLITIQUES DE RETOUR
# ==================================================

def retour_base_origine(ambulance, dispatcher=None):
    """
    Retourne l'identifiant de la base d'origine
    de l'ambulance.

    Le déplacement physique de retour n'est pas
    simulé dans cette version du modèle.
    """
    return ambulance.base_origine


# ==================================================
# 2. DISPATCHER
# ==================================================

class Dispatcher:

    def __init__(
        self,
        env,
        ressources=None,
        donnees=None,
        politique=None,
        trace=False
    ):

        self.env = env

        # Initialisation des ressources
        if ressources is None:
            ressources = Ressources(donnees=donnees)

        self.ressources = ressources

        # Chargement des données si nécessaire
        if donnees is None:
            donnees = charger()

        self.T_bz = donnees["T_bz"]

        # Politique de retour
        if politique is None:
            politique = retour_base_origine

        self.politique = politique

        # Files FIFO indépendantes
        self.files_attente = {
            "ALS": deque(),
            "BLS": deque()
        }

        self.affectations = []
        self.lanceur_intervention = None

        # Journal des evenements (None = trace desactivee)
        self.trace = [] if trace else None

    # ==================================================
    # TRACE DES EVENEMENTS (A8)
    # ==================================================

    def tracer(self, evenement, appel=None, ambulance=None, base=None):
        """Enregistre un evenement si la trace est activee."""

        if self.trace is None:
            return

        self.trace.append({
            "t": round(self.env.now, 3),
            "evenement": evenement,
            "appel": None if appel is None else appel.id,
            "type": None if appel is None else NOM_TYPE[appel.type_appel],
            "zone": None if appel is None else appel.zone,
            "ambulance": None if ambulance is None else ambulance.id,
            "base": base,
        })

    # ==================================================
    # 3. LANCEUR D'INTERVENTION
    # ==================================================

    def definir_lanceur(self, fonction):
        """Enregistre la fonction qui lance une intervention SimPy."""
        self.lanceur_intervention = fonction

    def lancer_si_configure(self, appel, ambulance):
        """Lance l'intervention si le simulateur est configuré."""
        if self.lanceur_intervention is not None:
            self.lanceur_intervention(appel, ambulance)

    # ==================================================
    # 4. RECHERCHE DE LA BASE LA PLUS PROCHE
    # ==================================================

    def base_la_plus_proche(self, appel):
        """
        Retourne la base la plus proche disposant
        d'une ambulance adaptée.
        """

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

    # ==================================================
    # 5. AFFECTATION
    # ==================================================

    def _affecter(
        self,
        appel,
        ambulance,
        base_id,
        depuis_libres=True
    ):
        """Affecte une ambulance à un appel."""

        type_ambulance = NOM_TYPE[appel.type_appel]

        if depuis_libres:

            self.ressources.libres[type_ambulance][base_id].remove(
                ambulance
            )

            self.ressources.nb_libres[type_ambulance][base_id] -= 1

        ambulance.libre = False
        ambulance.base_actuelle = base_id
        ambulance.debut_occupation = self.env.now

        p = periode(self.env.now)

        temps_trajet = float(
            self.T_bz[p, base_id, appel.zone]
        )

        appel.t_affectation = self.env.now
        appel.id_base = base_id
        appel.temps_trajet = temps_trajet

        attente = appel.t_affectation - appel.t_arrivee
        delai_total = attente + temps_trajet

        appel.couvert = (
            delai_total <= SEUIL_COUVERTURE[appel.type_appel]
        )

        self.affectations.append((appel, ambulance))

        self.tracer("affectation", appel, ambulance, base_id)

        return ambulance

    # ==================================================
    # 6. RECEPTION D'UN APPEL
    # ==================================================

    def sur_appel(self, appel):
        """
        Traite un nouvel appel :
        affectation immédiate ou mise en attente.
        """

        self.tracer("appel", appel)

        base_id = self.base_la_plus_proche(appel)
        type_ambulance = NOM_TYPE[appel.type_appel]

        if base_id is None:

            self.files_attente[type_ambulance].append(appel)

            self.tracer("mise_en_file", appel)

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

    # ==================================================
    # 7. LIBERATION ET POLITIQUE DE RETOUR
    # ==================================================

    def liberer(self, ambulance):
        """
        Termine l'occupation d'une ambulance.

        Applique ensuite la politique de retour.

        Si un appel attend, l'ambulance lui est
        immédiatement affectée.
        """

        type_ambulance = ambulance.type

        # Fermer l'intervalle d'occupation
        if ambulance.debut_occupation is not None:

            debut = ambulance.debut_occupation
            fin = self.env.now

            ambulance.temps_occupe += fin - debut

            ambulance.intervalles_occupation.append(
                (debut, fin)
            )

        ambulance.debut_occupation = None

        # Déterminer la base de retour
        base_id = self.politique(ambulance, self)

        # Vérifier que la base retournée existe
        if not isinstance(base_id, (int, np.integer)):
            raise ValueError(
                "La politique de retour doit retourner un identifiant "
                "de base entier."
            )

        if not 0 <= base_id < len(self.ressources.bases):
            raise ValueError(
                f"Base de retour invalide : {base_id}"
            )

        # Cas 1 : un appel attend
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
        ambulance.base_actuelle = base_id
        ambulance.libre = True

        self.ressources.libres[type_ambulance][base_id].append(
            ambulance
        )

        self.ressources.nb_libres[type_ambulance][base_id] += 1

        self.tracer("retour_base", ambulance=ambulance, base=base_id)

        return None

    # ==================================================
    # 8. VERIFICATION DE CONSERVATION
    # ==================================================

    def verifier_conservation(self):
        """
        Vérifie la conservation de la flotte et la cohérence
        des listes d'ambulances disponibles.
        """

        ressources = self.ressources

        total_attendu = int(ressources.flotte_initiale.sum())
        total = len(ressources.ambulances)

        assert total == total_attendu, (
            f"Flotte incorrecte : {total} au lieu de {total_attendu}"
        )

        # Vérification par type
        for type_index, type_ambulance in enumerate(("ALS", "BLS")):

            attendu = int(
                ressources.flotte_initiale[type_index].sum()
            )

            reel = sum(
                ambulance.type == type_ambulance
                for ambulance in ressources.ambulances
            )

            assert reel == attendu, (
                f"Nombre {type_ambulance} incorrect : "
                f"{reel} au lieu de {attendu}"
            )

        # Vérification des compteurs de disponibilité
        for type_ambulance in ("ALS", "BLS"):

            for base in ressources.bases:

                liste = ressources.libres[type_ambulance][base.id]
                nombre = len(liste)

                compteur = (
                    ressources.nb_libres[type_ambulance][base.id]
                )

                assert nombre == compteur, (
                    f"Compteur incohérent : {type_ambulance}, "
                    f"base {base.id}"
                )

                assert len({a.id for a in liste}) == nombre

                for ambulance in liste:

                    assert ambulance.libre
                    assert ambulance.type == type_ambulance
                    assert ambulance.base_actuelle == base.id

        # Conservation libres + occupées
        libres = sum(
            len(ressources.libres[type_ambulance][base.id])
            for type_ambulance in ("ALS", "BLS")
            for base in ressources.bases
        )

        occupees = sum(
            not ambulance.libre
            for ambulance in ressources.ambulances
        )

        assert libres + occupees == total_attendu

        return True
