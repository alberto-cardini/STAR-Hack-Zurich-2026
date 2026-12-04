"""Simulazione SimPy della giornata tipo all'hub di distribuzione e registro eventi per il digital twin.

Tempo in minuti dalle 22:00 (t = 0) alle 10:00 (t = 720).

Flusso simulato:
1. **Funicolare:** i container arrivano tra le 22:00 e le 05:00 (D10a) a ritmo costante, al massimo 1 ogni 2 s (C14),
   nell'ordine in cui servono: prima quelli dei primi viaggi (sequenza decisa all'hub di consolidamento).
   Durante un guasto non arriva nulla; alla ripresa la coda arriva alla velocità massima.
2. **Scarico all'hub:** gli addetti (H09) scaricano un container in D09a minuti; ogni container dà 2 roll container.
3. **Segmento B, micro-hub:** i camion seguono il piano dei giri di OR-Tools. Un viaggio parte all'ora prevista, o più tardi
   se i suoi roll container non sono ancora pronti; il carico usa gli stessi addetti dello scarico.
4. **Segmento A, depositi:** navette elettriche (R09) partono piene, non prima delle 05:00 (divieto notturno > 3,5 t).

Scenari: guasto della funicolare, picco di domanda, addetti assenti, traffico più lento. Il piano dei giri è fatto la sera
prima sulla domanda prevista (picco compreso), ma non conosce guasti e traffico: il twin mostra piano contro realtà.

La simulazione è deterministica e dura meno di un secondo: l'app simula e poi riproduce il registro eventi.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import simpy

from cst import cost_model as cm
from cst import routing as rt

INIZIO = 22 * 60  # 22:00 in minuti dalla mezzanotte
ANTICIPO_CARICO = 30  # minuti: un camion può essere caricato in anticipo, se è all'hub e la merce è pronta


def ora(t: float) -> str:
    """Minuti dalle 22:00 -> 'hh:mm'."""
    m = int(round(INIZIO + t)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def minuti(hhmm: str) -> float:
    """'hh:mm' -> minuti dalle 22:00."""
    h, m = (int(x) for x in hhmm.split(":"))
    return (h * 60 + m - INIZIO) % (24 * 60)


@dataclass
class Scenario:
    nome: str = "Giornata normale"
    guasto_inizio: str | None = None  # 'hh:mm'
    guasto_durata: float = 0.0  # minuti
    picco: float = 0.0  # +quota di volume (0.4 = +40%)
    addetti_assenti: int = 0
    traffico: float = 0.0  # rallentamento in città (0.3 = velocità -30%)

    def parametri(self, p: dict) -> dict:
        return {**p, "D11": p["D11"] * (1 + self.picco)}


@dataclass
class Registro:
    eventi: list = field(default_factory=list)
    viaggi: list = field(default_factory=list)  # per la mappa: percorso con tempi
    serie: list = field(default_factory=list)  # campioni ogni 5 min

    def evento(self, t, tipo, chi, testo):
        self.eventi.append(dict(t=t, ora=ora(t), tipo=tipo, chi=chi, testo=testo))


def simula(p: dict, scenario: Scenario | None = None, piano: dict | None = None, secondi_vrp: float = 3) -> dict:
    """Simula la giornata. `piano` è il risultato di routing.risolvi sulla domanda dello scenario (lo calcola se manca)."""
    sc = scenario or Scenario()
    q = sc.parametri(p)
    piano = piano or rt.risolvi(q, secondi=secondi_vrp)
    rete = piano["rete"]
    env = simpy.Environment()
    reg = Registro()
    vel = q["X02"] * (1 - sc.traffico)

    # ---------------- domanda in container
    rc_mh = rete["domanda_rc"][1:]
    rc_A = cm._base(q)["rc_giorno"] * (1 - q["D11b"])
    cont_mh = [max(1, math.ceil(rc / cm.RC_PER_EUP)) for rc in rc_mh]
    cont_A = math.ceil(rc_A / cm.RC_PER_EUP)
    # sequenza di carico della funicolare: prima i container che servono prima (earliest deadline first).
    # B: partenza prevista del viaggio che li porta; A: scadenze distribuite tra le 05:00 e l'ultima partenza utile.
    partenza_viaggio = {}
    for g in piano["giri"]:
        for k in g["sequenza"][1:-1]:
            partenza_viaggio[k] = min(partenza_viaggio.get(k, 1e9), (g["partenza"] - INIZIO) % (24 * 60))
    dist_A = q["L01b"] if str(q.get("L04", "")).startswith("urb") else q["L01a"]
    t5, ultima_A = minuti("05:00"), minuti(q["D10b"].split("-")[1]) - dist_A / vel * 60
    scadenze = [(t5 + (j + 1) / cont_A * (ultima_A - t5), "A") for j in range(cont_A)]
    for i, n in enumerate(cont_mh):
        scadenze += [(partenza_viaggio.get(i + 1, t5), i + 1)] * n
    coda_dest = [d for _, d in sorted(scadenze, key=lambda x: (x[0], str(x[1])))]
    tot = len(coda_dest)

    pronti = {d: 0.0 for d in ["A"] + list(range(1, len(rete["ids"])))}  # roll container scaricati e pronti
    stato = dict(in_coda=0, arrivati=0, scaricati=0, rc_A_consegnati=0.0)
    evento_pronto = {"ev": env.event()}

    def segnala():
        evento_pronto["ev"].succeed()
        evento_pronto["ev"] = env.event()

    # carico dei mezzi prima dello scarico dei container (priorità 0 < 1): i mezzi hanno una finestra, i container no
    addetti = simpy.PriorityResource(env, capacity=max(1, int(q["H09"]) - sc.addetti_assenti))
    occupato = {"min": 0.0}

    # ---------------- funicolare
    a0, a1 = (minuti(x) for x in q["D10a"].split("-"))
    g0 = minuti(sc.guasto_inizio) if sc.guasto_inizio and sc.guasto_durata > 0 else None
    g1 = g0 + sc.guasto_durata if g0 is not None else None
    passo = (a1 - a0) / tot
    minimo = 60 / q["C14"]  # minuti tra due container alla capacità massima

    def funicolare():
        yield env.timeout(a0)
        if g0 is not None:
            reg.evento(g0, "guasto", "funicolare", f"Guasto della funicolare per {sc.guasto_durata:.0f} min")
        for k, d in enumerate(coda_dest):
            previsto = a0 + k * passo
            if g0 is not None and g0 <= previsto < g1:
                previsto = g1  # i container fermi ripartono alla ripresa
            attesa = max(previsto, env.now) - env.now
            yield env.timeout(max(attesa, minimo if previsto <= env.now else 0))
            stato["arrivati"] += 1
            stato["in_coda"] += 1
            env.process(scarico(d))
        if g0 is not None:
            reg.evento(g1, "ripresa", "funicolare", "Funicolare di nuovo in servizio")

    def scarico(d):
        with addetti.request(priority=1) as req:
            yield req
            yield env.timeout(q["D09a"])
            occupato["min"] += q["D09a"]
        stato["in_coda"] -= 1
        stato["scaricati"] += 1
        pronti[d] += cm.RC_PER_EUP
        segnala()

    # ---------------- segmento B: camion secondo il piano
    visite = {}
    for g in piano["giri"]:
        for k in g["sequenza"][1:-1]:
            visite[k] = visite.get(k, 0) + 1
    consegne = []  # (micro-hub, ora arrivo, in ritardo)
    t_fine_B = minuti(q["D10c"].split("-")[1])

    def bisogno(k):
        return min(rete["domanda_rc"][k] / visite[k], cont_mh[k - 1] * cm.RC_PER_EUP)

    def camion_B(viaggi):
        for g in viaggi:
            pianificata = (g["partenza"] - INIZIO) % (24 * 60)
            fermate = g["sequenza"][1:-1]
            rc = sum(bisogno(k) for k in fermate)
            # il carico può iniziare fino a ANTICIPO_CARICO minuti prima della partenza prevista
            yield env.timeout(max(0, pianificata - rc * q["D09e"] - ANTICIPO_CARICO - env.now))
            while any(pronti[k] + 1e-6 < bisogno(k) for k in fermate):
                yield evento_pronto["ev"]
            for k in fermate:
                pronti[k] -= bisogno(k)
            with addetti.request(priority=0) as req:
                yield req
                yield env.timeout(rc * q["D09e"])
                occupato["min"] += rc * q["D09e"]
            partenza = max(env.now, pianificata, minuti("05:00"))  # divieto notturno > 3,5 t
            if partenza > pianificata + 1:
                reg.evento(partenza, "ritardo", f"{g['tipo']} {g['mezzo']}",
                           f"Viaggio {g['viaggio']} parte con {partenza - pianificata:.0f} min di ritardo: carico non pronto")
            yield env.timeout(partenza - env.now)
            percorso, km = [[*reversed(rete["xy"][0]), env.now]], 0.0
            prec = 0
            for k in fermate + [0]:
                d = rete["dist_km"][prec][k]
                km += d
                yield env.timeout(d / vel * 60)
                percorso.append([*reversed(rete["xy"][k]), env.now])
                if k:
                    tardi = env.now > t_fine_B
                    consegne.append((rete["ids"][k], env.now, tardi))
                    if tardi:
                        reg.evento(env.now, "consegna tardiva", rete["ids"][k], f"Consegna a {rete['nomi'][k]} dopo le 08:00")
                    yield env.timeout(q["L05"] + bisogno(k) * q["D09e"])
                    percorso.append([*reversed(rete["xy"][k]), env.now])
                prec = k
            reg.viaggi.append(dict(segmento="B", mezzo=f"{g['tipo']} {g['mezzo']}", viaggio=g["viaggio"], percorso=percorso,
                                   km=km, partenza=partenza, ritorno=env.now, rc=rc,
                                   pianificata=pianificata))

    per_mezzo = {}
    for g in piano["giri"]:
        per_mezzo.setdefault((g["tipo"], g["mezzo"]), []).append(g)
    for viaggi in per_mezzo.values():
        env.process(camion_B(sorted(viaggi, key=lambda g: g["partenza"])))

    # ---------------- segmento A: navette verso i depositi
    cap_A = q["D07e"] * q["D06c"]
    xy_dep = (47.39239, 8.48157)  # deposito rappresentativo (Planzer, data/destinazioni.csv)
    t_fine_A = minuti(q["D10b"].split("-")[1])
    consegne_A = []
    rc_A_totale = cont_A * cm.RC_PER_EUP

    def navetta(n):
        while True:
            # aspetta un carico pieno, o l'ultimo carico parziale; si ricalcola a ogni scarico
            while True:
                residuo = rc_A_totale - stato["rc_A_consegnati"]
                carico = min(cap_A, residuo)
                if residuo <= 1e-6 or pronti["A"] + 1e-6 >= carico:
                    break
                yield evento_pronto["ev"]
            if residuo <= 1e-6:
                return
            pronti["A"] -= carico
            stato["rc_A_consegnati"] += carico
            with addetti.request(priority=0) as req:
                yield req
                yield env.timeout(carico * q["D09e"])
                occupato["min"] += carico * q["D09e"]
            yield env.timeout(max(0, minuti("05:00") - env.now))  # divieto notturno > 3,5 t
            partenza = env.now
            yield env.timeout(dist_A / vel * 60)
            arrivo = env.now
            consegne_A.append((arrivo, arrivo > t_fine_A, carico))
            yield env.timeout(q["L05"] + carico * q["D09e"])
            fine_scarico = env.now
            yield env.timeout(dist_A / vel * 60)
            reg.viaggi.append(dict(segmento="A", mezzo=f"navetta {n}", viaggio=None, km=2 * dist_A, rc=carico,
                                   partenza=partenza, ritorno=env.now, pianificata=None,
                                   percorso=[[*reversed(rete["xy"][0]), partenza], [*reversed(xy_dep), arrivo],
                                             [*reversed(xy_dep), fine_scarico], [*reversed(rete["xy"][0]), env.now]]))

    for n in range(int(q["R09"])):
        env.process(navetta(n + 1))

    # ---------------- campioni per i grafici
    def campiona():
        while True:
            reg.serie.append(dict(t=env.now, ora=ora(env.now), in_coda=stato["in_coda"], arrivati=stato["arrivati"],
                                  pronti_rc=sum(pronti.values()), consegne_B=len(consegne),
                                  consegne_A_rc=sum(c[2] for c in consegne_A)))
            yield env.timeout(5)

    env.process(funicolare())
    env.process(campiona())
    env.run(until=720)

    # ---------------- indicatori
    tariffa, var = cm._tariffa(q["C04"], q, utilizzo=True), q["C03"]  # camion 18 t elettrico, come nel VRP
    viaggi_B = [v for v in reg.viaggi if v["segmento"] == "B"]
    costo_B = sum(v["km"] * var + (v["ritorno"] - v["partenza"] + v["rc"] * q["D09e"]) / 60 * tariffa for v in viaggi_B)
    eup_B = sum(v["rc"] for v in viaggi_B) / cm.RC_PER_EUP
    puntuali_B = sum(1 for _, _, tardi in consegne if not tardi)
    return dict(
        scenario=sc,
        piano=piano,
        registro=reg,
        indicatori=dict(
            # le fermate che il piano non riesce a servire contano come non puntuali
            consegne_B=len(consegne), consegne_B_attese=sum(visite.values()) + len(piano["non_servite"]),
            puntuali_B=puntuali_B, non_servite=list(piano["non_servite"]),
            quota_puntuale_B=puntuali_B / max(1, sum(visite.values()) + len(piano["non_servite"])),
            ultima_consegna_B=ora(max((t for _, t, _ in consegne), default=0)),
            rc_A_consegnati=sum(c[2] for c in consegne_A), rc_A_attesi=rc_A_totale,
            quota_puntuale_A=sum(c[2] for c in consegne_A if not c[1]) / max(1e-9, rc_A_totale),
            ultima_consegna_A=ora(max((c[0] for c in consegne_A), default=0)),
            coda_massima=max((s["in_coda"] for s in reg.serie), default=0),
            utilizzo_addetti=occupato["min"] / (addetti.capacity * 720),
            costo_lm_B_eup=costo_B / eup_B if eup_B else float("nan"),
            navette_usate=len({v["mezzo"] for v in reg.viaggi if v["segmento"] == "A"}),
        ),
    )
