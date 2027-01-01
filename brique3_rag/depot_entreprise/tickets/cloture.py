"""Cycle de vie des tickets de support ILIACode.

Les règles de ce module sont fictives et servent à tester l'indexation RAG.
Les dates sont naïves (heure locale du service). Ne pas les mélanger avec des
dates portant un fuseau horaire.

Aucune fonction ne modifie les objets reçus en paramètre.
"""

from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Iterable, Mapping, Sequence


STATUTS_VALIDES = frozenset(
    {"nouveau", "ouvert", "en_cours", "en_attente_client", "resolu", "cloture"}
)
TRANSITIONS_AUTORISEES = {
    "nouveau": frozenset({"ouvert", "cloture"}),
    "ouvert": frozenset({"en_cours", "en_attente_client", "resolu", "cloture"}),
    "en_cours": frozenset({"en_attente_client", "resolu", "cloture"}),
    "en_attente_client": frozenset({"en_cours", "resolu", "cloture"}),
    "resolu": frozenset({"ouvert", "cloture"}),
    "cloture": frozenset(),
}
# (mois, jour) des fêtes civiles à date fixe. Les fêtes religieuses suivent le
# calendrier lunaire : elles doivent être fournies par l'appelant.
FETES_CIVILES_MAROC = (
    (1, 1), (1, 11), (1, 14), (5, 1), (7, 30), (8, 14),
    (8, 20), (8, 21), (10, 31), (11, 6), (11, 18),
)


def jours_feries_civils(annee: int) -> frozenset[date]:
    """Retourne les jours fériés civils marocains d'une année.

    EN: List the Moroccan public holidays of a year.
    Darija: jours fériés dyal l-3am (أيام العطل).
    """
    return frozenset(date(annee, mois, jour) for mois, jour in FETES_CIVILES_MAROC)


JOURS_FERIES_MAROC = jours_feries_civils(2026)
SLA_HEURES_PAR_PRIORITE = {"P1": 2, "P2": 8, "P3": 24, "P4": 72}
CODES_RESOLUTION = frozenset(
    {
        "RES-RESOLU",
        "RES-CONTOURNEMENT",
        "RES-DOCUMENTATION",
        "RES-DOUBLON",
        "RES-NON_REPRODUIT",
        "RES-TRANSFERT",
        "RES-ANNULATION",
    }
)
HEURE_OUVERTURE = time(9, 0)
HEURE_FERMETURE = time(18, 0)
DUREE_REOUVERTURE_JOURS = 14
DUREE_RETENTION_JOURS = 90
SEUIL_ALERTE_SLA = 0.8


@dataclass
class Ticket:
    """Représentation typée d'un ticket métier."""

    id: str
    titre: str
    statut: str = "ouvert"
    priorite: str = "P3"
    categorie: str = "general"
    client_vip: bool = False
    langue: str = "FR"
    cree_le: datetime | None = None
    assigne_a: str | None = None
    historique: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class AgentSupport:
    """Capacités et disponibilité d'un agent de démonstration."""

    identifiant: str
    competences: frozenset[str]
    langues: frozenset[str] = frozenset({"FR"})
    disponible: bool = True
    tickets_ouverts: int = 0
    niveau: int = 1
    capacite_max: int = 30


@dataclass(frozen=True)
class EvenementAudit:
    """Événement lié cryptographiquement au précédent événement."""

    horodatage: str
    acteur: str
    action: str
    reference: str
    empreinte_precedente: str
    empreinte: str


def _valeur_ticket(ticket: Mapping[str, Any] | Ticket, cle: str, defaut: Any = None) -> Any:
    """Lit un champ d'un dictionnaire ou d'un modèle Ticket."""
    if isinstance(ticket, Ticket):
        return getattr(ticket, cle, defaut)
    return ticket.get(cle, defaut)


def _copie_ticket(ticket: Mapping[str, Any] | Ticket) -> dict[str, Any]:
    """Convertit un ticket vers une copie mutable sans toucher à l'entrée."""
    if isinstance(ticket, Ticket):
        return asdict(ticket)
    if not isinstance(ticket, Mapping):
        raise TypeError("ticket doit être un dictionnaire ou un Ticket")
    return deepcopy(dict(ticket))


