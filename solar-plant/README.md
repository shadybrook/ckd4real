# Solar plant study — site, cost, yield, grid sale, build-vs-buy

*Dec 2026. Model: [`sim.py`](sim.py) (`python3 sim.py --budget 10 --site jodhpur --mount hsat`).*
*All irradiance is monthly climatology. Before spending money, rerun with PVGIS / NSRDB-India / Solargis TMY data for the actual plot.*

---

## 1. Recommendation in one paragraph

With **₹10 crore**, build a **~2 MWac / 2.6 MWp ground-mount plant under PM-KUSUM Component A** on leased farmland
**within 5 km of a 33/11 kV substation in western Rajasthan** (Jodhpur, Bikaner or Barmer belt). Sell all of the power to the DISCOM at the
pre-fixed **₹3.04/kWh for 25 years**. Expected output is about **4.8 GWh/yr** with fixed tilt, or about 5.0 GWh/yr with a single-axis tracker.
That is roughly **₹1.5 crore/yr** of revenue at a **12–14% equity IRR**, rising to about 15% if you do the EPC yourself. KUSUM-A is the only
grid-sale route designed for a newcomer: no auction against Adani, and no 50 MW minimum.

## 2. Site comparison (1 MWac / 1.35 MWp, fixed tilt, EPC, DCR modules)

| Site | POA kWh/m²/yr | kWh/kWp | GWh/yr | CUF (AC) | Tariff ₹/kWh | LCOE ₹/kWh | Equity IRR |
|---|---|---|---|---|---|---|---|
| **Jodhpur/Bhadla, RJ** | 2302 | **1868** | 2.52 | 28.8% | 3.04 | 2.91 | **11.3%** |
| Bhuj/Khavda, GJ | 2250 | 1827 | 2.47 | 28.2% | 2.95 | 2.97 | 9.8% |
| Pavagada, KA | 2045 | 1701 | 2.30 | 26.2% | 3.00* | 3.19 | 8.3% |
| Solapur, MH | 2089 | 1728 | 2.33 | 26.6% | 2.83 (MSKVY 2.0 avg) | 3.15 | 7.2% |
| Rewa, MP | 2011 | 1677 | 2.26 | 25.8% | 3.00* | 3.24 | 7.9% |

\*assumed; check the state regulator's current KUSUM-A order.

The western Thar has India's best sun, a regulator-fixed tariff, cheap dry land, and automatic land conversion for solar.
The costs are dust, 48 °C summers, and transmission congestion. Maharashtra works, but the MSKVY tariff (₹2.24–2.90 in the Aug 2026 round) is the thinnest.

## 3. What a budget buys (Jodhpur, DCR TOPCon bifacial, DC/AC 1.35, 3 km 11 kV line, 70:30 debt at 10%)

| Budget | Mount | Size | Year-1 GWh | Revenue y1 | LCOE | Equity IRR | Payback |
|---|---|---|---|---|---|---|---|
| ₹5 cr | fixed | 0.91 MWac / 1.23 MWp | ~2.3 | ~₹0.70 cr | ~₹2.9 | ~11% | 8 yr |
| **₹10 cr** | fixed | **1.90 MWac / 2.56 MWp** | **4.79** | **₹1.46 cr** | ₹2.82 | 12.2% | 8 yr |
| ₹10 cr | HSAT tracker | 1.76 MWac / 2.38 MWp | 5.03 | ₹1.53 cr | ₹2.67 | 14.0% | 8 yr |
| ₹25 cr | fixed | 4.9 MWac / 6.6 MWp | ~12.3 | ~₹3.7 cr | ~₹2.75 | ~13% | 7–8 yr |

(KUSUM-A caps a plant at 2 MW. Anything bigger means open access, merchant sale, or several SPVs. See §6.)

**Where ₹10 crore goes** (fixed tilt): modules 61%, EPC margin 9%, mounting 7%, AC side and transformer 5%, DC BOS 4%,
inverters 4%, evacuation line 4%, civil/SCADA 3%, pre-operative costs 3%.
**Capex ≈ ₹3.9 crore/MWp (₹5.3 crore/MWac).** That sits above the ~₹3.5 crore/MW utility benchmark because small plants pay retail for DCR modules.

**Sensitivities that actually matter:**
- **Module price.** Each ₹2/Wp moves equity IRR by about 1.7 points (₹20/Wp → 15.9%, ₹28/Wp → 9.5%). Post-ALMM-II DCR prices are volatile.
- **Self-EPC.** Same ₹10 crore buys 2.10 MWac instead of 1.90, and equity IRR goes from **12.2% to 15.2%**.
- **Debt.** At 70:30 and 10 years, minimum DSCR is about 1.04, which is too thin for a bank. Use 65:35 or a 15-year IREDA loan to reach DSCR ≥ 1.2.

