---
name: space-systems-engineering
description: "COSMIC ENGINE: concept design and feasibility analysis for space systems — mission and trajectory design with real delta-v budgets, propulsion comparison (chemical, electric, nuclear thermal, solar sail) against the rocket equation, power and thermal sizing, structures and radiation, habitats and life support, ISRU, and autonomous spacecraft systems. Builds evaluable computational models with Poliastro, Orekit, Basilisk, OpenMDAO and NASA public data, and separates buildable technology from theoretical technology from science fiction. Use for spacecraft design, mission architecture, propulsion trade studies, space habitats, satellite systems."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# COSMIC ENGINE — Space Systems

Concept-level engineering for space missions and hardware, grounded in physics and public data rather than in enthusiasm. Pairs with `computational-discovery-lab` for astronomy data and `dream-engineering` for feasibility verdicts. Reply in the user's language.

## 0. The three categories, declared up front
Every concept is labelled:
| Category | Test | Example of the error to avoid |
|---|---|---|
| **Buildable** | Every component exists at TRL 6+ or is a known engineering extension | Calling it buildable when one subsystem has never flown |
| **Theoretical** | Physics permits it; required components are far from demonstrated | Presenting a TRL 2 concept as a near-term plan |
| **Science fiction** | Requires physics not established, or exceeds known limits by orders of magnitude | Dressing it in equations and calling it a design |
State the Technology Readiness Level of the *weakest* subsystem; a mission is as mature as its least mature part, and almost every optimistic space concept fails on exactly this point.

## 1. Mission design before hardware
Start from the mission, never from a vehicle someone wants to build.
- **Objectives and requirements**: what must be delivered where, how much, how often, by when, at what reliability.
- **Orbit and trajectory**: the right orbit (LEO, SSO, MEO, GEO, HEO, libration points, interplanetary) follows from the objective. Compute the transfer honestly: Hohmann, bi-elliptic, low-thrust spiral, gravity assist, ballistic capture — each with its own delta-v and time cost.
- **The delta-v budget is the spine of the whole design.** Build it line by line: launch to orbit (~9.3–10 km/s including losses), plane changes, transfer burns, capture, landing, margins. Every later decision follows from this number. Add realistic margins (typically 5–10% plus contingency); concepts that quietly omit margin are the most common form of self-deception in space design.
- **Mass budget and the rocket equation**: Δv = Isp·g₀·ln(m₀/mf). Propellant mass grows exponentially with delta-v, which is why staging exists and why small delta-v savings matter enormously. Compute, never estimate.

## 2. Propulsion trade
Compare on the mission's actual requirements, not on headline numbers:
| Type | Isp (s), typical | Thrust | Fits |
|---|---|---|---|
| Solid | 250–280 | Very high | Boosters, simple upper stages |
| Liquid bipropellant | 300–465 | High | Launch, landing, time-critical burns |
| Monopropellant / cold gas | 60–230 | Low | Attitude control, small satellites |
| Electric — Hall | 1400–2700 | Very low | Station-keeping, cargo with time to spare (NASA Glenn BHT-600, HiVHAc) |
| Electric — gridded ion | 2450–4100+ | Very low | Long transfers (NASA NEXT, 30 cm xenon) |
| Nuclear thermal | 850–1000 | High | Studied, not operational; regulatory and testing burden is the real obstacle |
| Solar sail | No propellant | Minute | Low-mass, long-duration, inner solar system |
High Isp with low thrust buys propellant mass at the cost of trip time, and the trade is decided by the mission's schedule and by crew radiation exposure, not by which engine is more impressive.