def _lire_date(valeur: Any) -> datetime | None:
    """Convertit une date ISO ou un datetime ; None si illisible."""
    if isinstance(valeur, datetime):
        return valeur
    try:
        return datetime.fromisoformat(str(valeur))
    except ValueError:
        return None


def _journaliser(ticket: dict[str, Any], entree: dict[str, Any]) -> None:
    """Ajoute une entrée à l'historique de la copie d'un ticket."""
    ticket["historique"] = [*(ticket.get("historique") or []), entree]


def verifier_eligibilite_cloture(
    ticket: Mapping[str, Any] | Ticket,
) -> tuple[bool, str]:
    """Retourne l'éligibilité de clôture et une explication exploitable.

    EN: Check whether a ticket can be closed.
    Darija: wach ymken nseddou ticket (واش يمكن نسدو التيكي).
    """
    if not isinstance(ticket, (Mapping, Ticket)):
        return False, "TYPE_TICKET_INVALIDE"
    identifiant = _valeur_ticket(ticket, "id")
    statut = _valeur_ticket(ticket, "statut")
    if not identifiant:
        return False, "IDENTIFIANT_MANQUANT"
    if not isinstance(statut, str) or statut not in STATUTS_VALIDES:
        return False, "STATUT_INCONNU"
    if "cloture" not in TRANSITIONS_AUTORISEES.get(statut, frozenset()):
        return False, "TRANSITION_INTERDITE"
    return True, "ELIGIBLE"


def _valider_parametres_cloture(auteur: Any, commentaire: Any, code: Any) -> None:
    """Rejette les paramètres de clôture invalides avec une ValueError."""
    if not isinstance(auteur, str) or not auteur.strip():
        raise ValueError("auteur obligatoire")
    if not isinstance(commentaire, str):
        raise ValueError("le commentaire doit être une chaîne")
    if not isinstance(code, str) or code not in CODES_RESOLUTION:
        raise ValueError("code de résolution inconnu")


def cloturer_ticket(
    ticket: Mapping[str, Any] | Ticket,
    auteur: str = "systeme",
    commentaire: str = "",
    code_resolution: str = "RES-RESOLU",
    date_cloture: datetime | None = None,
) -> dict[str, Any]:
    """Clôture un ticket autorisé et retourne un nouvel objet indépendant.

    Args:
        ticket: Ticket dont le statut autorise la transition vers `cloture`.
        auteur: Identifiant de la personne ou du service initiateur.
        commentaire: Note de résolution conservée dans l'historique.
        code_resolution: Valeur de CODES_RESOLUTION.
        date_cloture: Horodatage optionnel, utile pour les tests déterministes.

    Raises:
        TypeError: Si ticket n'est ni un mapping ni un modèle Ticket.
        ValueError: Si le ticket ou les paramètres métier sont invalides.

    EN: Close a ticket.
    Darija: nsedd ticket, clôture dyal ticket (سد التيكي).
    """
    eligible, raison = verifier_eligibilite_cloture(ticket)
    if not eligible:
        if raison == "TYPE_TICKET_INVALIDE":
            raise TypeError("ticket doit être un dictionnaire ou un Ticket")
        raise ValueError(f"clôture refusée: {raison}")
    _valider_parametres_cloture(auteur, commentaire, code_resolution)
    resultat = _copie_ticket(ticket)
    horodatage = (date_cloture or datetime.now()).isoformat(timespec="seconds")
    resultat.update(
        statut="cloture",
        date_cloture=horodatage,
        code_resolution=code_resolution,
    )
    _journaliser(resultat, {
        "date": horodatage,
        "acteur": auteur.strip(),
        "action": "cloture",
        "commentaire": commentaire.strip(),
        "code_resolution": code_resolution,
    })
    return resultat


