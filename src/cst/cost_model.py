"""Livello A (docs/01 §6): modello dei costi analitico, istantaneo.

Unità: roll container (RC) per i carichi, EUP per i risultati; 1 EUP = 1 container CST = 2 RC.
Ogni numero viene dal registro (data/ipotesi.csv) tramite `cst.params.parametri()`; gli id
tra parentesi nei commenti sono le righe del registro.

Due segmenti, come i benchmark D6:
- A, depositi: camion pieno contro hub + camion elettrico pieno verso il deposito;
- B, micro-hub: camion con più fermate contro hub + il mezzo più economico tra furgone, camion e bici.

Due viste, sempre affiancate: `supplementi=False` (costo pieno, D5) e `supplementi=True`
(traffico, carburante, fuori orario e notte, applicati in modo simmetrico alle due catene).
"""
from __future__ import annotations

import math

RC_PER_EUP = 2


def _base(p: dict) -> dict:
    """Parametri derivati comuni."""
    pacchi = p["D11"] * (1 + p["D11c"] * (p["D11e"] - 1) / 3)  # corrieri aderenti 1..4
    rc_giorno = pacchi / p["D08b"]
    return dict(
        pacchi_giorno=pacchi,
        rc_giorno=rc_giorno,
        eup_giorno=rc_giorno / RC_PER_EUP,
        funicolare_min=p["D04"] * 1000 / p["C15"] / 60,
        urbano=str(p.get("L04", "bordo città")).startswith("urb"),
    )


def _fisso_adattato(fisso: float, p: dict) -> float:
    """Tariffa oraria fissa corretta per l'utilizzo della flotta (L06, L07, C24)."""
    return fisso * (1 + p["L07"] * (p["C24"] / p["L06"] - 1))


# ---------------------------------------------------------------- camion diretto
def camion_diretto_A(p: dict, supplementi: bool) -> dict:
    """Benchmark A: semirimorchio 40 t pieno, 1 fermata (D06a)."""
    rc = p["D07d"] * p["D06c"]
    km = 2 * p["D04"]
    ore = km / p["X01"] + (p["D06d"] + p["X03"] + p["D06e"]) / 60
    costo = km * p["C21"] + ore * p["C22"]
    if supplementi:
        costo += costo * (p["C08"] + p["C09"]) + ore * p["C22"] * p["C23"] * p["S01"]
    lead = p["D06d"] + p["D04"] / p["X01"] * 60 + p["X03"] + p["D06e"]
    return dict(costo_eup=costo / (rc / RC_PER_EUP), lead_min=lead, km=km, ore=ore)


def camion_diretto_B(p: dict, supplementi: bool, eup_fermata: float | None = None) -> dict:
    """Benchmark B: camion 18 t diesel con più fermate (D06b)."""
    drop = max(0.01, eup_fermata or p["D06g"])
    eup = p["D07a"] * p["D06c"]
    fermate = max(1.0, eup / drop)
    km_citta = fermate * p["D06h"]
    km = 2 * p["D04"] + km_citta
    ore_citta = km_citta / p["X02"] + fermate * (p["X03"] + p["D06i"]) / 60
    ore = 2 * p["D04"] / p["X01"] + ore_citta + p["D06f"] / 60
    costo = km * p["C01"] + ore * p["C02"]
    if supplementi:
        costo += costo * (p["C08"] + p["C09"]) + ore * p["C02"] * p["C23"] * p["S02"]
    lead = p["D06f"] + p["D04"] / p["X01"] * 60 + ore_citta * 60 / 2
    return dict(costo_eup=costo / eup, lead_min=lead, km=km, ore=ore, fermate=fermate)


# ---------------------------------------------------------------- catena hub
def movimentazione_eup(p: dict, supplementi: bool) -> float:
    """Movimenti extra della catena hub (H04, H05, H06) a costo pieno (H01)."""
    costo = (p["H04"] + p["H05"] + p["H06"]) * p["H01"]
    if supplementi:  # notte sul personale hub
        costo *= 1 + p["C23"] * p["H07"] * p["S05"]
    return costo