## 4. Indian vendors (all must be on ALMM)

- **Modules (ALMM List-I) with cells on List-II, mandatory since 1 Jun 2026:** Waaree, Adani Solar (Mundra), Premier Energies, Vikram Solar,
  Tata Power Solar, Reliance (HJT), ReNew, Emmvee, Goldi, Rayzon, Saatvik. Buy **n-type TOPCon bifacial, glass-glass, 580–620 Wp,
  ~22.5–23% efficiency**, with a 30-year linear warranty and 0.4%/yr degradation. Get three quotes and insist on the ALMM-II cell certificate on the invoice.
- **Inverters:** string inverters of 250–350 kW from makers with Indian plants (Polycab, Waaree, Delta India, Hitachi Hi-Rel, Sungrow India, Havells).
- **Transformers, switchgear, cables:** Indian makers are plentiful and BIS-certified (Voltamp, Kirloskar, Siemens/ABB India, Polycab/KEI/Havells cables).
- **Trackers and structures:** local hot-dip galvanised fabricators, or Indian tracker vendors.

## 5. How the big parks did it

| Park | Size | Built | Wafer / module tech | Problem → solution | Cost then (est.) | Same today (est.) |
|---|---|---|---|---|---|---|
| **Bhadla**, Jodhpur RJ | ~2.25 GW, ~14,000 acres | 2015–20 | p-type poly and mono-PERC, 156–158 mm (M0–M2) wafers, 72-cell 320–370 Wp, ~17–19% | Dust storms (up to 40% loss) → **waterless robots cleaning nightly** (Ecoppia, ~2,000 robots on SB Energy's blocks). Heat → derating and ventilated layouts. Grid congestion and the Great Indian Bustard line ruling → evacuation delays. Record **₹2.44/kWh** bid in 2017 | ~₹4.5–5.5 cr/MW | ~₹8,000–10,000 cr |
| **Pavagada**, Tumakuru KA | ~2.05 GW, ~13,000 acres | 2016–19 | Same era, mostly poly/PERC | Drought-hit land, no acquisition → **leased from ~2,300 farmers** at about ₹21,000/acre/yr with escalation. State JV (KSPDCL) builds the shared substations. Robots on Fortum's blocks | ~₹5–6 cr/MW | ~₹7,000–9,000 cr |
| **Rewa**, MP | 750 MW (3 × 250) | 2017–18 | Mono/poly PERC | DISCOM payment risk → **three-layer payment security** (LC, state fund, state guarantee) with World Bank/IFC structuring. **Delhi Metro** as a 24% offtaker. First tariff with escalation: ₹2.97 + ₹0.05/yr | ~₹6 cr/MW | ~₹2,700–3,400 cr |
| **Khavda**, Kutch GJ (Adani) | 30 GW target, 538 km², ~9.4 GW live by Mar 2026 | 2023–29 | **n-type TOPCon bifacial from Adani's own Mundra fab** on M10/G12-class wafers, 580–700+ Wp, ~22–23%, on **HSAT trackers** | Remote salt desert with no water → **100% waterless robots**, a worker township and dedicated evacuation lines. Vertical integration (own wafers, cells and modules) is their cost moat | n/a (US$1.36 bn debt tranche disclosed) | ~₹3.5–4.5 cr/MW for solar |

The "today" figures apply the 2026 utility benchmark of ₹3.5–4.5 crore/MW from the CTUIL advisory and the SJVN Bikaner project. They are estimates, not disclosed numbers.

**Technology shift in one line:** from p-type multicrystalline 156 mm wafers at 17% efficiency and ~330 W per panel, to n-type TOPCon/HJT on 182–210 mm wafers
at 23% and ~600–700 W per panel, bifacial on trackers. India still imports most of its wafers. Domestic ingot-and-wafer production (Adani, Reliance, Waaree under PLI) is only now ramping up.

## 6. Subsidies and selling power to the grid

**Money from the government (check every figure against the current state order):**
- **PM-KUSUM-A:** no capital subsidy for you. The incentive is a **25-year PPA at a pre-fixed tariff** (Rajasthan ₹3.04, Gujarat ₹2.95, Jharkhand ₹3.09).
  The DISCOM gets ₹0.40/unit as a performance incentive, which is why it wants your power. **The scheme was due to end in March 2026, with extensions for
  signed PPAs. Confirm a 2026–27 window is open (or a "KUSUM 2.0") before buying anything.**
- **PM-KUSUM-C / feeder-level solarisation (MSKVY 2.0 in Maharashtra):** central assistance of about ₹1.05 crore/MW has applied (verify current terms).
  It uses competitive bidding, and tariffs are falling.
- **Tax:** accelerated depreciation for solar plants owned by a company (40% WDV, a big year-1 tax shield). GST on modules and systems was cut to 5% (2025).
- **State RE policies** (e.g. Rajasthan 2023): electricity-duty and stamp-duty waivers, and deemed land conversion.
- **PM Surya Ghar:** residential rooftop only, ₹78,000 for 3 kW. Not relevant to a power plant.

**Routes to sell power, easiest first:**
1. **KUSUM-A to the DISCOM** (0.5–2 MW).
   1. The state nodal agency (RRECL in Rajasthan, GUVNL/GEDA in Gujarat) publishes substations with spare capacity.
   2. You apply in its window as a farmer or FPO, or as a developer with a registered land lease.
   3. You receive an LoA, then sign a **25-year PPA**.
   4. You raise the loan (IREDA, SBI, banks with NABARD links).
   5. You get **CEIG** electrical-safety approval of drawings and site, the connectivity agreement, and ABT metering.
   6. You must reach COD in about 9–12 months, or LD penalties start.
   7. You bill the DISCOM monthly.

   **Difficulty:** moderate. The paperwork is fine. The pain is substation capacity, DISCOM payment delays (better since the 2022 Late Payment Surcharge Rules), and ALMM-II module supply.
2. **Green open access to a factory or commercial buyer:** a better price (₹3.5–4.5 delivered), but you must find the buyer, any consumer ≥ 100 kW can buy, and you pay
   wheeling, banking and scheduling charges. You need a solid buyer contract for the bank.
3. **Merchant sale on IEX (Green Day-Ahead Market):** needs STU connectivity and a trading licensee, prices swing, and banks dislike it.
4. **SECI/NTPC auctions:** 50 MW minimum, a race to ₹2.5/kWh against giants. Not for year one.

## 7. What we should build in-house vs buy

We build flight computers, not wafer fabs. Silicon doesn't respond to clever firmware. About 65% of capex (modules and transformers) is a commodity that
**must be certified** (ALMM, BIS, CEA, CEIG) before a DISCOM will connect you. So aim the engineering at **yield and O&M**, where our skills compound.

| Item | Share of capex | Verdict | Why |
|---|---|---|---|
| Wafers / cells / modules | ~60% | **Buy** | A fab costs thousands of crore, and ALMM-I/II listing is mandatory. Home-made modules are legally unusable. |
| Grid-tie inverter | ~4% | **Buy** (maybe a product later) | CEA connectivity standards, IEC 62109, IS 16221, LVRT/anti-islanding type tests, BIS registration. The DISCOM won't sign off on a prototype. |
| 11 kV power transformer | ~3% | **Buy** | IS 1180/2026 type and impulse tests, CRGO core, vacuum drying, CEIG. Saving ₹10 lakh isn't worth the 11 kV risk. |
| **EPC (design, procurement, construction management)** | ~9% margin | **Do ourselves** | The single biggest lever: +3 IRR points in the sim. Hire a licensed electrical contractor for HT work and CEIG sign-off. |
| **SCADA / datalogger / string monitoring** | ~1–2% | **Build** | Our STM32 + CAN/RS-485 + telemetry stack applies directly: Modbus to inverters, Hall-sensor string boards in combiner boxes, LoRa/4G uplink. You own the data, and string faults are caught in hours instead of months. |
| **Waterless cleaning robot** | ~3–5% (₹12–20 lakh/MWp bought) | **Build** | A brushed rail robot with BLDC drive, battery plus small PV, and edge sensing is mechatronics we already know. At 0.3–0.5%/day soiling in the Thar, it pays back fastest. |
| **Single-axis tracker controller** | controller small, tracker ~13% | **Build controller, local fab for steel** | Sun-position math plus inclinometer plus slew drive plus backtracking plus wind stow is attitude control with a 25-year mission. It turns +12% yield from a premium buy into something cheap. |
| Weather station | <1% | **Build logger, buy sensors** | Buy a calibrated ISO 9060 pyranometer (needed for PR claims). Build everything around it. |
| Drone IR inspection | O&M | **Build** | We already fly quads. Add a thermal camera and spot hotspots and PID across the whole plant in an afternoon. |
| Forecasting / scheduling / PR analytics | O&M | **Build** | Software only. Extend `sim.py` into a plant digital twin, since DSM penalties need day-ahead forecasts. |

Realistic saving from all the in-house work: **~10–15% of capex plus 2–4% more energy every year**. That beats squeezing transformer prices.

## 7b. Case: ₹5 crore in Maharashtra (Solapur-class site)

Model: Solapur climatology, 1,728 kWh/kWp fixed and about 1,930 with a tracker. DC/AC is 1.35 and the line to the substation is 3 km unless noted. Debt is 70:30 at 10% over 10 years unless noted.

| Who buys the power | Mount | Build | Size | GWh/yr | Revenue y1 | Equity IRR | Payback | Min DSCR |
|---|---|---|---|---|---|---|---|---|
| MSEDCL via MSKVY 2.0 @ ₹2.83 | fixed | EPC | 0.91 MWac / 1.23 MWp | 2.12 | ₹0.60 cr | 7.1% | 10 yr | 0.84 ✗ |
| MSEDCL via MSKVY 2.0 @ ₹2.83 | fixed | self | 1.01 / 1.36 | 2.35 | ₹0.67 cr | 9.4% | 9 yr | 0.93 ✗ |
| MSEDCL via MSKVY 2.0 @ ₹2.83 | HSAT | self | 0.94 / 1.26 | 2.43 | ₹0.69 cr | 10.4% | 9 yr | 0.97 ✗ |
| MSEDCL @ ₹3.08 (earlier rounds) | HSAT | self | 0.94 / 1.26 | 2.43 | ₹0.75 cr | 13.0% | 8 yr | 1.07 |
| **Factory via open access / group captive @ ₹4.50** | fixed | self | 1.01 / 1.36 | 2.35 | **₹1.06 cr** | **28%** | **6 yr** | 1.59 ✓ |
| **Factory via open access / group captive @ ₹4.50** | HSAT | self | 0.94 / 1.26 | 2.43 | ₹1.09 cr | 30% | 6 yr | 1.66 ✓ |

Fixing the financing for the MSEDCL route (fixed tilt, self-EPC, 65:35, 15-year IREDA loan) gives equity IRR 9.2% and DSCR 1.15. With the line cut to 1 km it gives 10.7% and DSCR 1.21.
**The break-even tariff for a 12% equity IRR is about ₹3.10/kWh.** The latest MSKVY round cleared at ₹2.24–2.90, so selling to MSEDCL at ₹5 crore scale is marginal.

**Verdict for Maharashtra:** don't sell to MSEDCL. Sell to a factory.
- Maharashtra's industrial grid tariff is among India's highest, around ₹9–10/kWh all-in for HT industry.
- A buyer paying you ₹4.5/kWh, plus roughly ₹2–3 of open-access charges (wheeling, transmission, surcharges, banking), still saves ₹2–3/kWh. That is why C&I open access works in Maharashtra.
- **Group captive** makes it better: the buyer holds ≥26% of the plant SPV's equity and consumes ≥51% of the output. This typically waives the cross-subsidy and additional surcharge, the two biggest charges. Have a lawyer check it against the current MERC Green Energy Open Access regulations.
- About 1 MW of plant needs a buyer drawing roughly 1 MW in the daytime, for example a mid-size MIDC unit in Solapur, Pune, Chakan or Aurangabad. Look in Marathwada and Solapur for cheap dry land near a substation.
- Risks:
  - The buyer's credit: get a 10–15-year PPA, a letter of credit, and take-or-pay terms.
  - MERC resets the open-access charges every year: model ₹1/kWh worse as a stress case.
  - Banking limits: daytime-only solar matches a single-shift factory best.
- Process: register the SPV → sign the PPA and shareholding agreement with the buyer → apply to MSEDCL/MSETCL for connectivity and open-access approval through the GEOA portal → CEIG approval → build → meter and settle monthly.
  It takes more paperwork than KUSUM, but the bank will lend on a good buyer.

## 7c. Easiest states for a newcomer to sell straight to the state (Dec 2026)

This is the route with no buyer hunting: a fixed tariff for 25 years with the state DISCOM. The model assumes fixed tilt, self-EPC, a 65:35 loan at 10% over 15 years, and a 1–2 km line.

| State / scheme | Size allowed | Tariff | Open now? | 0.5 MW: capex / your equity / equity IRR | 1 MW: capex / equity / IRR |
|---|---|---|---|---|---|
| **Rajasthan, PM-KUSUM-A** | 0.5–2 MW, ≤5 km from a 33/11 kV substation | ₹3.04 fixed (RERC cap) | **No.** Phase 1 is closed to new applicants. Only PPAs signed by Dec 2025 can still build (financial close 31 Dec 2026, COD Mar 2027). **KUSUM 2.0** (₹50,000 cr, FY27–31) was announced in the 2026-27 budget but is **not yet notified** | ₹2.4 cr / ₹0.85 cr / **15.6%** | ₹4.7 cr / ₹1.65 cr / 16.5% |
| **Gujarat, small-scale distributed solar** | 0.5–4 MW, **anyone can apply** (individual or company), sale to GUVNL/DISCOMs | GUVNL's recent auction average (₹2.30–2.66) **+ ₹0.20**, fixed for 25 years → ~₹2.50–2.86 | **Yes**, a standing optional scheme (GERC Order 6 of 2024) | ₹2.4 cr / ₹0.85 cr / 10.9% @ ₹2.75 | ₹4.7 cr / ₹1.65 cr / 13.1% @ ₹2.86 |
| Maharashtra, MSKVY 2.0 | 0.5–25 MW clusters near substations | Competitive bid, last round ₹2.24–2.90 | Rounds open from time to time; you bid against big developers | — | ₹4.7 cr / ₹1.65 cr / 10.7% @ ₹2.83 |
| Madhya Pradesh / Uttar Pradesh KUSUM-A | 0.5–2 MW | ~₹3.0–3.1 caps (older tenders) | Same as Rajasthan: wait for KUSUM 2.0 | — | — |

Note that **0.5 MW is the practical minimum** for selling to a state at a fixed tariff. Below that it is rooftop or behind-the-meter for self-use, not a power-plant business.

## 8. Caveats

- The irradiance is climatology, not a TMY for a specific plot. The model has no horizon shading and no detailed row geometry.
- Tariffs, KUSUM timing and DCR prices change quarterly. The module price (₹24/Wp DCR TOPCon) is the shakiest input, with a ₹21–27 band.
- Park costs in §5 are estimates from public reporting, not audited figures.
- Not modelled: income tax, accelerated depreciation (it would raise IRR), curtailment, or DISCOM payment delays (they would lower it).

### Sources
- [PM-KUSUM, MNRE](https://mnre.gov.in/en/pradhan-mantri-kisan-urja-suraksha-evam-utthaan-mahabhiyaan-pm-kusum/) · [GERC ₹2.95 KUSUM-A order](https://solarquarter.com/2026/03/19/gerc-approves-₹2-95-kwh-solar-tariff-framework-under-pm-kusum-boosts-farmer-led-projects-in-gujarat/) · [Jharkhand ₹3.09](https://www.mercomindia.com/jharkhand-sets-levelized-tariff)
- [MSKVY 2.0 Aug-2026 tariffs](https://solarquarter.com/2026/08/07/merc-approves-tariffs-for-2269-mw-solar-procurement-under-msedcls-mskvy-2-0-scheme-in-maharashtra/)
- [ALMM List-II in force Jun 2026](https://www.mercomindia.com/list-ii-for-solar-cells-into-force-from-june-2026) · [MNRE monthly price data](https://www.mercomindia.com/mnre-asks-solar-cell-module-manufacturers-to-submit-monthly-price-data) · [SMM DCR premium](https://news.metal.com/en/newscontent/103748971)
- [1 GW cost 2026 (CTUIL benchmark, SJVN Bikaner)](https://greentechlead.com/?p=55527) · [Mercom Q3-2026 project costs](https://mercomindia.com/solar-project-costs-show-mixed-trends-across-module-types-in-q3-2026) · [WoodMac on ALMM-II price rise](https://www.woodmac.com/zh/press-releases/india-on-track-for-record-50-gw-solar-year-as-almm-ii-mandate-reshapes-domestic-supply-chain/)
- [Khavda project (Adani 2026)](https://www.adanigreenenergy.com/digital-reports/green-energy/2026/khavda-re-project.html) · [Ecoppia at Bhadla](https://www.pv-magazine-india.com/2018/07/03/ecoppia-to-deploy-2000-robots-at-bhadla-solar-park-in-rajasthan-interview) · [Robotic cleaning economics](https://mercomindia.com/robotic-cleaning-cuts-om-costs-by-40-boosts-solar-generation-by-up-to-15-interview)
- [Green Energy Open Access 100 kW](https://mercomindia.com/100-kw-avail-green-energy-open-access) · [PM Surya Ghar ₹78k](https://www.businesstoday.in/personal-finance/news/story/pm-surya-ghar-muft-bijli-yojana-how-it-works-who-can-apply-and-what-benefits-households-get-533959-2026-05-29)
