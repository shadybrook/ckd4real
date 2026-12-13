# Rules: DGCA, AAI, WPC (and the ones people forget)

**Not legal advice.** This summarises what I could find on 2026-12-13. The Indian balloon rules sit in drafts and in general aviation law. Nothing I found is a single "weather balloon permit" page. Before the first flight, confirm in writing with DGCA and AAI.

## 1. Airspace: DGCA and AAI

**Legal status.** India's Aircraft Rules define "aircraft" to include *balloons, whether fixed or free* ([unofficial copy](https://www.scribd.com/document/427098818/Rule)). They are being replaced by the *Bharatiya Vayuyan Niyam* (draft 2025; a PIB factsheet refers to a 2026 version) ([Fox Mandal](https://foxmandal.in/news/centre-unveils-draft-aircraft-rules/), [PIB](https://pib.gov.in/FactsheetDetails.aspx?Id=151161)). The drone rules (UAS Rules 2021 and the draft Civil Drone Bill 2025) cover powered unmanned aircraft. Neither has a clear category for free balloons.

**Unmanned free balloons.** DGCA's October 2024 draft revision of **CAR Section 9 (Air Space and ANS Standards), Series C, Part I** carries the ICAO Annex 2 text on unmanned free balloons ([DGCA draft](https://avantiscdnprodstorage.blob.core.windows.net/legalupdatedocs/36493/DGCA_issued_a_draft_revision_to_Civil_Aviation_Requirements_under_Section_9_Air_Space_And_Air_Navigation_Services_Standards_Series_C_Part_I_Issue_III_October242024.pdf)). The main points of that text:

- An unmanned free balloon **must not be operated without authorisation from the State of launch**.
- **Light balloons used only for meteorological purposes** get a lighter regime. **Ours is a communications relay, not meteorological only**, so do not count on that exemption, even if you also log weather data.
- Medium and heavy balloons need extra steps: notify ATS before and after launch, carry a transponder or radar reflector, and have two independent ways to terminate the flight.
- If the balloon may drift into another country's airspace, **you need that country's authorisation before launch**.

**ICAO classes** (Annex 2, Appendix 4; check the current edition):

| class | rule of thumb | Tier A pico (57 g) | Tier B (~1.1 kg) |
|---|---|---|---|
| Light | payload under 4 kg and not "heavy" | ✅ | ✅ |
| Medium | 2+ packages, 4 kg to under 6 kg | | |
| Heavy | 6 kg or more, or a 3 kg package, or a 2 kg package over 13 g/cm², or suspension needing 230 N or more to break | | |

Both tiers are **light**. Keep each package's areal density well below 13 g/cm² and use a weak-link suspension, so the payload never becomes "heavy".

**What the permission path looks like in practice.** This is based on precedent: IMD, TIFR, school launches, and Rotbolt's stated coordination with DGCA, AAI and Mumbai AIS ([Rotbolt](https://in.linkedin.com/in/rotbolt)).

1. **DGCA**: a written application describing the balloon, payload mass, float altitude, termination methods and launch schedule. Ask explicitly for a standing approval for repeated launches, not one approval per flight.
2. **AAI (Air Traffic Management + AIS Mumbai)**: approval for the airspace and a **NOTAM** for each launch window. **Do not launch inside the Mumbai CTR/TMA.** Chhatrapati Shivaji Maharaj International and Navi Mumbai airports make the city itself the worst launch site in western India. A site 80–150 km inland, towards Nashik, Ahmednagar or Pune's outskirts away from Pune airport, is realistic. The simulator lets you move the launch point.
3. **Air Defence Clearance (IAF)**: Indian airspace has ADIZs, and a slow, unidentified radar return heading for a border will cause problems. Brief the IAF Air Defence cell through the same AAI application.
4. **Cross-border drift is the real blocker.** In January the simulator shows Mumbai balloons reaching the Bangladesh or Myanmar border in **20–50 h**. Without steering, most leave India eastward. ICAO rules require those countries' authorisation, which you will not get. **So every balloon needs an independent geofenced termination** that ends the flight 150 km or more before any border or coastline. That includes the 57 g pico, which is why the pico BOM has a ₹40 nichrome cut-down. Never fly towards Pakistan or China.
5. **District administration and police** at the launch site, plus a public-information label on each payload ("scientific balloon, harmless, contact …").
6. **No cameras** unless you get aerial-photography permission (MoD). The relay does not need one.

