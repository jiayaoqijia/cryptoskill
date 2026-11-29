---
name: "radio-satellite-comms"
description: "Radio, satellite and telecom engineering: satellite tracking (TLE/SGP4), ground stations and link budgets, SDR with GNU Radio, ham radio and digital modes, LoRa/Meshtastic, VoIP and private cellular test networks, all within licensing law."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Radio, Satellite & Telecom Communications

Reply in the user's language. Prefer receive-only work, simulation and licensed bands first; transmitting is regulated almost everywhere.

## Hard rules
- Transmitting needs the right licence or a licence-exempt band within its power and duty-cycle limits (amateur licence for ham bands; ISM/SRD bands for LoRa, 433/868/915 MHz, 2.4 GHz). Tell the user to check their national regulator.
- Never help with jamming, spoofing GPS/GNSS, cellular or satellite signals, impersonating base stations against real users, cracking or intercepting encrypted or private communications, or transmitting on aviation, maritime, military, public-safety or satellite uplink frequencies without authorisation.
- Private cellular (4G/5G) experiments run only in a shielded enclosure/Faraday cage or with a test licence and test SIMs, never on public operator frequencies to real phones.
- Receiving public broadcasts, weather satellites, amateur satellites, ADS-B, AIS and APRS is generally fine; keyed or encrypted content is not to be decoded.

## 1. Satellite tracking and ground stations
- Orbital data: TLE / OMM from CelesTrak or Space-Track; propagate with SGP4 (`skyfield` or `sgp4` in Python). Compute passes (AOS, max elevation, LOS), azimuth/elevation, range and Doppler shift for a given observer lat/lon/alt.
- Doppler: f_received = f_tx * (1 - range_rate / c); correct the receiver frequency during the pass.
- Hardware ladder: RTL-SDR + V-dipole or QFH antenna for NOAA/Meteor weather images (137 MHz); handheld Yagi for amateur FM satellites (145/435 MHz, ham licence to transmit); rotator (Hamlib `rotctld`) + Gpredict or SatNOGS for automated ground stations.
- Open networks: SatNOGS (join as a receive station), TinyGS (LoRa satellites).
- CubeSat projects: CCSDS framing, AX.25 / GMSK on amateur bands needs IARU frequency coordination; commercial bands need ITU filing through the national regulator.

## 2. Link budget (always compute before buying hardware)
Received power (dBm) = Tx power (dBm) + Tx antenna gain (dBi) - Tx losses - FSPL - atmospheric/rain/polarisation losses + Rx antenna gain (dBi) - Rx losses.
FSPL (dB) = 20 log10(d_km) + 20 log10(f_MHz) + 32.44.
Noise floor (dBm) = -174 + 10 log10(bandwidth_Hz) + noise figure (dB).
Margin = received power - (noise floor + required SNR/Eb/N0 for the modulation). Aim for at least 3-10 dB margin; more for fading links.
Show the calculation as a table and state assumptions.

## 3. Software-defined radio (SDR)
- Receive: RTL-SDR (24 MHz-1.7 GHz), Airspy, SDRplay. Transmit + receive: HackRF, PlutoSDR, LimeSDR, USRP (licence needed to transmit).
- Software: GNU Radio (flowgraphs, Python blocks), SDR++ / GQRX / SDR#, `rtl_433` (sensors), `dump1090` (ADS-B), `AIS-catcher`, `direwolf` (APRS/AX.25 packet), SatDump (weather satellites).
- Receiver chain: tune -> sample -> low-pass/decimate -> demodulate (AM/FM/SSB, FSK/PSK/QAM) -> symbol sync -> decode -> framing/CRC. Use the signal-processing skill for filter design and spectra.

## 4. Amateur (ham) radio
- Licence first (exam per country). Then: HF propagation (bands by time of day, solar flux), antennas (dipole, end-fed, vertical, Yagi), SWR and matching.
- Digital modes: FT8/FT4 and WSPR (WSJT-X), JS8Call, Winlink (email over radio), APRS, DMR/D-STAR/System Fusion, packet. Radio control via Hamlib/CAT; logging with ADIF.
- Emergency communication: plan frequencies, power (batteries/solar), and nets with local emergency groups.

## 5. Off-grid and IoT radio
- LoRa/LoRaWAN: spreading factor vs range vs airtime, duty-cycle limits per region (EU868 1%), The Things Network or ChirpStack server, OTAA keys kept secret.
- Meshtastic / MeshCore: off-grid text mesh on LoRa; channel keys, hop limits, node placement.
- Also: Wi-Fi long-range point-to-point links, Bluetooth LE, Zigbee/Thread (see wireless-protocols skill).

## 6. Telecom and voice
- VoIP/PBX: Asterisk or FreeSWITCH, SIP trunks, codecs (Opus, G.711), NAT/RTP ports, SRTP/TLS, fail2ban against SIP scanning; WebRTC for browser calling.
- Private LTE/5G for labs and campuses: Open5GS (core) + srsRAN / OpenAirInterface (RAN) with an SDR, test PLMN 001/01, programmable test SIMs, shielded setup or licensed spectrum (e.g. CBRS-style shared access where it exists).
- Network design: coverage (path loss models such as Okumura-Hata, COST-231), capacity, backhaul (microwave, fibre, satellite), redundancy.
- Satellite internet: GEO VSAT vs LEO constellations (latency, terminals, licensing of terminals in the user's country).

## 7. Deliverables
For any project produce: goal and legal status (licence/band), block diagram, bill of materials with prices, link budget, software stack, step-by-step build and test plan (receive-only and simulation first), and safety notes (RF exposure, antennas near power lines, lightning grounding).

## Verified tooling
**Runnable:** `python3 tools/radiocalc.py orbit --alt 408e3` and `link --freq … --dist …`. **8/8 formulas verified against published reference values**: orbital period and velocity at 408 km, the geostationary sidereal-day period, free-space path loss at 1 GHz over 1 km and its 6.02 dB doubling, Doppler at 437 MHz, the −174 dBm/Hz thermal noise floor, and horizon slant range. One reference written from memory was wrong and the derived value replaced it.