def spazio_hub_eup(p: dict) -> float:
    """Affitto e personale fisso dell'hub di distribuzione, ripartiti sugli EUP dell'anno."""
    b = _base(p)
    affitto = p["C17"] if b["urbano"] else p["C16"]
    area = max(p["H02"], p["D12a"] * b["eup_giorno"])
    annuo = area * affitto + p["H03"] * p["C20"] * 1900
    return annuo / (b["eup_giorno"] * p["V03"])


def _giro(p, *, var, fisso, velocita, rc_giro, fermate, km, quota_presto, supplementi, strada=True):
    ore = km / velocita + fermate * p["L05"] / 60 + rc_giro * p["D09e"] * 2 / 60
    f = _fisso_adattato(fisso, p)
    costo = km * var + ore * f
    if supplementi:
        costo += (costo * p["C08"] if strada else 0) + ore * f * p["C23"] * quota_presto
    return costo / (rc_giro / RC_PER_EUP), ore


def ultimo_miglio_A(p: dict, supplementi: bool) -> dict:
    """Camion 18 t elettrico pieno dall'hub al deposito, 1 fermata."""
    urb = _base(p)["urbano"]
    dist = p["L01b"] if urb else p["L01a"]
    rc = p["D07e"] * p["D06c"]
    costo, ore = _giro(p, var=p["C03"], fisso=p["C04"], velocita=p["X02"], rc_giro=rc, fermate=1,
                       km=2 * dist, quota_presto=p["S03"], supplementi=supplementi)
    viaggio = dist / p["X02"] * 60 + p["L05"] + rc * p["D09e"]
    return dict(costo_eup=costo, veicolo="camion 18 t elettrico", viaggio_min=viaggio)


def rc_per_microhub(p: dict, n_microhub: int = 16) -> float:
    return _base(p)["rc_giorno"] * p["D11b"] / n_microhub


def ultimo_miglio_B(p: dict, supplementi: bool, eup_fermata: float | None = None) -> dict:
    """Mezzo più economico tra furgone, camion elettrico e bici verso i micro-hub."""
    urb = _base(p)["urbano"]
    dist = p["L02b"] if urb else p["L02a"]
    drop = max(0.01, eup_fermata * RC_PER_EUP if eup_fermata else rc_per_microhub(p))
    mezzi = {
        "furgone elettrico": dict(cap=p["D07f"], var=p["C05"], fisso=p["C06"], vel=p["X02"], strada=True),
        "camion 18 t elettrico": dict(cap=p["D07e"], var=p["C03"], fisso=p["C04"], vel=p["X02"], strada=True),
        "bici cargo": dict(cap=p["D07c"], var=p["D07h"], fisso=p["D07g"], vel=p["X05"], strada=False),
    }
    opzioni = {}
    for nome, m in mezzi.items():
        cap = m["cap"]
        if drop >= cap:  # viaggi pieni dedicati a una fermata
            fermate, rc_giro = 1, cap
        else:
            fermate = max(1, math.floor(cap * p["D06c"] / drop))
            rc_giro = fermate * drop
        km = 2 * dist + (fermate - 1) * p["L03"]
        costo, _ = _giro(p, var=m["var"], fisso=m["fisso"], velocita=m["vel"], rc_giro=rc_giro, fermate=fermate,
                         km=km, quota_presto=p["S04"], supplementi=supplementi, strada=m["strada"])
        viaggio = (dist + (fermate - 1) * p["L03"] / 2) / m["vel"] * 60 + (fermate + 1) / 2 * p["L05"] + rc_giro * p["D09e"]
        opzioni[nome] = dict(costo_eup=costo, fermate=fermate, viaggio_min=viaggio)
    scelto = min(opzioni, key=lambda k: opzioni[k]["costo_eup"])
    return dict(costo_eup=opzioni[scelto]["costo_eup"], veicolo=scelto, viaggio_min=opzioni[scelto]["viaggio_min"],
                opzioni=opzioni, rc_fermata=drop)


