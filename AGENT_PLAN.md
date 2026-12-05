# CST case: plan for four agents

Written 2026-12-05 from the repo snapshot (`work/01_data`, `02_scenarios` S0/S1/S2, `03_locations`,
`04_validation`, `05_products`, `06_network`, `modello1`) plus the findings in `FINDINGS.md`
(research threads run separately; most numbers there are estimates and carry their own caveats).

## Where the work stands

- Three hub designs are modelled and location-tested (S0 no hub, S1 one hub, S2 two hubs), two of
  them independently validated.
- `modello1` is the newest engine (OR-Tools, cost basis) and currently runs pharmacies only:
  max main haul about +47 CHF/EUP with one wholesaler, +26 / +15 with two / three; hub lead time
  178 min vs road 109 min.
- `06_network` puts six product flows on one hub and has a partner demo.
- Missing against the handbook: one headline result, a jury-ready interactive cost model, the
  willingness-to-pay matrix, the pilot, the pitch.

## Rules for all four agents

1. **One engine.** `work/modello1/model` is the engine. Nobody edits it except Agent 1. Others
   import it and put overrides in their own folder.
2. **One results table.** Every number that goes on a slide comes from `results/headline.json`,
   written by Agent 1. No agent quotes a number from an older scenario folder.
3. Every input tagged [CST] with sheet and cell, or [ASS] with source or reasoning. No CST value
   typed by hand. Keep the repo private.
4. Negative results are reported, with the number.
5. **Token discipline.** Read only the files named in your task. Do not re-read the repo. Write
   results to files, return at most 15 lines. Stop when the acceptance check passes. Run agents
   one or two at a time, not all four at once, if the account has a usage limit.

## Agent 1: engine, fair benchmark, headline numbers

Read: `modello1/model/*`, `modello1/HANDOVER.md`, `04_validation/*/VALIDATION.md` (issue tables only),
`FINDINGS.md` sections W01, W03, W08, W14.

Do:
1. Road benchmark variants, all reported side by side: (a) direct from the consolidation hub
   with dedicated vehicles; (b) the same with well-filled vehicles (cost per EUP of a full
   vehicle); (c) today's real network for that product (for pharma: truck to the Regensdorf
   platform, vans from there). The headline uses the cheapest feasible one.
2. Night rule by goods type: fresh food with at least 75% of load volume is exempt from the
   night ban (VRV Art. 91a); everything else is banned 22:00-05:00 over 3.5 t. A vehicle that
   may drive at night takes the cheaper of early and late departure.
3. Fixed hub cost: minimum staffing and fixed area spread over the hub's daily volume, and a
   switch "drivers do the handling".
4. Fleet utilisation: hours per vehicle per day across all waves; idle driver time if a minimum
   shift is paid.
5. Check for the partial-last-tour error (a part-empty tour charged as a full one).
6. Write `results/headline.json`: per product and per hub site, road (a/b/c), chain excl. main
   haul with breakdown, max main haul, lead times, fleet, and a low/base/high range.

Done when: tests pass; a later deadline or a larger vehicle never makes the road dearer; the
headline file exists and the pharmacy case is reproduced or the difference is explained.

## Agent 2: the whole day and the line's capacity

Read: `06_network/README.md`, `net_model.py`, `results/network.json`; `FINDINGS.md` sections W08
(utilisation), W09, W10, W13.

Do:
1. A 24-hour plan on one hub: waves by hour (early non-exempt store supply, pharmacy waves,
   daytime small drops and parcels, evening pre-loading, returns and empties outbound).
2. Per hour: containers on the line in each direction, hub staff, vehicles in use. Show the
   share of the 1,800 per hour actually used and say plainly how small it is for one city area.
3. Two-tier main-haul price: max main haul for peak waves vs off-peak waves. Off-peak freight
   can only bear a low price, but uses capacity that would otherwise run empty.
4. Effect of the full day on cost per EUP of the peak wave (fleet and staff fixed cost spread).
5. Which daytime flows are worth adding and which are not, each with a number.

Done when: one chart (line occupancy and fleet use over 24 h) and one table (wave, product, EUP,
max main haul, beats truck yes/no) are written from Agent 1's engine.

## Agent 3: the jury demo

Read: `06_network/demo/index.html`, `05_products/K1_ALTSTADT/demo/index.html`,
`results/headline.json` once it exists.

