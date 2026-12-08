"""Text of the 'Notes & assumptions' tab."""

NOTES_MD = """
#### Standards

- Propagation, atmospheric attenuation and rain-fade calculations are based on ITU-R P.618-13, P.676-12, P.840-8, P.837-7, P.838-3 and P.839-4 where implemented.
- Capacity and ModCod performance are based on ETSI EN 302 307-1 (DVB-S2) and ETSI EN 302 307-2 (DVB-S2X).
- ModCod Table Sources: ETSI EN 302 307-1 Table 13 (DVB-S2) and EN 302 307-2 Table 20a (DVB-S2X additions). The two use different quasi-error-free criteria (PER 1e-7 vs FER 1e-5).
- Results are intended for engineering planning and feasibility assessment only.

#### Propagation and Link Budget

- Atmospheric attenuation is modelled using standard atmospheric assumptions and may differ from local measured conditions.
- Rain attenuation results represent statistical exceedance levels (A1.0, A0.1, A0.01, A0.001) and do not predict actual weather events.
- Rain-fade calculations are sensitive to local climate, elevation angle, frequency, polarisation and rain-cell structure.
- Scintillation, cloud attenuation and atmospheric gaseous absorption are modelled using simplified engineering approximations where full ITU implementations are not available.

#### Capacity and Throughput

- Reported capacity values represent theoretical carrier capacity based on available bandwidth, spectral efficiency and selected ModCod.
- Reported capacity should not be interpreted as guaranteed end-user throughput.
- Actual throughput will vary depending on:
    - Network loading
    - Scheduling efficiency
    - Protocol overheads
    - ACM operation
    - Traffic contention
    - Gateway architecture
    - Operator network policies

#### Availability

- Availability calculations are theoretical and assume statistically independent failures.
- Real-world outages may additionally be caused by:
    - Gateway maintenance
    - Power failures
    - Backhaul outages
    - Software faults
    - Network management events
    - Planned maintenance

#### Geometry and Network Performance

- LEO visibility calculations represent instantaneous satellite geometry and do not model constellation dynamics, beam switching or handover behaviour.
- Doppler calculations are based on ideal circular orbits and should be treated as planning estimates.

#### Regulatory and Operational Use

- This tool is an indicative engineering calculator and should not be used as the sole basis for spectrum licensing, procurement decisions, contractual SLAs or final network designs.
- Final designs should be validated against:
    - Operator specifications
    - Vendor link budgets
    - Site surveys
    - Measured propagation data
    - Regulatory requirements
- Theoretical carrier throughput, availability and link-margin results represent best-estimate engineering calculations. Actual in-service performance may differ due to operator architecture, adaptive coding and modulation (ACM), traffic loading, weather variability, terminal implementation, gateway design and network operating policies.
"""