**Altitude conflicts.** Tier A floats at about 12 km, which is **inside airliner cruise levels (FL290–FL410)**. Tier B floats at 15.5–19 km, above most traffic. Expect AAI to push for Tier B altitudes or for very light payloads. The 57 g pico is far below the mass and areal density that matter for a collision, but approvals depend on how risk is perceived, not just on the physics.

## 2. Radio: WPC, 865–867 MHz

- **Legacy exemption (GSR 564(E), 2005)**: 865–867 MHz is licence-exempt for low-power devices: **≤1 W transmitter power, ≤4 W ERP, ≤200 kHz carrier bandwidth**, used on a non-interference, non-protection basis ([DoT delicensing list](https://dot.gov.in/sites/default/files/Regulation.pdf?download=1), [DoT ETA clarification](https://dot.gov.in/sites/default/files/Clarification%20ETA%20865-867%20MHz.pdf?download=1)).
- **2021 rules** ("Use of low power equipment in 865–868 MHz for Short Range Devices (Exemption from Licence) Rules, 2021") replaced the 2005 RFID-era text and extended the band to 868 MHz. The extracted table I could read mentions **25 mW e.r.p. with a 1 % duty cycle for some device classes** and **2 W ERP with 200 kHz bandwidth** for others ([gazette copy](https://dotws.cdot.in/sites/default/files/The%20use%20of%20low%20power%20equipment%20in%20the%20frequency%20band%20865-867%20MHz%20for%20short%20range%20devices%20%28Exemption%20from%20License%29%20Rules%2C%202021.pdf)). **Read the gazette table yourself** before fixing TX power. The design assumes the SX1262's +22 dBm (158 mW) with ≤1 % airtime. The link budget still closes at 25 mW ERP with about 8 dB less margin. The TTN balloon records of 700–830 km were set at 25 mW.
- **Equipment Type Approval (ETA)**: needed to import or sell radios in this band. The **Seeed Wio-E5 (STM32WLE5) already holds a WPC ETA** ([certificate](https://files.seeedstudio.com/Seeed_Certificate/documents_certificate/317990687-WPC.pdf)), which is one reason the BOM uses it.
- **Grey zone: airborne use.** The SRD exemption assumes short-range devices. A transmitter at 16 km is heard across about 450 km radius, which is not "short range" in spirit. Ask WPC for a written view or an experimental licence. The alternative is the **amateur route**: an ASOC licence and a VU callsign, then LoRa-APRS on 433 MHz or APRS on 144.390 MHz. That route is clean but **forbids carrying third-party or commercial traffic**. It is fine for telemetry and experiments, not for a public messaging network.
- **Channel plan**: the IN865 plan has 3 default channels (865.0625 / 865.4025 / 865.985 MHz), BW 125 kHz. Use SF9–SF10 for the balloon backbone.

## 3. Lifting gas

- **Helium**: no licence needed. A 7 m³ cylinder costs about ₹10,000–21,000 on IndiaMART ([listings](https://m.indiamart.com/impcat/helium-balloon.html), [Aditya Gases](https://m.indiamart.com/adityagases)). That works out to about **₹2,000/m³** used in the cost model.
- **Hydrogen**: about 6× cheaper per m³ and gives 8 % more lift. Compressed flammable gas is covered by the **Gas Cylinders Rules 2016 (PESO)**: storage above small exemption quantities needs a licence, the launch site needs a hazard assessment, and you must handle static discharge. IMD uses hydrogen operationally. Worth it at fleet scale; start on helium.

## 4. Verdict on "launch from Mumbai"

- **City launches: unrealistic** (CTR/TMA). **Mumbai-region launches 80–150 km inland: realistic** for occasional flights with DGCA + AAI NOTAM + IAF briefing. That is the same paperwork that student and start-up teams have already obtained.
- **A standing daily-launch programme** needs a negotiated standing approval. Most likely you would partner with an institution that already flies (TIFR Balloon Facility, an IMD station, an IIT) or with Red Balloon Aerospace.
- **Mandatory design features** the rules force on you: geofenced termination (two methods on Tier B), a radar reflector on Tier B, position reporting, payload labelling, and a published flight log. All are already in the BOM.