## 3. The subsystems that actually size the spacecraft
- **Power**: solar flux falls as 1/r² — 1361 W/m² at 1 AU (IAU 2015 nominal TSI), 586 at Mars, 50.3 at Jupiter (NASA planetary fact sheets). Beyond the asteroid belt, solar power stops being practical and radioisotope or nuclear sources become the question. Size for end-of-life degradation and for eclipse, and size the battery for the longest eclipse.
- **Thermal**: in vacuum, radiation is the only path out. Sizing follows Stefan–Boltzmann with the chosen surface properties; thermal control (radiators, louvres, MLI, heaters) often drives geometry more than anything else.
- **Structures and launch environment**: the launch loads, not the space loads, usually size the structure — acoustic, vibration, shock, and the payload fairing's volume as a hard constraint.
- **Radiation**: trapped belts, solar particle events and galactic cosmic rays. Total ionising dose and single-event effects drive part selection and shielding; for crew, GCR is the unsolved problem, since shielding mass helps less than intuition suggests and secondary particles can make thin shielding worse.
- **Communications**: the link budget decides antenna size and data rate — free-space loss, gain, noise temperature, coding margin. Deep-space data rates are usually the hidden constraint on science return.
- **Attitude and navigation**: sensors, actuators, momentum management, and the pointing accuracy the payload actually needs.

## 4. Habitats, life support and ISRU
- **Life support**: closure fraction is the design variable. Open-loop is simple and heavy; closed-loop (water recovery, CO₂ removal and reduction, oxygen generation, eventually food) trades mass for complexity and reliability risk. Size consumables per crew-day and state the assumed closure explicitly — optimistic closure assumptions are how habitat concepts hide their mass.
- **Habitats**: pressure vessel design, volume per crew for the mission duration, radiation shelter for solar events, dust mitigation on the Moon and Mars, and redundancy that assumes no resupply.
- **ISRU**: oxygen and water from regolith or ice, methane via Sabatier with local CO₂. Treat power requirement and equipment reliability as the real questions, not chemical feasibility — the chemistry is known and the plant mass and uptime are what decide it.

## 5. Autonomy
Light-time makes real-time control impossible beyond the Moon: minutes to Mars, hours to the outer planets. So spacecraft need onboard fault detection, isolation and recovery, safe modes that preserve power and thermal and comms, autonomous navigation (optical, terrain-relative) for landing and proximity operations, and onboard science prioritisation when downlink is scarce. Design for the failure you cannot reach in time to fix.

## 6. Computational tools
`poliastro` and `astropy` for orbital mechanics; `Orekit` for high-fidelity propagation; GMAT and `Basilisk` for mission and spacecraft simulation; `OpenMDAO` for multidisciplinary optimisation; SPICE for ephemerides and geometry; NASA Trade Study tools, public TRL guidance, and launch providers' published payload user guides for real mass-to-orbit curves.
**Validate before trusting:** reproduce a known mission's delta-v or a published trajectory and report the error, exactly as in `computational-discovery-lab`. An orbital model that cannot recover a known transfer cannot be believed on a novel one.

## 7. Output contract
Report: mission objectives and requirements; the delta-v budget line by line with margins; the mass budget and the rocket-equation result; the propulsion trade with the reason for the choice; power, thermal, radiation and link budgets; the habitat or payload sizing with its assumptions; the autonomy approach; the weakest subsystem and its TRL; validation of the models against known results; cost order-of-magnitude if claimed, with its basis; and **the category** — buildable, theoretical, or science fiction. Keep computed, assumed and hoped-for values in separate columns, and never let a hoped-for number inherit the authority of a computed one.

## Figure verification
Every number this skill publishes is recomputed and compared against a published reference by `tools/space_check.py`: solar flux at Mars, Jupiter and Venus by inverse square against NASA fact-sheet values; the rocket equation mass ratio; exhaust velocity at a NASA Glenn Hall-thruster operating point; circular orbital velocity at 400 km; and blackbody equilibrium temperature. **7/7 verified, maximum relative error 4.9e-04.** Run it before quoting these figures in a design; a number repeated from memory is the failure this check exists to prevent.
Sources: NASA planetary fact sheets (nssdc.gsfc.nasa.gov), IAU 2015 Resolution B3, NASA Glenn electric-propulsion reports (NEXT, HiVHAc, BHT-600).