def _catena(p, supplementi, ultimo):
    mov = movimentazione_eup(p, supplementi)
    spazio = spazio_hub_eup(p)
    lead = (p["D06d"] + _base(p)["funicolare_min"] + p["D09a"] + p["X04"] + ultimo["viaggio_min"])
    return dict(movimentazione=mov, spazio_hub=spazio, ultimo_miglio=ultimo["costo_eup"],
                costo_eup=mov + spazio + ultimo["costo_eup"], veicolo=ultimo["veicolo"], lead_min=lead)


# ---------------------------------------------------------------- risultati
def calcola(p: dict, supplementi: bool = False, eup_fermata_B: float | None = None) -> dict:
    """Risultato completo per una vista.

    `margine_*` = costo massimo per EUP che la funicolare può avere perché la catena hub
    resti competitiva con il camion diretto. Il margine pesato usa la quota di volume
    verso i micro-hub (D11b): la funicolare è una sola per i due segmenti.
    """
    # Stessi micro-hub per le due catene. Il camion diretto porta solo i pacchi del proprio corriere
    # (volume con 1 corriere); l'hub unisce i corrieri aderenti (D11e): è l'effetto bundling.
    drop_camion = eup_fermata_B or rc_per_microhub({**p, "D11e": 1}) / RC_PER_EUP
    road_A, road_B = camion_diretto_A(p, supplementi), camion_diretto_B(p, supplementi, drop_camion)
    hub_A = _catena(p, supplementi, ultimo_miglio_A(p, supplementi))
    hub_B = _catena(p, supplementi, ultimo_miglio_B(p, supplementi, eup_fermata_B))
    mA, mB = road_A["costo_eup"] - hub_A["costo_eup"], road_B["costo_eup"] - hub_B["costo_eup"]
    q = p["D11b"]
    return dict(
        A=dict(camion=road_A, hub=hub_A, margine=mA),
        B=dict(camion=road_B, hub=hub_B, margine=mB),
        margine_pesato=(1 - q) * mA + q * mB,
        volumi=_base(p),
    )


def curva(p: dict, chiave: str, valori, supplementi: bool = False, misura=lambda r: r["margine_pesato"]):
    """Valori della misura al variare di un parametro del registro."""
    out = []
    for v in valori:
        q = dict(p)
        q[chiave] = v
        out.append(misura(calcola(q, supplementi)))
    return out


def curva_eup_fermata(p: dict, valori, supplementi: bool = False):
    """Margine del segmento B al variare degli EUP per fermata (stesso valore per camion e hub)."""
    return [calcola(p, supplementi, eup_fermata_B=v)["B"]["margine"] for v in valori]


def break_even(f, lo: float, hi: float, tol: float = 1e-3):
    """Zero di una funzione monotona in [lo, hi] per bisezione; None se non cambia segno."""
    flo, fhi = f(lo), f(hi)
    if flo == 0:
        return lo
    if flo * fhi > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(hi - lo) < tol:
            return mid
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def sensibilita(p: dict, intervalli: dict, supplementi: bool = False, misura=lambda r: r["margine_pesato"]):
    """Tornado: misura con ogni parametro al minimo e al massimo del suo intervallo.

    Restituisce righe (id, valore basso, valore alto, misura bassa, misura alta) ordinate per ampiezza.
    """
    base = misura(calcola(p, supplementi))
    righe = []
    for k, (lo, hi) in intervalli.items():
        if k not in p or not isinstance(p[k], (int, float)):
            continue
        out = []
        for v in (lo, hi):
            q = dict(p)
            q[k] = v
            out.append(misura(calcola(q, supplementi)))
        if abs(out[1] - out[0]) > 1e-9:
            righe.append((k, lo, hi, out[0], out[1]))
    righe.sort(key=lambda r: -abs(r[4] - r[3]))
    return base, righe
