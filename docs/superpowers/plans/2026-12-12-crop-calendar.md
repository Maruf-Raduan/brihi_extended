# Crop Calendar Implementation Plan

> **For agentic workers:** execute with superpowers:executing-plans.

**Goal:** A dated task list for the active crop, on web and Android, in chat, with Android local reminders.

**Architecture:** Pure date rules in `domain/calendar.py`; `services/calendar.py` adds amounts from the fertilizer service; one GET route and one agent tool read it. Clients only translate and display.

**Spec:** `docs/superpowers/specs/2026-12-12-crop-calendar-design.md`

## Global Constraints
- Estimated dates are labelled "আনুমানিক" / "estimated" everywhere (web, app, notification, chat).
- PI = harvest - 65 days. 3rd urea = PI-7..PI-5. 2nd urea = midpoint of transplanting and 3rd urea start.
- Stop irrigation = harvest - 15 (Boro) / 14. Week = today .. today+6.
- Reminders: Android local only, 07:00, default off.
- Bangla is the default UI language. Version 0.5.0 and a CONTEXT.md changelog line.
- No commits unless the user asks (every push to `main` deploys).

## Review Focus
- Harvested or abandoned cycle only: empty calendar (`cycle: null`), not the old crop.
- Cycle without a variety but with an expected harvest date: full calendar.
- Harvest earlier than transplanting (wrong dates entered): 422, no nonsense schedule.
- Another farmer's land: 404.
- Reminder time already past today: not scheduled.

## Tasks

### 1. Date rules
Create `backend/src/agri/domain/calendar.py`, test `backend/tests/test_calendar.py`.

`harvest_date(expected: date|None, sowing: date|None, maturity_days: int|None) -> date|None` (also used by `services/irrigation.py`).

`Event(key: str, date_from: date|None, date_to: date|None, estimated: bool, source_page: str|None, splits_n: bool, notes: tuple[str,...])`

`build_events(season, establishment, sowing, transplanting, harvest, harvest_estimated) -> list[Event]`
Keys: `basal`, `urea_2`, `urea_3`, `stop_irrigation`, `harvest`. Raises `ValueError(code)` with code
`no_transplanting_date`, `no_sowing_date`, `no_harvest`, `harvest_before_start`.

- [ ] Tests: transplanted Boro (sown 2026-01-01, transplanted 02-10, harvest 05-21: urea_3 = 03-10..03-12, urea_2 = 02-24, stop = 05-06, pages 72); direct seeded Boro has no urea_3 and urea_2 is the sowing/PI midpoint; direct seeded Aman has basal only with note `baman_topdress_not_shown`; urea_2 under 10 days after start has `date_from None`; entered harvest is not estimated; each error code.
- [ ] Implement, run `uv run pytest tests/test_calendar.py`.

### 2. Service and route
Create `backend/src/agri/services/calendar.py`; modify `api/routers.py`, `services/irrigation.py`. Test `backend/tests/test_calendar_api.py`.

`crop_calendar(conn, land_id: UUID, on: date) -> dict` = `{land_id, on, cycle: {id, season, establishment, variety_name}|None, crop_day, events: [{key, date_from, date_to, estimated, source_page, products: [{product, kg_min, kg_max}], notes}], notes}`.
`GET /lands/{land_id}/calendar?on=` with `owned_land`; `Unprocessable` -> 422.

Amounts: `fertilizer_advice(..., save=False)`, `aman_type` `B.Aman` when direct seeded, soil test from the latest saved fertilizer advice of the same season created after the cycle. Not exactly one option, or refused: no products, note `see_fertilizer_tab`.

- [ ] Tests: no cycle; dates and urea splits (urea kg in urea_2 = urea_3 = basal urea); several options -> `see_fertilizer_tab`; harvested cycle -> `cycle None`; other farmer 404; calendar request saves no advice record.
- [ ] Implement, run all backend tests.

### 3. Chat tool
Modify `agent/tools.py` (`get_crop_calendar(config, land_id=None)`, added to `ALL_TOOLS`), `agent/graph.py` (prompt rule: say "আনুমানিক"/"estimated" for every estimated date).

- [ ] Test: tool returns events with `estimated`; refuses another farmer's land.
- [ ] Implement, run all backend tests.

### 4. Web
Modify `lib/types.ts`, `lib/endpoints.ts`, `lib/i18n-en.ts`, `lib/i18n-bn.ts`, `components/land/land-detail.tsx`; create `components/land/calendar-tab.tsx`; tool label `chat.tool.get_crop_calendar`.

- [ ] Implement: tab `calendar` after overview; groups this week / later / past; estimated badge; loading, error, no-cycle states.
- [ ] `npm run lint && npm run build`.

### 5. Android screen
Create `data/models/crop_calendar.dart`, `features/calendar/calendar_tab.dart`; modify `data/api/agri_api.dart`, `land_detail_screen.dart`, `strings_en.dart`, `strings_bn.dart`.

`CropCalendar.fromJson`, `AgriApi.cropCalendar(String landId)`, `groupOf(CalendarEvent e, DateTime today) -> EventGroup {thisWeek, later, past, undated}`.

- [ ] Test `test/crop_calendar_test.dart`: parsing, grouping at today+6 and today+7.
- [ ] Implement, `flutter analyze && flutter test`.

### 6. Android reminders
Create `core/notifications/reminder_plan.dart` (pure) and `reminder_service.dart`; modify `app.dart`, `settings_screen.dart`, `pubspec.yaml`, `tool/patch_android.py`, the Android manifest and Gradle file.

`planReminders(List<LandCalendar> calendars, DateTime now) -> List<Reminder>`; `ReminderService.setEnabled(bool) -> Future<bool>`, `sync()`, `cancelAll()`.

- [ ] Test `test/reminder_plan_test.dart`: 07:00 of the start date, past ones skipped, undated skipped, unique ids.
- [ ] Implement; sync on sign-in, app resume and cycle change; cancel on sign-out.
- [ ] `flutter analyze && flutter test`; `flutter build apk --debug` if an Android SDK is present.

### 7. Docs and version
- [ ] README feature table and API table, `backend/CONTEXT.md` (assumption A11 = the 65-day PI estimate, changelog 0.5.0), version 0.5.0.
