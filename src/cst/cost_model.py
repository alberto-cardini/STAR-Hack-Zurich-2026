"""Livello A (docs/01 §6): modello dei costi analitico, istantaneo.

Unità: roll container (RC) per i carichi, EUP per i risultati; 1 EUP = 1 container CST = 2 RC.
Ogni numero viene dal registro (data/ipotesi.csv) tramite `cst.params.parametri()`; gli id
tra parentesi nei commenti sono le righe del registro.

Due segmenti, come i benchmark D6:
- A, depositi: camion pieno contro hub + camion elettrico pieno verso il deposito;
- B, micro-hub: camion con più fermate contro hub + il mezzo più economico tra furgone, camion e bici.

Regole di simmetria tra le due catene:
- stesso tempo per roll container caricato o scaricato (D09e) e stesso tempo fisso per fermata (L05);
- stessa distanza tra micro-hub (L03) e stesso riempimento dei mezzi (D06c);
- stesso indice salariale (H08) su autisti, personale hub e quota personale della movimentazione;
- supplementi (`supplementi=True`) applicati a tutti i tratti su strada di entrambe le catene.
"""
from __future__ import annotations

import math

RC_PER_EUP = 2
N_MICROHUB = 16
CORRIERI = ["Posta", "Planzer", "DPD", "DHL"]


# ---------------------------------------------------------------- derivati comuni
def volumi_corrieri(p: dict) -> list[float]:
    """Pacchi al giorno di ogni corriere aderente (D11e): la Posta (D11) e gli altri in parti uguali (D11c)."""
    n = int(round(p["D11e"]))
    altri = p["D11"] * p["D11c"] / 3
    return [p["D11"]] + [altri] * (n - 1)


def _base(p: dict) -> dict:
    pacchi = sum(volumi_corrieri(p))
    rc_giorno = pacchi / p["D08b"]
    return dict(
        pacchi_giorno=pacchi,
        rc_giorno=rc_giorno,
        eup_giorno=rc_giorno / RC_PER_EUP,
        funicolare_min=p["D04"] * 1000 / p["C15"] / 60,
        urbano=str(p.get("L04", "bordo città")).startswith("urb"),
    )


def _tariffa(fisso: float, p: dict, utilizzo: bool = False) -> float:
    """Tariffa oraria fissa: quota autista scalata dall'indice salariale (H08), quota capitale (L07)
    scalata dall'utilizzo della flotta (C24 / L06) se `utilizzo`."""
    capitale = p["L07"] * (p["C24"] / p["L06"] if utilizzo else 1)
    return fisso * ((1 - p["L07"]) * p["H08"] + capitale)


def _ore_fermata(p: dict, rc: float) -> float:
    """Ore a una fermata: tempo fisso (L05) + scarico per roll container (D09e). Uguale per le due catene."""
    return (p["L05"] + rc * p["D09e"]) / 60


def _ore_carico(p: dict, rc: float) -> float:
    return rc * p["D09e"] / 60


# ---------------------------------------------------------------- camion diretto
def camion_diretto_A(p: dict, supplementi: bool) -> dict:
    """Benchmark A: semirimorchio 40 t pieno, 1 fermata (D06a)."""
    rc = p["D07d"] * p["D06c"]
    km = 2 * p["D04"]
    ore = km / p["X01"] + _ore_carico(p, rc) + _ore_fermata(p, rc)
    f = _tariffa(p["C22"], p)
    costo = km * p["C21"] + ore * f
    if supplementi:
        costo += costo * (p["C08"] + p["C09"]) + ore * f * p["C23"] * p["S01"]
    lead = (_ore_carico(p, rc) + p["D04"] / p["X01"] + _ore_fermata(p, rc)) * 60
    return dict(costo_eup=costo / (rc / RC_PER_EUP), lead_min=lead, km=km, ore=ore)


def camion_diretto_B(p: dict, supplementi: bool, eup_fermata: float) -> dict:
    """Benchmark B: camion 18 t diesel (D06b) dall'autostrada ai micro-hub, fermate di `eup_fermata`."""
    rc_fermata = max(0.02, eup_fermata * RC_PER_EUP)
    rc = p["D07a"] * RC_PER_EUP * p["D06c"]
    fermate = max(1.0, rc / rc_fermata)
    rc_giro = min(rc, fermate * rc_fermata)
    km_citta = 2 * p["L08"] + (fermate - 1) * p["L03"]
    km = 2 * p["D04"] + km_citta
    ore_citta = km_citta / p["X02"] + fermate * _ore_fermata(p, rc_giro / fermate)
    ore = 2 * p["D04"] / p["X01"] + ore_citta + _ore_carico(p, rc_giro)
    f = _tariffa(p["C02"], p)
    costo = km * p["C01"] + ore * f
    if supplementi:
        costo += costo * (p["C08"] + p["C09"]) + ore * f * p["C23"] * p["S02"]
    lead = (_ore_carico(p, rc_giro) + p["D04"] / p["X01"] + ore_citta / 2) * 60
    return dict(costo_eup=costo / (rc_giro / RC_PER_EUP), lead_min=lead, km=km, ore=ore, fermate=fermate)


