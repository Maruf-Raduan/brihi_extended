# Irrigation module: equations captured from the three .docx files

Sources: FAO56_ET0_Implementation_Guide.docx (equations are images, read visually),
Kc_ETc_Implementation.docx (plain text), Field_Water_Balance_1.docx (Word equations, 86 of them, read as text).

## A. Reference evapotranspiration ET0 (FAO-56 Penman-Monteith), source: FAO56 guide

ET0 = [0.408 Δ (Rn − G) + γ (900/(T + 273)) u2 (es − ea)] / [Δ + γ (1 + 0.34 u2)]     (mm/day)

| Step | Equation |
|---|---|
| Saturation vapour pressure | e°(T) = 0.6108 exp(17.27 T / (T + 237.3)) |
| Mean saturation | es = (e°(Tmax) + e°(Tmin)) / 2 |
| Actual vapour pressure (RHmax, RHmin) | ea = (e°(Tmin) RHmax/100 + e°(Tmax) RHmin/100) / 2 |
| Actual vapour pressure (RHmean only) | ea = (RHmean/100) × (e°(Tmax) + e°(Tmin)) / 2 |
| Slope of vapour-pressure curve | Δ = 4098 e°(T) / (T + 237.3)^2, with T = (Tmax + Tmin)/2 |
| Pressure | P = 101.3 ((293 − 0.0065 z)/293)^5.26 |
| Psychrometric constant | γ = 0.000665 P |
| Wind at 2 m | u2 = uz × 4.87 / ln(67.8 z − 5.42) (z = measurement height, m) |
| Net radiation | Rn = Rns − Rnl |
| Net shortwave | Rns = (1 − 0.23) Rs = 0.77 Rs |
| Net longwave | Rnl = σ [(Tmax,K^4 + Tmin,K^4)/2] (0.34 − 0.14 √ea) (1.35 Rs/Rso − 0.35); σ = 4.903e-9 MJ K^-4 m^-2 day^-1; K = °C + 273.16 |
| Clear-sky radiation | Rso = (0.75 + 2e-5 z) Ra |
| Inverse relative distance | dr = 1 + 0.033 cos(2π J / 365) |
| Solar declination | δ = 0.409 sin(2π J / 365 − 1.39) |
| Sunset hour angle | ωs = arccos(−tan φ tan δ), φ in radians |
| Extraterrestrial radiation | Ra = (24·60/π) Gsc dr [ωs sin φ sin δ + cos φ cos δ sin ωs]; Gsc = 0.0820 MJ m^-2 min^-1 |
| Soil heat flux (daily) | G ≈ 0 |

Inputs: Tmax, Tmin, RH, wind, Rs, rainfall, latitude, longitude, elevation z, date (J = day of year).

## B. Crop coefficient and ETc, source: Kc_ETc guide

- Stages: L_ini, L_dev, L_mid, L_late (days); Kc,ini, Kc,mid(tab), Kc,end(tab).
- Day count i since planting selects the stage.
- Climate adjustment: Kc,mid = Kc,mid(tab) + [0.04 (u2 − 2) − 0.004 (RHmin − 45)] (h/3)^0.3 ; same for Kc,end; Kc,ini not adjusted.
- Initial stage: Kc = Kc,ini. Mid stage: Kc = adjusted Kc,mid.
- Development and late stages: Kc,i = Kc,prev + [(i − ΣL_prev) / L_stage] (Kc,next − Kc,prev)
  - development: prev = Kc,ini, next = Kc,mid; late: prev = Kc,mid, next = Kc,end.
- ETc = ET0 × Kc,i
- Worked example in the guide: BRRI dhan28 Boro, L_ini 20, L_dev 30, L_mid 40, L_late 25, Kc 1.05 / 1.20 / 0.90; day 35 gives Kc = 1.125.

## C. Field water balance and AWD decision, source: Field_Water_Balance guide

- S = Z (Z ≥ 0); S = Z × φd (Z < 0); inverse for display: Z = S / φd (S < 0).
- S_trigger = Z_trigger × φd (Z_trigger = −150 mm normally); S_target = +50 mm. In the first 15 days after transplanting and at flowering the field is kept ponded at 2-4 cm (BRRI): trigger +20 mm, refill to +40 mm. In the last 15 days before a Boro harvest (14 days otherwise) the engine recommends no irrigation and lets the field dry (BRRI p.7.6); the harvest is the crop's expected harvest date, else seeding + BRRI duration.
- Pe = Ptotal if S_t + Ptotal ≤ H_bund; else Pe = H_bund − S_t.
- S_prov = S_t + Pe − ETc − L
- If S_prov > S_trigger: I = 0. If S_prov ≤ S_trigger: I = S_target − S_prov.
- S_{t+1} = S_prov + I (stored daily per field).
- Soil table values quoted in the guide (not yet verified against a publication): L heavy clay about 2–3 mm/day; φd heavy clay/silty clay 0.12, clay loam/silt loam 0.15, sandy loam 0.22.
- Worked example in the guide (clay loam, ETc + L about 8 mm/day): S falls from +50 to −22.5 mm in about 9 days, I = 72.5 mm.

## D. AWD practice for farmers (BRRI), source: BRRI Rice Production Training Manual, Module 7 Factsheet 4 p.7.6 and Factsheet 2 p.7.4

- After transplanting keep 2-4 cm of standing water for 10-15 days; AWD starts after that.
- AWD pipe: 25 cm long, 7-10 cm wide; the top 10 cm without holes stays above the soil, the lower 15 cm with holes goes into the soil. Two or three pipes per acre.
- Each irrigation fills the field to about 5 cm of standing water. Irrigate again when the water inside the pipe has fallen to 15 cm below the soil surface (the bottom of the pipe shows); this takes about 5-8 days depending on the soil.
- Continue AWD until flowering. From flowering keep 2-4 cm of standing water in the field for two weeks; do not let the field dry during flowering.
- Stop irrigation 2 weeks (Boro: 15 days) before harvest.
- AWD saves irrigation water (BRRI: about 28%) without lowering yield.