def cloturer_lot_tickets(
    tickets: Iterable[Mapping[str, Any] | Ticket],
    auteur: str = "traitement_lot",
    code_resolution: str = "RES-RESOLU",
) -> dict[str, Any]:
    """Clôture indépendamment les tickets éligibles d'un lot.

    EN: Close several tickets in one batch.
    Darija: nsedd bzaf dyal tickets mera we7da (سد بزاف ديال التيكيات).
    """
    clotures: list[dict[str, Any]] = []
    erreurs: list[dict[str, str]] = []
    for ticket in tickets:
        identifiant = "inconnu"
        if isinstance(ticket, (Mapping, Ticket)):
            identifiant = str(_valeur_ticket(ticket, "id", "inconnu"))
        try:
            clotures.append(
                cloturer_ticket(
                    ticket,
                    auteur=auteur,
                    code_resolution=code_resolution,
                )
            )
        except (TypeError, ValueError) as erreur:
            erreurs.append({"ticket": identifiant, "erreur": str(erreur)})
    return {"clotures": clotures, "erreurs": erreurs}


def rouvrir_ticket(
    ticket: Mapping[str, Any] | Ticket,
    maintenant: datetime | None = None,
) -> dict[str, Any]:
    """Rouvre un ticket clôturé depuis moins de quatorze jours.

    EN: Reopen a recently closed ticket.
    Darija: n3awed n7ell ticket msdoud (نعاود نحل التيكي).
    """
    if not isinstance(ticket, (Mapping, Ticket)):
        raise TypeError("ticket doit être un dictionnaire ou un Ticket")
    if _valeur_ticket(ticket, "statut") != "cloture":
        raise ValueError("seul un ticket clôturé peut être rouvert")
    date_texte = _valeur_ticket(ticket, "date_cloture")
    if not date_texte:
        raise ValueError("date_cloture obligatoire")
    cloture_le = _lire_date(date_texte)
    if cloture_le is None:
        raise ValueError("date_cloture invalide")
    reference = maintenant or datetime.now()
    age = reference - cloture_le
    if age < timedelta(0):
        raise ValueError("date_cloture postérieure à la date de réouverture")
    if age >= timedelta(days=DUREE_REOUVERTURE_JOURS):
        raise ValueError("délai de réouverture dépassé")
    resultat = _copie_ticket(ticket)
    resultat["statut"] = "ouvert"
    resultat["date_reouverture"] = reference.isoformat(timespec="seconds")
    _journaliser(resultat, {
        "date": resultat["date_reouverture"],
        "acteur": "systeme",
        "action": "reouverture",
    })
    return resultat


def archiver_tickets_clotures(
    tickets: Iterable[Mapping[str, Any]],
    maintenant: datetime | None = None,
) -> list[dict[str, Any]]:
    """Retourne les tickets clôturés depuis au moins 90 jours.

    EN: Archive old closed tickets.
    Darija: archivage dyal tickets l-qdam (أرشيف التيكيات القدام).
    """
    reference = maintenant or datetime.now()
    archives = []
    for ticket in tickets:
        if ticket.get("statut") != "cloture" or not ticket.get("date_cloture"):
            continue
        date_cloture = _lire_date(ticket["date_cloture"])
        if date_cloture is None:
            continue
        if reference - date_cloture >= timedelta(days=DUREE_RETENTION_JOURS):
            archives.append(deepcopy(dict(ticket)))
    return archives


def est_jour_ouvre(jour: date, jours_feries: frozenset[date] | None = None) -> bool:
    """Indique si une date est ouvrée.

    Sans `jours_feries`, seules les fêtes civiles de l'année sont exclues.

    EN: Tell whether a date is a working day.
    Darija: wach had nhar dyal l-khedma (واش نهار خدمة).
    """
    feries = jours_feries_civils(jour.year) if jours_feries is None else jours_feries
    return jour.weekday() < 5 and jour not in feries


def calculer_heures_ouvrees(
    debut: datetime,
    fin: datetime,
    jours_feries: frozenset[date] | None = None,
) -> float:
    """Calcule les heures ouvrées entre deux instants, hors jours fériés.

    EN: Count business hours between two dates.
    Darija: 7sab sway3 dyal l-khedma (حساب ساعات الخدمة).
    """
    if fin < debut:
        raise ValueError("fin doit être postérieure ou égale à debut")
    total = 0.0
    jour = debut.date()
    while jour <= fin.date():
        if est_jour_ouvre(jour, jours_feries):
            ouverture = datetime.combine(jour, HEURE_OUVERTURE)
            fermeture = datetime.combine(jour, HEURE_FERMETURE)
            borne_debut = max(debut, ouverture)
            borne_fin = min(fin, fermeture)
            if borne_fin > borne_debut:
                total += (borne_fin - borne_debut).total_seconds() / 3600
        jour += timedelta(days=1)
    return round(total, 4)


