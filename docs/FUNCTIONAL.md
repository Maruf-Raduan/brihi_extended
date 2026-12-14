# Brihi · Functional documentation

What the system does, from the farmer's side: every screen, what goes in, what comes out, and the rules
behind each answer. For setup, architecture and deployment see the [README](../README.md); for equations and
modelling assumptions see [`backend/CONTEXT.md`](../backend/CONTEXT.md).

Live: **https://extended.brihi.tech** · Demo login: `+8801700000000` / `demo-pass-123`

---

## Contents

1. [Users and platforms](#1-users-and-platforms)
2. [Account](#2-account)
3. [Lands](#3-lands)
4. [Crop cycles](#4-crop-cycles)
5. [Irrigation advice](#5-irrigation-advice)
6. [Fertilizer advice](#6-fertilizer-advice)
7. [Variety shortlist](#7-variety-shortlist)
8. [Crop calendar and reminders](#8-crop-calendar-and-reminders)
9. [Field diary and advice history](#9-field-diary-and-advice-history)
10. [Satellite view](#10-satellite-view)
11. [Field check (disease)](#11-field-check-disease)
12. [Chat assistant and voice](#12-chat-assistant-and-voice)
13. [Farm money](#13-farm-money)
14. [Sell or keep](#14-sell-or-keep)
15. [Home weather](#15-home-weather)
16. [Reference pages](#16-reference-pages)
17. [Errors and refusals](#17-errors-and-refusals)
18. [Feature availability by client](#18-feature-availability-by-client)

---

## 1. Users and platforms

| Who | What they do |
|---|---|
| **Farmer** | Registers with a phone number, adds lands, starts a crop, and asks for advice for a specific land. All data is private to the farmer. |
| **Demo visitor** | Uses the demo button (when `SHOW_DEMO_LOGIN` is on) to sign in as the seeded demo farmer, whose lands sit in real rice areas. |

Clients: a **web app** (Next.js) and an **Android app** (Flutter). Both use the same API, the same Bangla/English
text and light/dark themes. Bangla is the default language; the toggle is in the header (web) and in
Settings (both).

## 2. Account

| Action | Input | Rules |
|---|---|---|
| Register | Phone, full name, password, language | Phone: 7–15 digits, optional `+`. Password: 8–128 characters. Phone must be unique. |
| Log in | Phone, password | Returns a JWT access token, kept in browser storage (web) or secure storage (Android). |
| Who am I | – | Profile shown in Settings. |
| Log out | – | Removes the token on the device. |

Every other screen requires a signed-in farmer. A farmer can only see and change their own lands and records;
another farmer's land id answers `404`.

## 3. Lands

A land is one field. All advice is computed per land.

| Field | Required | Notes |
|---|---|---|
| Name | yes | 1–120 characters |
| Location (lat/lon) | yes | Must be inside Bangladesh (lat 20–27, lon 87.5–93). Picked on a map or typed. |
| Area | yes | In **decimal** (local unit; 1 decimal ≈ 40.5 m²). Used to scale fertilizer and costs. |
| Land type | no | HL, MHL, MLL, LL, VLL (high → very low land). Used by the variety filter. |
| Soil type | no | From the reference list. Sets drainable porosity for the water balance. |
| Percolation (mm/day) | no | The farmer's own value always wins over the defaults. |
| Bund height (mm) | no | Caps how much water the field can hold. |
| Elevation (m) | no | Used in ET₀. |

**On save** the agro-ecological zone (AEZ) is looked up from the official BARC polygons. If the point is close
to a zone border, the land shows a boundary warning, because the fertilizer pattern depends on the zone.

Lands can be listed, edited and deleted. Deleting a land removes its crops, logs and advice.

**Land page tabs (web):** Overview · Calendar · Satellite · Disease · Farm · Crops · Irrigation · Fertilizer ·
Variety · History.

## 4. Crop cycles

A crop cycle is one season of rice on one land.

| Field | Notes |
|---|---|
| Season | Aus, Aman or Boro |
| Variety | Optional BRRI variety; its growth duration drives the stage clock and the calendar |
| Establishment | Transplanted (default) or direct-seeded |
| Sowing / transplanting / expected harvest dates | Optional; missing harvest date is estimated from the variety's duration |
| Yield goal (t/ha) | Optional; used by the fertilizer dose table |
| Status | `planned` or `active`; later `harvested` or `abandoned` |

**Harvest** closes the cycle with a date. Irrigation advice and the calendar need an **active** cycle.

## 5. Irrigation advice

**Question answered:** "Should I irrigate this field today, and how much?"

**Input:** date (default today), whether the crop is flowering, a percolation scenario (low / typical / high).

**How it works**

1. Load the active crop, soil and land.
2. Start from the last stored water state of the field.
3. For each day since then: weather → ET₀ (FAO-56 Penman–Monteith) → Kc from the crop stage → crop water use
   → effective rain → field water balance.
4. Apply the AWD rule: **irrigate when the water in the tube drops to −150 mm, refill to +50 mm**. During
   establishment and flowering the field is kept ponded instead.
5. Store the new water state and the advice record.

**Output:** irrigate yes/no, amount in mm (and for the land's area), today's water level, the stage, the
reasons, and a chart of the recent water level.

**Farmer corrections:** a **tube reading** (water observation, mm relative to soil; negative = below ground) or
a **logged irrigation** resets the model to what really happened, and all later states are recomputed.

## 6. Fertilizer advice

**Question answered:** "How much of each fertilizer for this field this season?"

**Input:** season, optional yield goal, optional soil test, for Aman: transplanted or broadcast (T.Aman / B.Aman).

**Two paths**

| With a soil test | Without a soil test |
|---|---|
| Each nutrient is classified (very low … very high) per FRG-2024 Ch. 7, then the dose table by season, yield goal and class gives kg per hectare. | The printed pattern for the land's agro-ecological zone (FRG-2024 Ch. 8) is used. |

**Output:** nutrient doses (N, P, K, S, Zn) → products (urea, TSP or DAP, MoP, gypsum, zinc sulphate), scaled to
the land's area, split into basal and top-dress where the guide says so, **with the FRG-2024 page for every
dose**. If the guide has no entry for the case, the answer is a refusal that says what is missing (see §17).

Organic-manure adjustment (FRG-2024 App. 9) is not applied.

## 7. Variety shortlist

**Question answered:** "Which BRRI rice varieties fit this field?"

**Input:** season, planned transplanting date (default today), needs (salinity, drought, flood, cold, tidal,
haor, char), optional maximum duration (60–220 days), how many to show (1–20, default 5).

**Rules:** filter by season, land type, transplanting window, the stress tolerances asked for and duration →
rank by BRRI average yield.

**Output:** the shortlist with the reasons each variety passed, plus counts of what was excluded and why. The
yield is BRRI's printed average, **not** a forecast for this field.

## 8. Crop calendar and reminders

For the active crop, the calendar shows **this week and next**: basal fertilizer, urea splits, AWD start and
stop, when to stop irrigating before harvest, harvest. Dates estimated from the variety's duration (rather than
entered by the farmer) are labelled as estimates.

**Android:** optional daily reminder at 7 a.m. with today's tasks, plus local alerts for satellite risk flags.

## 9. Field diary and advice history

| Record | Fields |
|---|---|
| Irrigation log | Date, amount (mm), method (AWD / continuous flooding / other), tube level before, whether advice was followed, notes |
| Fertilizer log | Date, chemical or organic, material, amount (kg), purpose, optional N/P/K/S/Zn kg, notes |
| Water observation | Date, tube reading (mm) |
| Water state | The model's daily water level, read-only |
| Advice history | Every irrigation, fertilizer and variety answer with its input, output and engine version |

Logs can be deleted. Advice records are kept so every recommendation can be audited later.

## 10. Satellite view

A year of **Sentinel-2** images for the land (public Microsoft Planetary Computer), shown as:

- **Plant density (NDVI)** and **water (NDWI)** over time, with a plain-language timeline (water, bare,
  growing, dense, some plants, falling).
- Small pictures of the neighbourhood so the farmer can find the field.
- **Flags:** possible flood, long waterlogging, unusual decline of plants. A fall in the last ~35 days before
  harvest is treated as normal ripening, not a problem.

The area is a square of the land's size around its point (at least 30 m a side). Cloudy images are skipped.

## 11. Field check (disease)

A guided walk instead of a single photo.

1. The farmer walks to **five places** marked on a picture of the field.
2. At each place they tap how it looks: **fine**, **some plants**, **many plants** affected.
3. If anything is not fine: pick the sign (spots, burn, yellowing, insects) and take **one leaf photo** (max 4 MB).
4. The photo is read by **our own EfficientNet-B0 model** (82.8% on held-out dataset images; real field photos
   will likely do worse) **and** by Gemini. If they disagree, the app says it cannot tell.
5. For a named disease it shows field, water and fertilizer steps from **BRRI fact sheets with the page number**.

**What it will not do:** name a pesticide or a dose. For those the farmer is sent to the local agriculture office.

**Follow-up:** 7 days later the app asks for another walk; the new walk is compared with the earlier one
(spread and better/worse). Due follow-ups appear on the dashboard. The last 10 checks are kept per land.

## 12. Chat assistant and voice

- Bangla or English chat about the farmer's own lands, using **tools scoped to the signed-in farmer** (lands,
  crops, logs, advice) and a page-referenced FRG-2024 knowledge base.
- **The assistant never calculates doses or water amounts itself**; it calls the same engines as the advice tabs
  and explains their output.
- Sessions are saved; earlier conversations can be reopened. A chat can be tied to one land.
- **Speak** a question (browser or phone speech recognition) and **listen** to the reply in a Gemini voice.
- **Voice call:** live two-way call with the same assistant and tools over the Gemini Live API. Spoken
  numbers cannot be checked before they are heard, unlike written replies.

Needs `GOOGLE_API_KEY`; without it everything except chat and voice still works.

## 13. Farm money

Per land, per season and year:

- **Add rows** for costs (seed, fertilizer, pesticide, irrigation, labour, land preparation, transport, other),
  income and harvest (kg).
- **Read from a memo:** typed text, a photo of a receipt, a PDF or a voice note is turned into rows. The farmer
  checks and edits the rows **before** saving.
- **Compare seasons:** cost, income and profit per season, also per decimal.
- **Next-season cost range:** low / expected / high from LightGBM models trained on **synthetic** data only,
  with the reasons behind the number.

## 14. Sell or keep

The farmer enters today's paddy price (taka per maund, 40 kg). The app shows:

- Gain or loss against the costs recorded in Farm money.
- The price needed later for storing to pay off.
- How far prices have tended to move over the coming months (a range, from a LightGBM model on the WFP retail
  coarse-rice series — **not** paddy prices).

The model did not beat "price stays the same" in backtests, so it shows a **range, not a direction**.

## 15. Home weather

Today and the next six days at a land from Open-Meteo: temperature, rain, wind and gusts.

Warnings use our own thresholds (not an official warning service):

| Warning | When |
|---|---|
| Thunderstorm | Weather code ≥ 95 |
| Heavy rain | ≥ 44 mm in a day |
| Strong wind | Gusts ≥ 40 km/h |
| Heat | Max ≥ 36 °C |
| Cold | Min ≤ 12 °C |

Data is cached for 30 minutes.

## 16. Reference pages

Read-only lists used across the app: agro-ecological zones, BRRI varieties (season, duration, yield,
tolerances), soil types, and the percolation evidence behind the default values (with sources).

## 17. Errors and refusals

| Status | Meaning for the farmer |
|---|---|
| `401` | Not signed in or the session expired → back to login. |
| `404` | The land or record does not exist **or belongs to someone else**. |
| `422` | The sources do not cover this case, or input is missing. The message says **what** is missing (e.g. no active crop, no zone pattern for this season, no FRG entry for this class). Brihi does not guess. |
| `502/503` | An outside service (Gemini, Open-Meteo, Planetary Computer) did not answer; try again later. |

## 18. Feature availability by client

| Feature | Web | Android |
|---|:-:|:-:|
| Account, lands, crops | ✓ | ✓ |
| Irrigation, fertilizer, variety advice | ✓ | ✓ |
| Crop calendar | ✓ | ✓ (+ 7 a.m. reminder) |
| Field diary and history | ✓ | ✓ |
| Satellite view | ✓ | ✓ (+ risk alerts) |
| Field check (disease) | ✓ | ✓ |
| Chat, speak and listen | ✓ | ✓ |
| Voice call | ✓ | ✓ |
| Farm money, sell or keep, home weather | ✓ | ✓ |
| Reference pages | ✓ | ✓ |

---

*Brihi is decision support, not a substitute for local extension advice.*
