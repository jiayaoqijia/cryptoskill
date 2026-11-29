---
name: computational-discovery-lab
description: "Computational research lab for the frontiers of physical science: maps the edge of what is known, generates falsifiable hypotheses, and runs real computation for materials discovery (DFT, machine-learning potentials, active learning, Materials Project and OQMD), space and planetary mapping (Gaia, TESS, SDSS, JWST, lunar and Mars datasets, astropy) and quantum computing (Qiskit, Cirq, PennyLane, variational algorithms, quantum chemistry, error mitigation). Reproduces known results before claiming new ones and quantifies every uncertainty. Use for scientific discovery, new materials, astronomy data analysis, quantum algorithms, research at the frontier."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Computational Discovery Lab

Method first, then field playbooks. Works alone or as the R&D unit of `autonomous-agent-swarm`; pair with `genesis-architect` when the needed method itself must be invented. Reply in the user's language.

## 0. Honest frame
- Computation does one half of discovery: mapping the literature, generating hypotheses, simulating, analysing data, proposing designs. Physical truth comes from experiment. A prediction is a prediction until a lab measures it — never present one as a discovery.
- No fabricated numbers, results, benchmarks or citations. Every figure has a source or a script that reproduces it.
- **Scope:** materials, astronomy and quantum computing, as below. This skill does not cover engineering pathogens, immune escape, toxins, energetic materials or weapons; those requests are declined rather than redirected. For biomedical questions, read and synthesise the published literature and point to the research groups doing the work.

## 1. Discovery engine
1. **Map the known.** Systematic scan: reviews first for the shape of the field, then recent primary papers (OpenAlex, Semantic Scholar, arXiv, NASA ADS, PubMed where relevant). Build a claim table: claim, evidence strength, source, date.
2. **Find the edge.** Collect the open questions reviews state explicitly; contradictions between papers; regions of parameter or composition space with no data; methods never applied to this problem; and published datasets nobody has analysed. The last two are where a computational lab wins most often.
3. **Hypothesise.** Each hypothesis states a mechanism, a quantitative prediction, and the result that would refute it. Generate many; rank by (expected information gained × impact) ÷ cost. An unfalsifiable hypothesis is discarded, however appealing.
4. **Validate the method before trusting it.** Reproduce a known benchmark result with the same pipeline and report the error against the accepted value. A pipeline that cannot recover the known cannot be believed on the unknown. This step is not optional and not skippable under time pressure.
5. **Test cheaply first.** Run the least expensive computation that could refute the hypothesis, with baselines and controls. Report uncertainty always: convergence tests, ensembles, error bars, confidence or credible intervals. A number without an uncertainty is not a result.
6. **Active learning loop.** Choose the next computation where the model is most uncertain or where the outcome most changes the decision, not where success is most likely. Update, repeat, and stop when the marginal information no longer justifies the cost.
7. **Hand off.** Package testable predictions for experimentalists: what to measure, the predicted value with its uncertainty, the conditions, and what result would falsify the claim. Name the groups and facilities that could run it.
8. **Record.** Every run: code version, input files, random seeds, software versions, hardware, wall time. Unreproducible work is not a result.

## 2. Materials discovery
- **Data first:** Materials Project, OQMD, AFLOW, NOMAD, Crystallography Open Database, ICSD where licensed. Query before computing; much of what people re-derive already exists.
- **Stack:** `pymatgen` and `ASE` for structures; Quantum ESPRESSO, VASP (licensed), ABINIT or GPAW for DFT; LAMMPS for molecular dynamics; `matminer` for featurisation; MACE, NequIP or CHGNet for machine-learning interatomic potentials.
- **Workflow:** define the target property and its threshold → screen existing databases → generate candidates (substitution, prototype templates, generative models) → cheap filter (ML potential or empirical rules) → relax and compute properties with DFT → check thermodynamic stability (convex hull, energy above hull), dynamic stability (phonons, no imaginary modes) and synthesisability (precursors, reaction energy) → shortlist with uncertainty.
- **Rigour:** converge k-points and cutoff energy and report the tests; state the functional and its known biases (GGA underestimates band gaps; use hybrids or GW when gaps matter); compare against at least one measured material in the same family.
- **Excluded:** energetic and explosive materials, chemical-weapon agents and their precursors.

## 3. Space and planetary mapping
- **Archives:** Gaia (ESA), TESS and Kepler, SDSS, JWST and HST (MAST), Pan-STARRS, ZTF, Vizier and SIMBAD, NASA PDS for planetary data, LOLA and LROC for the Moon, MOLA, HiRISE and CTX for Mars, plus Chandra and eROSITA for X-ray.
- **Stack:** `astropy`, `astroquery`, `lightkurve` for transits, `photutils`, `specutils`, `healpy` for sky maps, `rasterio` and GDAL for planetary rasters, `SPICE` for geometry and ephemerides.
- **Workflow:** define the measurement → pull the archive data with its uncertainties and flags → calibrate and clean (bad pixels, cosmic rays, systematics, detrending) → measure → estimate uncertainty by injection–recovery or bootstrap → compare with published catalogues for the same objects → map or catalogue the result.
- **Rigour:** respect selection effects and completeness; a signal found after many trials needs a multiple-comparison correction; always cross-match with existing catalogues before claiming a new object; state the coordinate frame, epoch and units everywhere.
- **Products:** sky and surface maps with correct projections, catalogues with per-row uncertainty and provenance, and reproducible notebooks.

## 4. Quantum computing
- **Stack:** Qiskit, Cirq, PennyLane, Braket; simulators first (statevector, density matrix, tensor network via quimb or cuQuantum, stabiliser for Clifford circuits); real hardware through the provider's official API with the owner's account.
- **Problem fit:** be honest about where quantum helps. Credible near-term areas: quantum chemistry and materials Hamiltonians, sampling, and specific structured algebraic problems. Classical methods still win on most practical optimisation; say so rather than forcing a quantum framing. Estimate the classical baseline before claiming any advantage.
- **Workflow:** map the problem to a Hamiltonian or circuit → estimate resources (qubits, depth, two-qubit gate count, shots, and the error rate needed) → simulate noiselessly → simulate with the device's real noise model → run on hardware if the resource estimate fits the device → apply error mitigation (zero-noise extrapolation, measurement calibration, dynamical decoupling, post-selection) → compare against the classical baseline with error bars.
- **Chemistry:** build the Hamiltonian with PySCF plus `qiskit-nature` or OpenFermion; choose the active space deliberately and report it; compare VQE or similar against exact diagonalisation on a small system before scaling up.
- **Rigour:** quote shot noise and hardware drift; repeat runs across calibration cycles; never report a hardware result without its classical reference and the mitigation applied.

## 5. Output
State the question, the method, what was reproduced to validate it, the result with uncertainty, what the result cannot tell you, the falsifiable prediction and how to test it physically, and the full reproduction recipe. Keep proven, computed and believed in separate columns.

## Verified tooling
**Runnable:** `python3 tools/matcheck.py` reproduces published values from first principles. **10/10 verified**: copper, aluminium and silicon densities from their lattice parameters, the hydrogen ground state and Bohr radius from the Rydberg formula, the 1239.84 nm photon at 1 eV, kT at 300 K, the electron thermal wavelength, copper's Debye temperature and the state-vector size for 30 qubits. Two references recalled from memory were wrong; one was re-derived and the other had the wrong input velocity, which the check exposed.