def calculer_delai_sla_heures(priorite: str, client_vip: bool = False) -> int:
    """Applique la moitié du SLA VIP, avec une borne minimale d'une heure.

    EN: Get the SLA delay in hours by priority, halved for VIP customers.
    Darija: ch7al l-ajal SLA 7seb l-priorité (شحال أجل SLA).
    """
    if priorite not in SLA_HEURES_PAR_PRIORITE:
        raise ValueError("priorité inconnue")
    delai = SLA_HEURES_PAR_PRIORITE[priorite]
    return max(1, delai // 2) if client_vip else delai


def calculer_echeance_sla(
    debut: datetime,
    heures: int,
    jours_feries: frozenset[date] | None = None,
) -> datetime:
    """Ajoute un nombre d'heures ouvrées à un instant de départ.

    EN: Compute the SLA deadline.
    Darija: imta kaysali l-ajal SLA (إمتى كيسالي الأجل).
    """
    if heures < 0:
        raise ValueError("heures ne peut pas être négatif")
    courant = debut
    restantes = float(heures)
    while restantes > 0:
        jour = courant.date()
        if not est_jour_ouvre(jour, jours_feries):
            courant = datetime.combine(jour + timedelta(days=1), HEURE_OUVERTURE)
            continue
        ouverture = datetime.combine(jour, HEURE_OUVERTURE)
        fermeture = datetime.combine(jour, HEURE_FERMETURE)
        courant = max(courant, ouverture)
        if courant >= fermeture:
            courant = datetime.combine(jour + timedelta(days=1), HEURE_OUVERTURE)
            continue
        disponibles = (fermeture - courant).total_seconds() / 3600
        consommees = min(restantes, disponibles)
        courant += timedelta(hours=consommees)
        restantes -= consommees
        if restantes > 0 and courant >= fermeture:
            courant = datetime.combine(jour + timedelta(days=1), HEURE_OUVERTURE)
    return courant


def evaluer_etat_sla(
    debut: datetime,
    maintenant: datetime,
    priorite: str,
    statut: str,
    client_vip: bool = False,
    jours_feries: frozenset[date] | None = None,
) -> str:
    """Retourne OK, ALERTE_80PCT, DEPASSE ou GELE.

    EN: Evaluate the SLA status: on time, warning, breached or paused.
    Darija: wach l-ajal SLA fat (واش فات أجل SLA).
    """
    if statut == "en_attente_client":
        return "GELE"
    delai = calculer_delai_sla_heures(priorite, client_vip)
    ecoule = calculer_heures_ouvrees(debut, maintenant, jours_feries)
    if ecoule >= delai:
        return "DEPASSE"
    if ecoule >= delai * SEUIL_ALERTE_SLA:
        return "ALERTE_80PCT"
    return "OK"


def filtrer_agents_disponibles(
    agents: Iterable[AgentSupport],
    categorie: str | None = None,
) -> list[AgentSupport]:
    """Filtre les agents actifs et, si demandé, compétents dans une catégorie.

    EN: Filter the available support agents.
    Darija: chkoun l-agents disponibles (الموظفين المتاحين).
    """
    resultat = []
    for agent in agents:
        if not agent.disponible or agent.tickets_ouverts >= agent.capacite_max:
            continue
        if categorie and categorie not in agent.competences:
            continue
        resultat.append(agent)
    return resultat


def calculer_score_adequation(agent: AgentSupport, ticket: Mapping[str, Any]) -> int:
    """Score compétence 50, langue 20 et charge libre jusqu'à 30.

    EN: Score how well an agent matches a ticket.
    Darija: score dyal l-agent m3a ticket (تنقيط الموظف).
    """
    categorie = str(ticket.get("categorie", "general"))
    langue = str(ticket.get("langue", "FR")).upper()
    score = 50 if categorie in agent.competences else 0
    score += 20 if langue in {code.upper() for code in agent.langues} else 0
    score += max(0, 30 - max(0, agent.tickets_ouverts))
    return score


def assigner_ticket_automatique(
    ticket: Mapping[str, Any],
    agents: Iterable[AgentSupport],
) -> AgentSupport | None:
    """Sélectionne le meilleur agent disponible avec un ordre stable.

    EN: Automatically assign a ticket to the best agent.
    Darija: n3tiw ticket l l-agent l-mnasseb (توزيع التيكي على الموظف).
    """
    candidats = filtrer_agents_disponibles(agents)
    if not candidats:
        return None
    return max(
        candidats,
        key=lambda agent: (
            calculer_score_adequation(agent, ticket),
            agent.niveau,
            agent.identifiant,
        ),
    )


def escalader_ticket(ticket: Mapping[str, Any], niveau_actuel: int) -> dict[str, Any]:
    """Passe au niveau suivant sans dépasser N3.

    EN: Escalate a ticket to the next support level.
    Darija: ntell3ou ticket l niveau li mn ba3d (تصعيد التيكي).
    """
    if niveau_actuel not in (1, 2, 3):
        raise ValueError("niveau doit être 1, 2 ou 3")
    resultat = deepcopy(dict(ticket))
    resultat["niveau_escalade"] = min(3, niveau_actuel + 1)
    resultat["escalade_requise"] = niveau_actuel < 3
    return resultat


def declencher_cellule_crise_p1(ticket: Mapping[str, Any]) -> dict[str, Any]:
    """Construit une fiche de crise pour un ticket P1.

    EN: Start the crisis team for a P1 incident.
    Darija: cellule dyal crise l P1 (خلية الأزمة).
    """
    if ticket.get("priorite") != "P1":
        raise ValueError("la cellule de crise est réservée aux P1")
    return {
        "ticket_id": ticket.get("id"),
        "niveau": "N3",
        "cellule_active": True,
        "canal": "support-p1",
        "horodatage": datetime.now().isoformat(timespec="seconds"),
    }


def determiner_circuit_approbation(montant: float | Decimal) -> str:
    """Retourne N1 sous 1000 MAD, N2 sous 5000, DIRECTION sinon.

    EN: Choose who must approve a refund amount.
    Darija: chkoun khasso ywafeq 3la l-montant (شكون خاصو يوافق على المبلغ).
    """
    if isinstance(montant, bool) or not isinstance(montant, (int, float, Decimal)):
        raise TypeError("montant numérique attendu")
    if not math.isfinite(montant):
        raise ValueError("montant fini attendu")
    if montant < 0:
        raise ValueError("montant ne peut pas être négatif")
    if montant < 1000:
        return "N1"
    if montant < 5000:
        return "N2"
    return "DIRECTION"


def verifier_separation_pouvoirs(
    createur: str,
    approbateur: str,
    montant: float,
) -> tuple[bool, str]:
    """Empêche l'auto-approbation et indique le circuit requis.

    EN: Forbid approving your own request.
    Darija: mamnou3 twafeq 3la talab dyalek (منع الموافقة الذاتية).
    """
    if not (createur or "").strip() or not (approbateur or "").strip():
        return False, "ACTEUR_MANQUANT"
    if createur.strip().casefold() == approbateur.strip().casefold():
        return False, "AUTO_APPROBATION_INTERDITE"
    return True, determiner_circuit_approbation(montant)


MESSAGES_NOTIFICATION = {
    "FR": {
        "cloture": "Le ticket {ticket_id} est clôturé.",
        "sla": "Le délai SLA du ticket {ticket_id} approche.",
        "assignation": "Le ticket {ticket_id} vous est attribué.",
    },
    "EN": {
        "cloture": "Ticket {ticket_id} has been closed.",
        "sla": "The SLA deadline for ticket {ticket_id} is approaching.",
        "assignation": "Ticket {ticket_id} has been assigned to you.",
    },
    "DARIJA": {
        "cloture": "Ticket {ticket_id} tsed.",
        "sla": "L'ajal SLA dyal ticket {ticket_id} qrib.",
        "assignation": "Ticket {ticket_id} twsel lik.",
    },
}


def rendre_template_notification(
    evenement: str,
    langue: str,
    contexte: Mapping[str, Any],
) -> str:
    """Rend une notification localisée à partir d'un jeu de modèles fixe.

    EN: Render a notification message in the user's language.
    Darija: message dyal notification (رسالة الإشعار).
    """
    code = langue.upper()
    if code not in MESSAGES_NOTIFICATION or evenement not in MESSAGES_NOTIFICATION[code]:
        raise ValueError("événement ou langue non pris en charge")
    ticket_id = contexte.get("ticket_id")
    if ticket_id is None or ticket_id == "":
        raise ValueError("ticket_id obligatoire")
    return MESSAGES_NOTIFICATION[code][evenement].format(ticket_id=ticket_id)


def verifier_quota_notifications(
    envoyees: int,
    limite: int = 100,
) -> bool:
    """Indique si un nouvel envoi reste dans le quota.

    EN: Check the notification sending limit.
    Darija: ch7al mn notification mazal nqdro nsifto (حد الإشعارات).
    """
    if envoyees < 0 or limite < 0:
        raise ValueError("les compteurs ne peuvent pas être négatifs")
    return envoyees < limite


def ajouter_evenement_audit_chaine(
    evenements: Sequence[Mapping[str, Any]],
    acteur: str,
    action: str,
    reference: str,
    horodatage: datetime | None = None,
) -> dict[str, Any]:
    """Crée un événement dont l'empreinte inclut la précédente empreinte.

    EN: Append an event to the hash-chained audit log.
    Darija: nzido événement f l-journal dyal audit (سجل التدقيق).
    """
    precedent = str(evenements[-1].get("empreinte", "")) if evenements else "GENESIS"
    contenu = {
        "horodatage": (horodatage or datetime.now()).isoformat(timespec="seconds"),
        "acteur": acteur,
        "action": action,
        "reference": reference,
        "empreinte_precedente": precedent,
    }
    canonique = json.dumps(contenu, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    contenu["empreinte"] = hashlib.sha256(canonique.encode("utf-8")).hexdigest()
    return contenu


def verifier_integrite_audit(
    evenements: Sequence[Mapping[str, Any]],
    empreinte_finale_attendue: str | None = None,
) -> bool:
    """Vérifie l'enchaînement SHA-256 et l'absence de modification.

    La suppression des derniers événements n'est détectée que si l'empreinte
    finale, conservée à part, est fournie.

    EN: Verify the integrity of the audit hash chain.
    Darija: wach l-journal dyal audit tbeddel (واش تبدل سجل التدقيق).
    """
    precedent = "GENESIS"
    for evenement in evenements:
        attendu_precedent = str(evenement.get("empreinte_precedente", ""))
        empreinte = str(evenement.get("empreinte", ""))
        contenu = {cle: valeur for cle, valeur in evenement.items() if cle != "empreinte"}
        canonique = json.dumps(contenu, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        attendu = hashlib.sha256(canonique.encode("utf-8")).hexdigest()
        if attendu_precedent != precedent or empreinte != attendu:
            return False
        precedent = empreinte
    return empreinte_finale_attendue in (None, precedent)


def calculer_mttr_heures(
    tickets: Iterable[Mapping[str, Any]],
) -> float:
    """Calcule le temps moyen de résolution sur les tickets complets.

    EN: Compute the mean time to resolution.
    Darija: lwe9t l-moyen bach kayt7ell ticket (متوسط وقت الحل).
    """
    durees = []
    for ticket in tickets:
        debut, fin = ticket.get("cree_le"), ticket.get("date_cloture")
        if not debut or not fin:
            continue
        debut_dt, fin_dt = _lire_date(debut), _lire_date(fin)
        if debut_dt is not None and fin_dt is not None and fin_dt >= debut_dt:
            durees.append((fin_dt - debut_dt).total_seconds() / 3600)
    return round(sum(durees) / len(durees), 2) if durees else 0.0


def calculer_taux_respect_sla(
    evaluations: Iterable[str],
) -> float:
    """Retourne la part des évaluations qui ne sont pas en dépassement.

    EN: Compute the SLA compliance rate.
    Darija: nisba dyal tickets li 7tarmo l-ajal (نسبة احترام الأجل).
    """
    resultat = list(evaluations)
    if not resultat:
        return 0.0
    conformes = sum(etat in {"OK", "ALERTE_80PCT", "GELE"} for etat in resultat)
    return round(conformes / len(resultat) * 100, 2)


def calculer_fcr(
    tickets: Iterable[Mapping[str, Any]],
) -> float:
    """Calcule le taux de résolution au premier contact.

    EN: Compute the first contact resolution rate.
    Darija: nisba li t7ellat mn l-merra l-lowla (الحل من أول اتصال).
    """
    resultat = list(tickets)
    if not resultat:
        return 0.0
    resolus = sum(bool(ticket.get("resolu_premier_contact")) for ticket in resultat)
    return round(resolus / len(resultat) * 100, 2)


def generer_rapport_mensuel_support(
    tickets: Iterable[Mapping[str, Any]],
    mois: str,
) -> dict[str, Any]:
    """Produit les indicateurs mensuels sans exposer de données personnelles.

    EN: Build the monthly support report.
    Darija: rapport dyal ch-chher (تقرير الشهر).
    """
    resultat = list(tickets)
    return {
        "mois": mois,
        "tickets_total": len(resultat),
        "tickets_clotures": sum(ticket.get("statut") == "cloture" for ticket in resultat),
        "mttr_heures": calculer_mttr_heures(resultat),
        "fcr_pct": calculer_fcr(resultat),
        "sla_pct": calculer_taux_respect_sla(
            str(ticket.get("etat_sla", "DEPASSE")) for ticket in resultat
        ),
    }


def catalogue_resolution_par_langue(langue: str) -> dict[str, str]:
    """Retourne des libellés de résolution adaptés à la langue demandée.

    EN: Get the resolution labels in a language.
    Darija: smiyat dyal codes de résolution (أسماء أكواد الحل).
    """
    libelles = {
        "FR": {
            "RES-RESOLU": "Résolu",
            "RES-CONTOURNEMENT": "Contournement appliqué",
            "RES-DOCUMENTATION": "Documentation fournie",
        },
        "EN": {
            "RES-RESOLU": "Resolved",
            "RES-CONTOURNEMENT": "Workaround applied",
            "RES-DOCUMENTATION": "Documentation provided",
        },
        "DARIJA": {
            "RES-RESOLU": "T7ellat",
            "RES-CONTOURNEMENT": "Tdar workaround",
            "RES-DOCUMENTATION": "T3tat documentation",
        },
    }
    code = langue.upper()
    if code not in libelles:
        raise ValueError("langue non prise en charge")
    return dict(libelles[code])


def valider_transition(statut_actuel: str, statut_cible: str) -> bool:
    """Vérifie qu'une transition figure dans le graphe métier.

    EN: Check a ticket status change.
    Darija: wach ymken nbeddlo statut (تبديل الحالة).
    """
    return statut_cible in TRANSITIONS_AUTORISEES.get(statut_actuel, frozenset())


def calculer_sla_pour_ticket(ticket: Mapping[str, Any]) -> int:
    """Calcule le délai SLA d'un ticket en tenant compte du statut VIP.

    EN: Get the SLA delay of one ticket.
    Darija: ajal SLA dyal had ticket (أجل هاد التيكي).
    """
    return calculer_delai_sla_heures(
        str(ticket.get("priorite", "")),
        bool(ticket.get("client_vip", False)),
    )


def resumer_file_attente(tickets: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Compte les tickets actifs par priorité.

    EN: Count open tickets by priority.
    Darija: ch7al mn ticket ba9i mftou7 (عدد التيكيات المفتوحة).
    """
    resultat = {priorite: 0 for priorite in SLA_HEURES_PAR_PRIORITE}
    for ticket in tickets:
        priorite = str(ticket.get("priorite", ""))
        statut = str(ticket.get("statut", ""))
        if priorite in resultat and statut not in {"resolu", "cloture"}:
            resultat[priorite] += 1
    return resultat


def construire_evenement_cloture(
    ticket: Mapping[str, Any],
    auteur: str,
    code_resolution: str,
) -> dict[str, str]:
    """Construit le sous-document d'audit d'une clôture.

    EN: Build the audit record of a closure.
    Darija: événement dyal clôture l audit (حدث الإغلاق).
    """
    if not ticket.get("id") or not auteur or code_resolution not in CODES_RESOLUTION:
        raise ValueError("données d'audit incomplètes")
    return {
        "ticket_id": str(ticket["id"]),
        "auteur": auteur,
        "code_resolution": code_resolution,
        "action": "cloture",
    }