Do:
1. One interactive cost model, offline: the jury changes pallets per stop, hourly wage, daily
   volume, distance, hub site, main-haul price, and sees cost per EUP for both chains at once.
2. A cost breakdown per chain with every bar tagged [CST] or [ASS], and the reason the road
   option wins or fails (window, capacity, night ban).
3. The routing view on real Zurich stops (already in the engine): tours on a map, clock times.
4. A spreadsheet fallback with live formulas for jurors who prefer Excel.
5. A test that the demo's headline equals the engine for the default case and after one slider
   change. A recorded run as backup.

Done when: it starts with one command, works without internet, and a slider change updates the
number in under a second.

## Agent 4: business case, pilot, pitch

Read: `docs/pharma_mentor_brief.md`, `FINDINGS.md` sections W05, W06, W07, W12, and
`results/headline.json`.

Do:
1. Willingness-to-pay matrix per segment: who pays (shipper), who benefits (receiver), CHF per
   EUP low/mid/high, evidence vs judgement. Do not add an early-delivery premium on top of the
   model: it is already in the road benchmark.
2. Extra revenue with rough sizing: returns, load-carrier pooling, hub space, city services.
3. Pilot: where, 13 weeks, cost, partners, KPIs, success criteria. The funicular does not exist,
   so say what stands in for it and which goods that restricts the pilot to.
4. Public benefit in figures a city can use, including the honest counter-effect (more van
   movements) and how much of the benefit falls inside the city.
5. Pitch in the handbook's order, with a page of expected jury questions and answers.

Done when: every number on the slides traces to `headline.json` or to a cited source.

## Things to think about to make it better

1. **Is the road benchmark what the customer does today?** Pharma wholesalers, parcel carriers
   and retailers already run two-stage networks with platforms near the city. Against a direct
   truck from 50 km the chain looks far better than against the real network. The pharma brief
   already compares with Regensdorf; do the same everywhere.
2. **Lead time.** The pharmacy chain is slower (178 vs 109 min). The handbook asks for cost
   and time. Either show where the chain is faster (goods arriving at night, earlier first
   drop) or say the product is frequency, not speed, and prove the frequency value.
3. **The frequency value is the whole pharma case** (CHF 5k / 12k / 25k per pharmacy is an
   assumption). Get one real number from a mentor or a pharmacist, or show the break-even value.
4. **More wholesalers make it worse** (+47, +26, +15), because the road improves faster. That
   is the opposite of the bundling story the handbook asks for. Explain it or find the flow
   where bundling helps.
5. **Small hubs cannot carry their own staff.** At 50 EUP a day, fixed staffing can cost more
   than the whole margin. Volume across products, or drivers doing the handling, decides it.
6. **Night work is our constraint, not only the truck's.** Vans may drive at night, but drivers
   and hub staff working before 05:00 need a night-work permit.
7. **Fresh food is exempt from the night ban.** Any argument built on "the truck cannot start
   before 05:00" holds only for non-fresh or mixed loads.
8. **Hub sites.** The City of Zurich formally objected in 2024 to CST hubs at Herdern,
   Albisrieden and Oerlikon. Site tests near housing flag night noise. Say what the pilot uses.
9. **CST's own status.** Public sources say the tunnel was put on hold in September 2025 and
   CST turned to city logistics. Ask the mentors what is current before the pitch assumes it.
10. **Load carrier.** A unit on wheels that is never broken down removes handling cost that
    faster handling cannot. Check it against pharmacy totes and parcel roll containers.
11. **Cold chain and GDP for pharma.** Is the CST container temperature-controlled? If not,
    passive boxes are a cost and a qualification question.
12. **Ranges, not points.** Solver noise is about ±4 CHF/EUP and results jump when the road
    needs one more vehicle. Quote a range and the conditions.
13. **One story.** The repo holds parcels, pharmacies, food, three hub designs and a network.
    The pitch needs one lead product, one site, one number, with the rest as "we checked".

## Questions for the mentors (shortest list that changes the work)

1. What is CST's current plan and timeline, and where would the Zurich hub be?
2. Is the container temperature-controlled, and what are its inner dimensions and weight limit?
3. Which road benchmark do you want: direct truck from the consolidation hub, or today's network?
4. Can hubs and the line run at night?
5. Has CST spoken to a pharma wholesaler or to Swiss Post about a pilot?