def camion_diretto_B_corrieri(p: dict, supplementi: bool, eup_fermata: float | None = None) -> dict:
    """Camion diretto B pesato sui corrieri aderenti: ognuno consegna solo i propri pacchi,
    quindi le sue fermate sono più piccole di quelle dell'hub. Con `eup_fermata` tutti usano quel valore."""
    vols = volumi_corrieri(p)
    righe = []
    for v in vols:
        drop = eup_fermata or v / p["D08b"] * p["D11b"] / N_MICROHUB / RC_PER_EUP
        righe.append((v, camion_diretto_B(p, supplementi, drop)))
    tot = sum(v for v, _ in righe)
    media = lambda k: sum(v * r[k] for v, r in righe) / tot  # noqa: E731
    return dict(costo_eup=media("costo_eup"), lead_min=media("lead_min"), fermate=righe[0][1]["fermate"],
                per_corriere={CORRIERI[i]: r["costo_eup"] for i, (_, r) in enumerate(righe)})


# ---------------------------------------------------------------- catena hub
def movimentazione_eup(p: dict, supplementi: bool) -> float:
    """Movimenti extra della catena hub (H04, H05, H06) a costo pieno (H01); quota personale (H07) × salario (H08)."""
    costo = (p["H04"] + p["H05"] + p["H06"]) * p["H01"] * (1 + p["H07"] * (p["H08"] - 1))
    if supplementi:  # notte sul personale hub
        costo *= 1 + p["C23"] * p["H07"] * p["S05"]
    return costo


def spazio_hub_eup(p: dict) -> float:
    """Affitto e personale fisso dell'hub di distribuzione, ripartiti sugli EUP dell'anno."""
    b = _base(p)
    affitto = p["C17"] if b["urbano"] else p["C16"]
    area = max(p["H02"], p["D12a"] * b["eup_giorno"])
    annuo = area * affitto + p["H03"] * p["C20"] * p["H08"] * 1900
    return annuo / (b["eup_giorno"] * p["V03"])


def _giro_hub(p, *, var, fisso, velocita, rc_giro, fermate, km, quota_presto, supplementi, strada=True):
    ore = km / velocita + fermate * _ore_fermata(p, rc_giro / fermate) + _ore_carico(p, rc_giro)
    f = _tariffa(fisso, p, utilizzo=True)
    costo = km * var + ore * f
    if supplementi:
        costo += (costo * p["C08"] if strada else 0) + ore * f * p["C23"] * quota_presto
    return costo / (rc_giro / RC_PER_EUP)


def ultimo_miglio_A(p: dict, supplementi: bool) -> dict:
    """Camion 18 t elettrico pieno dall'hub al deposito, 1 fermata."""
    dist = p["L01b"] if _base(p)["urbano"] else p["L01a"]
    rc = p["D07e"] * p["D06c"]
    costo = _giro_hub(p, var=p["C03"], fisso=p["C04"], velocita=p["X02"], rc_giro=rc, fermate=1,
                      km=2 * dist, quota_presto=p["S03"], supplementi=supplementi)
    viaggio = (_ore_carico(p, rc) + dist / p["X02"] + _ore_fermata(p, rc)) * 60
    return dict(costo_eup=costo, veicolo="camion 18 t elettrico", viaggio_min=viaggio)


def eup_per_microhub(p: dict) -> float:
    """EUP al giorno per micro-hub con tutti i corrieri aderenti: la fermata dell'hub."""
    return _base(p)["rc_giorno"] * p["D11b"] / N_MICROHUB / RC_PER_EUP


def ultimo_miglio_B(p: dict, supplementi: bool, eup_fermata: float | None = None) -> dict:
    """Mezzo più economico tra furgone, camion elettrico e bici verso i micro-hub."""
    dist = p["L02b"] if _base(p)["urbano"] else p["L02a"]
    drop = max(0.02, (eup_fermata or eup_per_microhub(p)) * RC_PER_EUP)
    mezzi = {
        "furgone elettrico": dict(cap=p["D07f"], var=p["C05"], fisso=p["C06"], vel=p["X02"], strada=True),
        "camion 18 t elettrico": dict(cap=p["D07e"], var=p["C03"], fisso=p["C04"], vel=p["X02"], strada=True),
        "bici cargo": dict(cap=p["D07c"], var=p["D07h"], fisso=p["D07g"], vel=p["X05"], strada=False),
    }
    opzioni = {}
    for nome, m in mezzi.items():
        cap = m["cap"] * p["D06c"]
        if drop >= cap:  # viaggi pieni dedicati a una fermata
            fermate, rc_giro = 1, cap
        else:
            fermate = max(1, math.floor(cap / drop))
            rc_giro = fermate * drop
        km = 2 * dist + (fermate - 1) * p["L03"]
        costo = _giro_hub(p, var=m["var"], fisso=m["fisso"], velocita=m["vel"], rc_giro=rc_giro, fermate=fermate,
                          km=km, quota_presto=p["S04"], supplementi=supplementi, strada=m["strada"])
        viaggio = (_ore_carico(p, rc_giro) + (dist + (fermate - 1) * p["L03"] / 2) / m["vel"]
                   + (fermate + 1) / 2 * _ore_fermata(p, rc_giro / fermate)) * 60
        opzioni[nome] = dict(costo_eup=costo, fermate=fermate, viaggio_min=viaggio)
    scelto = min(opzioni, key=lambda k: opzioni[k]["costo_eup"])
    return dict(costo_eup=opzioni[scelto]["costo_eup"], veicolo=scelto, viaggio_min=opzioni[scelto]["viaggio_min"],
                opzioni=opzioni, eup_fermata=drop / RC_PER_EUP)


def _catena(p, supplementi, ultimo):
    mov = movimentazione_eup(p, supplementi)
    spazio = spazio_hub_eup(p)
    # carico del container al consolidamento (stesso tempo del camion) + funicolare + scarico + attesa + ultimo miglio
    lead = p["D09a"] + _base(p)["funicolare_min"] + p["D09a"] + p["X04"] + ultimo["viaggio_min"]
    return dict(movimentazione=mov, spazio_hub=spazio, ultimo_miglio=ultimo["costo_eup"],
                costo_eup=mov + spazio + ultimo["costo_eup"], veicolo=ultimo["veicolo"], lead_min=lead)


# ---------------------------------------------------------------- risultati
def calcola(p: dict, supplementi: bool = False, eup_fermata_B: float | None = None,
            costo_lm_B: float | None = None) -> dict:
    """Risultato completo per una vista.

    `margine_*` = costo massimo per EUP che la funicolare può avere perché la catena hub
    resti competitiva con il camion diretto. Il margine pesato usa la quota di volume
    verso i micro-hub (D11b): la funicolare è una sola per i due segmenti.
    Con `eup_fermata_B` camion e hub usano la stessa fermata (per il break-even sui pallet per fermata).
    Con `costo_lm_B` l'ultimo miglio B usa il costo per EUP dei giri reali (routing.risolvi) invece della stima analitica.
    """
    road_A = camion_diretto_A(p, supplementi)
    road_B = camion_diretto_B_corrieri(p, supplementi, eup_fermata_B)
    hub_A = _catena(p, supplementi, ultimo_miglio_A(p, supplementi))
    lm_B = ultimo_miglio_B(p, supplementi, eup_fermata_B)
    if costo_lm_B is not None:
        lm_B = {**lm_B, "costo_eup": costo_lm_B, "veicolo": "giri OR-Tools"}
    hub_B = _catena(p, supplementi, lm_B)
    mA, mB = road_A["costo_eup"] - hub_A["costo_eup"], road_B["costo_eup"] - hub_B["costo_eup"]
    q = p["D11b"]
    return dict(
        A=dict(camion=road_A, hub=hub_A, margine=mA),
        B=dict(camion=road_B, hub=hub_B, margine=mB, eup_fermata_hub=eup_per_microhub(p)),
        margine_pesato=(1 - q) * mA + q * mB,
        volumi=_base(p),
    )


def curva(p: dict, chiave: str, valori, supplementi: bool = False, misura=lambda r: r["margine_pesato"]):
    """Valori della misura al variare di un parametro del registro."""
    return [misura(calcola({**p, chiave: v}, supplementi)) for v in valori]


def curva_eup_fermata(p: dict, valori, supplementi: bool = False):
    """Margine del segmento B al variare degli EUP per fermata (stesso valore per camion e hub)."""
    return [calcola(p, supplementi, eup_fermata_B=v)["B"]["margine"] for v in valori]


def break_even(f, lo: float, hi: float, tol: float = 1e-3):
    """Zero di una funzione in [lo, hi] per bisezione; None se agli estremi ha lo stesso segno."""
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

    Restituisce (base, righe) con righe (id, valore basso, valore alto, misura bassa, misura alta) per ampiezza.
    """
    base = misura(calcola(p, supplementi))
    righe = []
    for k, (lo, hi) in intervalli.items():
        if k not in p or not isinstance(p[k], (int, float)):
            continue
        a, b = (misura(calcola({**p, k: v}, supplementi)) for v in (lo, hi))
        if abs(b - a) > 1e-9:
            righe.append((k, lo, hi, a, b))
    righe.sort(key=lambda r: -abs(r[4] - r[3]))
    return base, righe
