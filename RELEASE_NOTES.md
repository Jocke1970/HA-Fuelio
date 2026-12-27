# HA-Fuelio 2026.12.0b15 – Premium compact header and ZIP freshness 🚗✨

- Refine the desktop top card with icon-led metrics, stronger typographic hierarchy and compact accent lines; preserve the two independent Overview/Statistics tabs and responsive 2×2 layout.
- Show the latest local source ZIP modification timestamp directly under the main title even while both expanders are collapsed. This comes from the existing `last_app_sync` sensor (source file mtime), **not** from the latest trip or the time the integration polled.
- Show a compact source-age indicator: **Aktuell** under 24 hours, **Över 24 h** after 24 hours, **Över 48 h** after 48 hours, neutral when timestamp is missing/invalid/future-skewed. An old ZIP is not proof of rclone failure or a missing scheduled sync; no new journeys may have been recorded.
- Reevaluate the status when Home Assistant sends new state updates, even if the Fuelio sensor values are unchanged. No new sensors, data fetching, writes or Recorder records.
- Add frontend regressions for threshold boundaries, unavailable/future timestamps and collapsed-header visibility. Keep speed profiles introduced in b14 unchanged.

# HA-Fuelio 2026.12.0b14 – TripLogFile-linked speed profiles 🚗📊

- Import route `.data` speed summaries from the read-only `routes/` folder beside the configured vehicle ZIP, using the **exact** `TripLogFile` key recorded in Fuelio's TripLog CSV.
- Optionally show a compact five-band elapsed-time-weighted speed profile beneath expanded trip details with `show_speed_profiles: true` (default: disabled); unmatched trips remain unchanged.
- Limit reads to the selected vehicle's actual TripLog IDs, never guess from timestamps or enumerate unrelated route files; reject ambiguous duplicate identifiers and skip missing/invalid or oversized DATA files.
- Keep source ZIPs and route files untouched. Do not expose GPS coordinates or route identifiers in API responses or HA sensor attributes.
- Verified seven original route identifiers against the newer CSV export; repository CI tests the parser, trip lookup, frontend and translations. Live Home Assistant verification is still required before a stable release.
- This note describes the b14 **candidate on dev**; publishing a HACS prerelease requires an actual GitHub prerelease pointing at the tested beta commit.

# HA-Fuelio 2026.12.0b14 – Compact overview/statistics tabs 🚗📊

- Show **Översikt** and **Statistik** side by side, each taking half the compact dashboard width.
- Include descriptive 📋 / 📊 icons, chevrons and a subtle selected-state accent.
- Keep expanded content full-width beneath the tabs. No backend, trip data or fuel logic changes.
- Supersedes b12 with a new HACS-visible prerelease version; install from a published GitHub prerelease (a beta branch commit alone is not HACS-installable).

# HA-Fuelio 2026.12.0b12 – Compact Premium dashboard 🚗✨

- Redesign the desktop Lovelace card to open as a compact header with four live facts: most recent trip date, ODO, monthly ODO distance and theoretical range remaining.
- Move the previous six KPI tiles, ZIP/status indicators and Tank & räckvidd/Calibration into an independent **Översikt** accordion, initially closed.
- Put all previously accepted two-column overview statistic tiles and detailed sections, including the on-demand individual trip journal, under a separate **Statistik** accordion, initially closed. Inner expanders continue their existing behavior.
- Both top-level groups can remain open at once; no content or interactive chart/calibration controls are removed.
- Responsive layout shifts the four header metrics to 2x2 at narrow card widths. No parser, backend, sensor, ZIP, privacy or Recorder changes.
- Regression tests cover the compact default, four header metrics, independent top-level expanders and unchanged nested controls. Includes b11's physical-tank-capacity fix.
- Main remains stable for real Home Assistant beta verification.

# HA-Fuelio 2026.12.0b11 – physical tank capacity forecast hotfix ⛽

- Correct automatic remaining-fuel/range forecasts for intermediate partial refills: process chronological tank intervals and cap estimated fuel at physical tank capacity immediately after each refill, not just after all consumption is subtracted.
- Reproduced the reported issue with a synthetic 60 L vehicle, 54.89 L partial refill, 1,093 km since calibration and 269 km since last refill. With 5.688 L/100 km this should give approximately 44.70 L remaining and 786 km range; previous code could report 52.72 L / 926.9 km by carrying impossible overfill.
- Expose limited diagnostics `fuel_capacity_overflow_l` and `fuel_capacity_clamps` on forecast sensors and align `fuel_available_since_calibration_l` with physically accepted refill volume.
- Does not modify original ZIP, tanking history or recorded trips; no new sensors. This beta is intentionally separate from the planned compact dashboard layout, which moves to a later beta.
- New synthetic regression for the actual issue. Keep main stable.

# HA-Fuelio 2026.12.0b10 – chronological trip journey 🚗🧭

- Rework expanded individual trips into a single compact **Start time + address → trip metrics → Stop time + address** layout, with subtle dividers.
- Show StartDate and EndDate times beside their respective location labels, never infer missing start time; display the calendar date where a trip crosses midnight.
- Keep the existing collapsed row's distance/time for quick scanning. Reuse existing trip duration, average/maximum speed, and estimated cost without duplicating distance in the expanded panel.
- Optional place labels still require `show_trip_locations: true`; when disabled, start/stop times remain visible without addresses.
- All existing page/week/day summaries, RAM cache, authenticated API, HTML escaping, read-only ZIP and existing sensors remain unchanged. No new location exposure or Recorder data.
- Frontend tests verify chronological DOM order, normal and overnight times, missing start times, private labels and HTML escaping. Main stays untouched.

# HA-Fuelio 2026.12.0b9 – Premium trip details & opt-in start/stop labels 🚙📍

- Improve the existing nested Resestatistik trip-history UI: subtle icons for week, day, time, distance and trip metrics, plus a compact start → stop timeline.
- Use readable duration formatting in daily/weekly summaries and expanded trips: e.g. 397.7 min becomes 6 h 38 min.
- Optionally include Fuelio's StartName and EndName (address/place labels) in on-demand trip pages. This must be explicitly enabled by adding `show_trip_locations: true` to the Lovelace card config; defaults to false.
- Normalize and limit displayed place names to 140 characters and escape HTML. Empty labels show a neutral fallback. ZIP remains read-only, GPS coordinates, route geometry, VIN and raw rows are never returned.
- Isolate optional place-bearing and place-free data in separate bounded RAM cache entries; no new sensors, Recorder entries, persistent history or background reads.
- The API permits the opt-in flag for authenticated Home Assistant users; do not assume per-user authorization for sensitive places.
- Synthetic backend + frontend regression covers opt-in behavior, privacy, HTML escaping, formatting and old UI actions. Existing on-demand API paging, speed unit fix and stable main preserved.

# HA-Fuelio 2026.12.0b8 – weekly and daily trip subtotals 📅🚗

- Add an ISO-week heading and a subtler day heading within Resestatistik → Enskilda resor, showing trip count, distance and total driving time for each period.
- Aggregate from the whole selected month rather than just the current 30-trip page, so page boundaries never undercount a day's or week's total.
- Display trip time compactly underneath its day heading; retain click-to-expand trip metrics and paging.
- API adds bounded groups.weeks and groups.days metadata alongside existing trip items. Week totals intentionally include only trips in the requested month when a week spans two months.
- No additional entities or Recorder history; ZIP stays read-only and GPS/place fields remain private. Backend speed conversion from b7 and stable main untouched.
- Regression tests cover month-wide group totals, paging and rendered separators.

# HA-Fuelio 2026.12.0b7 – correct trip speed units 🚗

- Convert `TripAvgSpeed` and `TripTopSpeed` from Fuelio's stored **m/s** values to **km/h** in the on-demand trip-details API (multiply by 3.6).
- Verified against the uploaded vehicle-2 Fuelio ZIP: reported TripAvgSpeed matches TripDist / TripDuration when converted.
- Synthetic regression confirms 18 km in 25 min is 43.2 km/h from raw 12 m/s; top speed 25 m/s displays as 90 km/h.
- No changes to the ZIP, existing aggregate trip statistics, navigation, cache, individual trip UI, or stable `main` branch.

# HA-Fuelio 2026.12.0b6 – compact individual trip cards 🚙

- Fix narrow-dashboard layout: individual trip rows no longer reuse the three-column expense CSS grid, which forced dates and distances into single-word vertical wrapping.
- Give trip entries dedicated compact full-width flex rows, left-aligned timestamps, right-aligned distance and expansion chevrons, consistent separators, and clearer page navigation.
- Expanded trips now have a two-column detail grid for duration, average/maximum speed, and estimated cost; no additional backend data is exposed.
- Add regression checks that forbid the expense-grid markup in the trip section.
- Preserve the already-live-verified 34 December trips, 30-per-page API, privacy filtering, read-only ZIP loading, existing dashboards and stable main branch.

# HA-Fuelio 2026.12.0b5 🚗📊

- New on-demand individual trip details under the existing **Resestatistik** desktop expander: selected month, date/time, distance, duration, average and maximum speed, estimated cost, and paging.
- Authenticated read-only `/api/fuelio/trips` resolves the requested vehicle through its monthly summary sensor in Home Assistant's entity registry; no exposure of cross-vehicle data.
- Read a bounded Fuelio ZIP in an executor when the user requests a month; retain at most three monthly projections in RAM and invalidate stale months on ZIP mtime or size change.
- Return a strict field allowlist only: no route geometry, GPS coordinates, place names, notes, vehicle identifiers or raw CSV rows. 30 trips per page and no new sensors or Recorder history.
- Synthetic unit tests for metric conversion, filtering, pagination, future trips, ZIP handling and privacy. Frontend regression covers lazy API calls and nested expanders.
- Keep existing cost, range, trip-summary calculations and accepted dashboard layout untouched. `main` remains stable at `2026.11.2`.

# HA-Fuelio 2026.12.0b4 🚗🔧

- Allow changing the local Fuelio sync ZIP path in the integration's existing Home Assistant Configure/Options dialog, alongside the optional calendar toggle.
- Resolve relative and absolute paths against the Home Assistant config folder; reject directory traversal and symlinks pointing outside the configuration folder.
- Parse/validate the newly selected ZIP before saving; leave the active path unchanged on errors. Reject a file already selected by another Fuelio config entry.
- Preserve the existing config entry, entity unique IDs, range calibration and calendar settings. The existing option-update listener reloads the integration to read the new ZIP.
- Add synthetic path validation tests; keep the validated fixed 11-panel UI layout and read-only import behavior untouched.
- The Fuelio Drive/rclone include filters remain external to the integration. The unused experimental rclone selector script was removed from dev.

# HA-Fuelio 2026.12.0b3 🔧

- Repair expense-detail lookup when the localized sensor and the configured monthly summary have different historical prefixes. Resolve using same-device integration unique IDs where available, irrespective of Swedish/English display names or manual renames.
- Support optional explicit `expense_details_entity` on the desktop card for Home Assistant frontends without sufficient registry metadata. This uses the user's exact real sensor ID and keeps existing entity keys untouched.
- Preserve the previously accepted 11-section accordion, all existing accounting calculations and main/stable branch.
- Regression covers Swedish localized sensor ID, different prefixes, cross-device exclusion and explicit configuration.

# HA-Fuelio 2026.12.0b2 🔧

- Fix selected-month itemized expenses for Swedish Home Assistant installations whose new sensor is named `sensor.*_bokforda_utgiftsposter` instead of the English `*_booked_expense_entries`.
- Use the configured vehicle's entity prefix first, preserving cross-vehicle isolation and registry-based renamed-entity lookup.
- Add a real-name regression test with a Swedish sensor ID and no exposed entity registry, including month-total reconciliation and isolation from other vehicles.
- No changes to expense data, the accepted accordion layout, or the source CSV.

# HA-Fuelio 2026.12.0b1 🌍💳

Shared desktop/mobile language catalogs and selected-month booked expense detail view.

- Add dedicated, bounded expense-detail sensor (43 sensors total) exposing the 64 newest booked, non-income, non-template, non-future expense records with date, category, amount and optional short title; no raw rows, identifiers or GPS.
- Add a default-closed **Specificerade utgifter / Itemized expenses** sub-expander within Costs, following the currently selected month, listing individual entries and reconciling against the selected month's booked non-fuel total when detail coverage is complete.
- Clearly identify partial history and avoid pretending an incomplete 64-row subset is a full month.
- Move the shared Swedish and English frontend text catalogs into `www/i18n/{sv,en}.json` and load through a shared local `fuelio-i18n.js` module, leaving existing native Home Assistant backend translation files intact. Unsupported locales use English.
- Add parsing, UI and language regression checks, keeping the accepted 11-section desktop accordion unchanged.
- Note: the initial frontend migration uses a compatibility bridge for older templates, while new expense UI is keyed explicitly. Do not equate this with a completed per-element key migration.
- No changes to Fuelio export files, calibration logic, source entity IDs, the existing 42 sensors or main/stable release.

# HA-Fuelio 2026.11.3b5 🧩🚙

Unified compact dashboard accordion polish.

- Combine the four overview expanders and seven dashboard sections into one ordered responsive 2-column grid (11 tiles).
- Show only the icon and centered heading in collapsed tiles, with all details revealed on click.
- Open exactly one expander at a time; the open panel occupies the full row while its former row partner is hidden (not displaced).
- Keep Version information as the final always-full-width tile.
- Retain the six headline KPIs and Tank & range in their existing full-width position above the expander grid.
- Preserve annual reports, trip statistics, charts, booked/estimated costs, recorded fuel data and calibration semantics.
- Update and run desktop/mobile regressions in the beta publishing workflow; ensure README, manifest and card versions stay consistent.
- No backend sensor, entity ID, CSV parser, range forecast or Fuelio source/write-back changes.
- Stable 2026.11.2 stays on main pending real Home Assistant visual validation.

# HA-Fuelio 2026.11.3b4 🚗📐

Compact overview formatting polish, following the 3b3 2×2 layout fix.

- Keep odometer values on one line with `km` centered underneath in the four-card overview.
- Keep fuel-consumption numbers on one line with `L/100 km` centered underneath.
- Show whole SEK (no öre) for the collapsed **Booked expenses** monthly and yearly values; preserve precise amounts in the detailed sections and underlying data.
- Shorten the fourth overview heading to **Körkostnad** / **Driving cost** while retaining `kr/km` with the values.
- Tighten summary typography and horizontal padding for normal HA card widths.
- Keep calculations, all entities, tank/range calibration and mobile card unchanged.
- Tested source expectations updated; `main` remains stable at `2026.11.2` pending live HA visual validation.

# HA-Fuelio 2026.11.3b3 🧩

- Lower the overview 2×2 card-grid breakpoint from 430 px to 340 px to fit standard Home Assistant columns.
- Center overview row labels and Tank & range stat content.
- Preserve existing data, calculations and all entity IDs.

# HA-Fuelio 2026.11.3b2 📐✨

Responsive 2×2 overview polish.

- Lower the four-card overview breakpoint to 430 px so normal dashboard columns render the intended 2×2 grid instead of falling back to a 1×4 stack.
- Keep true narrow/mobile layouts single-column.
- Center label, primary value and detail text in the six KPI tiles at the top of the desktop dashboard.
- Preserve the centered summary-card titles, paired key values, full-width expansion behavior and existing calculations.
- No backend, entity, data-model or calibration changes.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.3b2`.
- Release flow remains `dev → beta → main`; stable `2026.11.2` stays on `main` pending real-HA visual validation.

# HA-Fuelio 2026.11.3b1 🧩📐

Centered 2×2 overview summary cards.

- Redesign the four compact overview expanders — Odometer, Fuel, Booked expenses and Estimated driving cost/km — as a centered 2×2 card grid on desktop.
- Keep two equally weighted key values visible in every collapsed card beneath a centered title.
- Make the whole card clickable and keep the chevron unobtrusive in the top-right corner.
- Expand an opened overview card across the full two-column summary-grid width.
- Keep detailed rows centered inside the opened card.
- Fall back to a single-column summary grid on narrow layouts.
- Keep Tank & range first and full-width above the four summary cards.
- Preserve all existing calculations, entities, expand/collapse state and backend behavior; this release is frontend layout only.
- Sync desktop/mobile card versions and documentation to `2026.11.3b1`.
- Release flow remains `dev → beta → main`; stable `2026.11.2` stays on `main` pending real-HA visual validation.

# HA-Fuelio 2026.11.2 ⛽🎯✅

Stable OBD fuel-left calibration release.

- Promote the live-validated `2026.11.2b1` OBD fuel-left calibration to stable.
- Keep fuel-left as the primary current-tank anchor, with optional range and OBD average-consumption consistency checks.
- Preserve forward counting from the OBD snapshot using ODO distance and later partial fills.
- Preserve automatic reset on the next primary full fill-up and the legacy range-only fallback.
- Keep desktop/mobile English/Swedish calibration UI and all existing sensor/entity IDs unchanged.
- Include the Contributors acknowledgement in the stable README.
- No new sensors or source/write-back changes from the validated beta.
- Complete the release path `dev → beta → main`.

# HA-Fuelio 2026.11.2b1 ⛽🎯

OBD fuel-left calibration for the current tank.

- Add a new `calibrate_fuel_left` Home Assistant service with required `fuel_left_l` and optional `range_km` / `consumption_l_per_100km` inputs.
- Treat OBD-reported fuel left as the primary current-tank anchor instead of forcing fuel remaining to be derived only from a historical full fill-up.
- If range and OBD average consumption are both provided, validate that `fuel_left / range × 100` agrees with the OBD consumption within a bounded tolerance before accepting the snapshot.
- Use OBD consumption when supplied; otherwise infer consumption from fuel-left + range, or fall back to the automatic Fuelio basis when only fuel-left is provided.
- After calibration, count fuel forward from the OBD snapshot using ODO distance and later recorded partial fills.
- Clear the fuel-left calibration automatically on the next registered primary full fill-up, matching existing manual-calibration lifecycle semantics.
- Keep the legacy range-only calibration available when fuel-left is left blank.
- Add desktop/mobile calibration fields for fuel left, range and OBD average consumption, with English/Swedish UI text.
- Add regression coverage using a `44.38 L / 789 km / 5.6 L/100 km` OBD snapshot plus forward-counting and inconsistency rejection tests.
- Preserve all existing sensor/entity IDs and the read-only Fuelio ZIP contract; no new sensors are added.
- Release flow remains `dev → beta → main`; stable `2026.11.1` stays on `main` pending real-HA beta validation.

# HA-Fuelio 2026.11.1 🌐📅✅

Stable bilingual integration and calendar-options release.

- Promote the bilingual English/Swedish integration UI from `2026.11.1b1` to stable.
- Keep all 42 sensor friendly names localized through Home Assistant translation keys.
- Keep config flow, options, range-calibration services and both bundled dashboard cards bilingual.
- Keep the Fuelio calendar optional through **Configure**, defaulting to enabled for backward compatibility.
- Preserve the English-only repository documentation policy.
- Preserve existing sensor unique IDs/entity IDs and the calendar unique ID.
- No source ZIP, write-back, statistics or dashboard-layout logic changes from the validated beta.
- Complete the release path `dev → beta → main`.

# HA-Fuelio 2026.11.1b1 🌐📅

Bilingual integration UI and optional calendar platform.

- Add English/Swedish Home Assistant translations for config flow, options, all 42 sensor friendly names and range-calibration services.
- Update both bundled dashboard cards to follow the Home Assistant/browser language while preserving the existing Swedish UI as the Swedish locale.
- Replace stale "development build" configuration text and use a language-neutral config-entry title for new installations.
- Add an Options Flow with **Enable Fuelio calendar**, defaulting to **on** so existing installations preserve the 2026.11.0 behavior.
- Reload the config entry when options change; disabling the calendar leaves all sensor/dashboard functionality intact.
- Use canonical English fallback category labels in aggregate data (`Uncategorized`, `Other categories`); the Swedish dashboard localizes those presentation labels.
- Make fixed calendar metadata more language-neutral (`ODO`, note marker) while retaining Fuelio user-entered titles/categories unchanged.
- Standardize repository documentation in English and add EN/SV translation-parity regression coverage.
- Preserve existing sensor unique IDs/entity IDs and the calendar unique ID. No source ZIP or write-back behavior changes.
- Release flow remains `dev → beta → main`; stable `2026.11.0` stays on `main` until this beta is live-tested.

# HA-Fuelio 2026.11.0 🚙✅

Stable November 2026 release.

Promoted from beta.11 after live Home Assistant validation of the complete desktop/mobile flow and final UI polish.

- Stable dashboard architecture with compact summary expanders, Tank & range first, Trip statistics drill-down and inline graphs.
- Trip statistics supports year → month → ISO week → day, with TripDist kept separate from ODO checkpoints and rolling 3-period averages on single-series charts.
- Read-only Fuelio calendar includes timed TripLog journeys plus sanitized current/future cost events.
- Measured full→full fuel-economy windows feed the range model with safe fallbacks and manual current-tank calibration.
- Top status chips are left-aligned, wrap cleanly and retain readable availability/sync/latest-trip hierarchy.
- Source remains the local Fuelio ZIP only; no write-back to Fuelio.
- No entity-ID migration in this stable release. Existing 42 sensors plus the existing calendar entity remain intact.
- Release path completed as `dev → beta → main`.

# HA-Fuelio 2026.11.0b11 ✨🚙

Top status-chip polish before stable promotion.

- Move the header status chips into a dedicated left-aligned row beneath the title.
- Let the row wrap naturally from the left so **Latest trip** no longer appears as an orphaned right-aligned chip on narrow layouts.
- Give **Data available** a subtle positive tint, keep **ZIP updated** as the primary neutral status, and visually tone down **Latest trip**.
- Keep all dashboard calculations, overview ordering, Trip statistics and entity contracts unchanged.
- No new sensors, backend storage, write-back or data-model changes.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b11`.
- Release flow remains `dev → beta → main`; after final real-HA visual validation, this beta is intended for stable promotion.

# HA-Fuelio 2026.11.0b10 🧹🚙

Final beta layout polish before stable review.

- Move the lifetime trip summary (**trip count · logged km · travel time**) into the top of **Trip statistics**.
- Remove that summary from the gap between the top overview and the dashboard section list.
- Keep the summary labelled **Since import start** inside Trip statistics.
- Preserve the b9 overview order and compact summary expanders unchanged.
- No new sensors, backend storage, write-back or data-model changes.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b10`.
- Release flow remains `dev → beta → main`; stable promotion should follow successful real-HA validation of this final beta layout.

# HA-Fuelio 2026.11.0b9 🧭🚙

Overview order and odometer summary polish.

- Move **Tank & range** to the first position in the top overview.
- Convert **Odometer** into the same compact summary-expander model as the other overview groups.
- Keep **Current** odometer + **Month** distance visible directly in the collapsed Odometer header.
- Reveal monthly ODO detail, year distance and import-lifetime distance only when Odometer is expanded.
- Keep Fuel, Booked expenses and Estimated driving cost/km as compact summary expanders.
- No new sensors, backend storage, write-back or data-model changes.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b9`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before stable promotion.

# HA-Fuelio 2026.11.0b8 🧩🚙

Compact overview summary expanders.

- Convert **Fuel**, **Booked expenses** and **Estimated driving cost/km** in the top overview into compact summary expanders.
- Keep the most useful values visible directly in each collapsed header row:
  - Fuel: latest reported consumption + running average.
  - Booked costs: current month + current year.
  - Estimated driving cost/km: current month + current year.
- Expanding a group reveals secondary detail rows while preserving the same calculations and data source.
- Keep **Odometer** as a normal always-visible overview card.
- Keep all main dashboard sections collapsed by default as introduced in b7.
- No new sensors, backend storage, write-back path or data-model changes.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b8`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before stable promotion.

# HA-Fuelio 2026.11.0b7 📊🚙

Inline Trip statistics graphs and calmer dashboard defaults.

- Start all main desktop dashboard sections collapsed by default.
- Add a nested **Chart** expander inside **Trip statistics** that follows the same selected year/month/week/day period; no duplicate period selectors.
- Keep **TripDist vs ODO distance** as a clean two-line comparison without smoothing.
- Render **Trip count**, **Travel time** and **Average/trip** as actual-period bars with a rolling **3-period mean** line overlaid.
- The rolling window follows chart granularity automatically: year charts use months, month charts use ISO weeks, and week charts use days.
- Keep day as the terminal statistics level; no per-trip one-point graph is invented.
- Reuse the existing bounded ZIP-derived trip statistics and self-contained SVG renderer. No new sensors, storage, write-back or external chart dependency.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b7`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before stable promotion.

# HA-Fuelio 2026.11.0b6 📈🚙

Trip-statistics drill-down charts.

- Add clickable charts to **Trip statistics** for year, month and week levels.
- **TripDist** and **ODO distance** share a two-series line chart so their divergence can be inspected over time without treating either as authoritative for the other.
- Add dedicated charts for trip count, total travel time and average distance per trip.
- Drill charts down exactly one level: year → months, month → ISO weeks, week → days.
- Keep day as the terminal statistics level; it deliberately has no one-point chart because per-trip day charts would require a different data model.
- Reuse the existing self-contained SVG chart modal and the b5 bounded ZIP-derived trip-statistics attributes. No new sensors, no new backend storage and no external chart dependency are introduced.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b6`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before stable promotion.

# HA-Fuelio 2026.11.0b5 🚙📊

Hierarchical trip statistics plus calendar polish.

- Add a bounded **Trip statistics** drill-down in the desktop card with levels **Year → Month → Week → Day**.
- Only the selected statistics level is expanded; selectors are scoped to the chosen year/week.
- Show the same core metrics at every level: Fuelio `TripDist`, ODO-checkpoint distance, trip count, total travel time and average distance per trip.
- Keep `TripDist` and ODO as deliberately separate measurements; do not force them to match.
- Compute all trip statistics from the current Fuelio ZIP on each coordinator refresh. No HA-Fuelio history database, cache file or write-back path is introduced.
- Bound statistics to 40 years, 120 months, 160 ISO weeks and 400 trip days in Home Assistant attributes.
- Remove `TripCategory` from trip calendar projection/presentation; sanitized trip title and note remain available.
- Preserve all 42 sensor unique IDs/entity IDs and the existing calendar entity; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b5`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before stable promotion.

# HA-Fuelio 2026.11.0b4 🚗📅

Richer read-only Fuelio calendar with journey timeline.

- Extend the existing Fuelio calendar with the latest **256 TripLog journeys** as timed Home Assistant events.
- Use Fuelio `StartDate`/`EndDate` for event time and `TripDist` for the displayed journey distance; do not derive trip distance from odometer differences.
- Treat `EndOdo` only as an odometer checkpoint. A zero/blank `StartOdo` is valid and is not treated as broken data.
- Show sanitized TripLog title/category/note when present, plus trip duration and ending odometer.
- Keep GPS coordinates, route geometry, start/end place names, internal IDs, vehicle identifiers and raw TripLog rows out of the calendar projection.
- Enrich current/future cost events with sanitized Fuelio cost title and `Notes` when available, while retaining category, amount and maintenance/expense classification.
- Keep separate bounds of **256 trip events + 256 cost events** to avoid unbounded HA state/memory growth.
- Keep templates, incomes and moving estimated-refuel forecasts excluded.
- Preserve the existing calendar entity and all 42 sensor unique IDs/entity IDs; total integration entity count remains **43**.
- Sync manifest, desktop/mobile card versions and documentation to `2026.11.0b4`.
- Release flow remains `dev → beta → main`; real Home Assistant validation is required before any stable promotion.

# HA-Fuelio 2026.11.0b3 📅🚙

Read-only Fuelio calendar.

- Add a `calendar` platform alongside the existing 42 sensors. The integration now exposes one read-only Fuelio calendar entity without adding sensor entities.
- Project non-template, non-income Fuelio `Costs` rows dated today or later into bounded all-day Home Assistant calendar events.
- Keep calendar data privacy-safe: only date, sanitized cost category, amount and coarse event kind are retained. Fuelio cost titles, notes, internal IDs, registration/VIN-like vehicle data and raw rows are not exposed.
- Mark categories containing the Fuelio category names `Underhåll`, `Service` or `Reparation` as maintenance events; other rows remain general expense events.
- Cap the in-memory calendar projection at 256 events.
- Deliberately exclude `isTemplate=1` rows until Fuelio template/realized-obligation semantics are validated.
- Deliberately exclude estimated next fuel-up from the calendar in b3 because that forecast can move as range and driving pace change.
- Reuse the existing five-minute local ZIP coordinator; no second poller, external calendar account or write-back path is introduced.
- Add synthetic parser privacy/regression coverage and release-tree checks for the calendar platform.
- Release flow remains `dev → beta → main`; real Home Assistant validation of the calendar entity is required before stable promotion.

# HA-Fuelio 2026.11.0b2 📱⛽

Dedicated mobile dashboard.

- Add a separate bundled `ha-fuelio-mobile-card.js` for phone dashboards while keeping the full desktop card independent.
- Mobile overview focuses on odometer, ZIP sync, estimated tank status/range, distance since fuel-up, consumption, current-month spending and cost/km.
- Replace the large tank metrics with a compact horizontal tank bar based on estimated litres versus Fuelio tank capacity.
- Show a clear **RESERV** state only when estimated remaining range is known and strictly below **75 km**; unknown/unavailable range never triggers a reserve warning.
- Keep range calibration in the collapsed **Mer information** section, including the existing automatic-clear behavior on the next primary-tank fill-up.
- Surface measured full→full consumption/trend in the details section when available.
- Serve the mobile card directly at `/fuelio/ha-fuelio-mobile-card.js`; no new sensors or backend data are required.
- Sensor count remains **42** and the desktop card retains its existing feature set.
- Add synthetic mobile-card regressions for reserve threshold, unavailable range, compact monthly data, entity resolution and range calibration.
- Release flow remains `dev → beta → main`; validate the mobile layout in real Home Assistant before stable promotion.

# HA-Fuelio 2026.11.0b1 🚙📊

Measured full-to-full fuel economy and safer automatic range forecasting.

- Add a pure `fuel_economy.py` engine that derives consumption from Fuelio full-tank anchors instead of trusting reported `l/100km` alone.
- Bank partial fills into the next full-tank window and calculate aggregate consumption as total fuel / total distance; short windows never get equal weight with long windows.
- Reject implausible windows and expose aggregate anomaly/exclusion counts. Fuelio `Missed` and `ExcludeDistance` flags invalidate affected measurement windows.
- Keep tanks separated and avoid mixing Fuelio fuel types inside a measured window.
- Expose measured-window count, weighted/recent/latest L/100 km, latest-five trend, confidence, anomaly count and exclusion count in the existing range-forecast attributes.
- Automatic range-basis precedence is now: persisted manual calibration → recent measured full-to-full basis → Fuelio latest-two reported consumption fallback.
- Manual current-tank calibration semantics from b17 are unchanged and still clear only when the latest actual primary-tank fill-up changes.
- No new Home Assistant entities; sensor count remains **42**. The source remains local Fuelio ZIP only and read-only.
- Add synthetic regression tests for full→partial→full banking, distance weighting, `Missed`/`ExcludeDistance`, implausible windows, confidence/trend and parser fallback behavior.
- Version calendar rolls to **2026.11.0b1**. Release flow remains `dev → beta → main`; real-HA validation is required before any stable promotion.

# HA-Fuelio 2026.10.0b17 🛠️

Range-calibration persistence and setup robustness.

- Replace the b16 calibration reset anchor based on **primary fill-up count** with an opaque marker for the **latest actual primary-tank fill-up**.
- Historical/backfilled Fuelio tank records no longer look like a new tanking and therefore no longer clear an active calibration.
- A genuinely new latest primary-tank fill-up still clears the manual range calibration automatically.
- Migrate existing b16 calibration state without forcing a reset when no newer fill-up occurred after calibration.
- Move Fuelio service registration from per-config-entry setup into integration-global `async_setup`.
- Keep the current ZIP parser and 42-sensor data model unchanged.
- Frontend remains HACS-managed at `/fuelio/ha-fuelio-card.js`.

# HA-Fuelio 2026.10.0b16 🎯

Current-tank range calibration.

- Add a **Calibrate** button to **Tank & range**.
- Enter the vehicle computer's current remaining range in kilometres; HA-Fuelio derives a temporary L/100 km basis so the theoretical range matches that value at the calibration moment.
- The calibrated consumption basis then continues to count range down normally as new odometer data arrives; the entered range is not frozen.
- Persist the override locally in Home Assistant across integration reloads/restarts. Nothing is written back to Fuelio or the source ZIP.
- Automatically discard the override on the next registered **primary-tank fill-up**, so new Fuelio fuel/distance information becomes authoritative again.
- Add an explicit **Restore automatic** action while manual calibration is active.
- Forecast attributes expose automatic vs manual consumption basis and calibration state for transparent UI/status.
- No new entities: sensor count remains **42**.
- Frontend remains HACS-managed at `/fuelio/ha-fuelio-card.js`.

# HA-Fuelio 2026.10.0b15 🧹

Permanent HACS-managed frontend delivery.

- Serve the bundled Lovelace card directly from the integration at `/fuelio/ha-fuelio-card.js` using Home Assistant's async static-path API with cache headers disabled.
- Remove the need to manually copy `ha-fuelio-card.js` into `/config/www` after every beta.
- Remove the need to bump a `?v=...` query string for every beta.
- One-time migration: replace the existing Lovelace resource URL with `/fuelio/ha-fuelio-card.js` (JavaScript module), then future beta updates are HACS-only.
- The legacy `/config/www/ha-fuelio-card.js` can be deleted after the resource has been switched and verified.
- Do not auto-load the card with `add_extra_js_url`; keep it as a normal Lovelace resource to avoid frontend custom-element load-order races in panel views.
- Sensor model remains unchanged at **42 entities**. The Service & maintenance fix from b14 is retained.

# HA-Fuelio 2026.10.0b14 🔧

Service & maintenance cost visibility fix.

- Replace the placeholder-only **Service & maintenance** section with real cost summaries from existing Fuelio category aggregates.
- Show maintenance/service/repair costs for:
  - the month selected in **Kostnader**
  - the year selected in **Annual overview**
  - the full imported period
- Match Fuelio category names containing `Underhåll`, `Service` or `Reparation`; unrelated categories such as the source category `Tjänster` are not included.
- Existing booked cost totals are unchanged; this release fixes presentation/visibility only.
- No new sensors or unique-ID/entity-ID changes. Sensor count remains **42**.
- Frontend version becomes **2026.10.0b14**.

Update the beta through HACS and restart Home Assistant. The Lovelace resource cache-bust should use `/local/ha-fuelio-card.js?v=2026.10.0b14` after the updated card file is in `/config/www`.

# HA-Fuelio v0.1.0-beta.13 🚙📈

Interactive drill-down charts for the desktop Fuelio dashboard.

- Make selected KPI and annual-report tiles clickable and open an internal modal without leaving the dashboard.
- Add a self-contained SVG chart engine; no Chart.js, ApexCharts, Browser Mod or other frontend dependency is required.
- Initial graph set uses existing bounded monthly/yearly aggregate attributes only:
  - booked fuel + non-fuel costs per month (stacked bars)
  - observed ODO distance per month
  - purchased litres per month
  - booked total SEK/ODO-km versus estimated total SEK/km
  - annual non-fuel expense categories
- Annual graphs follow the independent year selector. Current-period KPI graphs use the current calendar year.
- Native SVG titles provide hover values, with theme-aware HA colors, modal close button, backdrop close and Escape-key close.
- Missing monthly metrics stay unavailable; they are never silently plotted as zero.
- Backend data model and sensor count remain unchanged at **42**. Beta.13 is primarily a frontend interaction release on the beta.12/beta.11 backend.

Upgrade through HACS, restart Home Assistant, copy the updated `ha-fuelio-card.js` to `/config/www`, update the existing resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.13`, and hard-refresh.

# HA-Fuelio v0.1.0-beta.12 🚙📊

Annual reporting on top of the beta.11 parser fix.

- Add a full-width **Annual overview** section with an independent year selector (up to the existing 40-year bounded history).
- Annual headline metrics: observed ODO distance, logged trip count, mean logged trip length, purchased litres, fill-up count and average reported L/100 km.
- Annual cost summary: booked fuel, non-fuel and total spending; booked total SEK/ODO-km; estimated consumed-fuel cost and estimated total SEK/km.
- Annual fuel/efficiency summary: weighted actual average fuel price (booked fuel spend ÷ purchased litres), yearly min/max positive unit price, yearly min/max reported consumption and number of valid consumption observations.
- Show **every aggregated expense category for the selected year** (bounded by the existing category privacy/size rules).
- Enrich the existing `years` attribute objects on `Monthly cost breakdown`; no new entities are created. Sensor count remains **42** and existing unique IDs/entity IDs stay unchanged.
- Keep the beta.11 cost-only month-end normalization for Fuelio's invalid recurring dates.
- Frontend version becomes **0.1.0-beta.12**.

Upgrade through HACS, restart Home Assistant, re-copy `/config/custom_components/fuelio/www/ha-fuelio-card.js` to `/config/www/ha-fuelio-card.js`, update the existing Lovelace resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.12`, and hard-refresh.

# HA-Fuelio v0.1.0-beta.11 🚙

Targeted parser fix for Fuelio's recurring month-end cost export bug.

- Accept impossible **month-end dates only for cost rows** when Fuelio materializes a recurring expense on day 29-31 in a shorter month, e.g. `2026-09-31`.
- Clamp only that narrow case to the month's real last day (`2026-09-31 → 2026-09-30`).
- Keep tanking, trip and all other dates strictly validated; malformed non-month-end dates still fail instead of being silently accepted.
- This fixes the real backup observed on 2026-10-01 where an ordinary non-template cost row was exported as `2026-09-31 05:00`.
- No sensor IDs, calculations, card layout or frontend file change. Sensor count remains **42** and HA-Fuelio Card remains **0.1.0-beta.10**.

Upgrade the integration through HACS to beta.11 and restart Home Assistant. No Lovelace resource/cache-bust change is required for this backend-only fix.

# HA-Fuelio v0.1.0-beta.10 🚙

Desktop-first UI refresh built on the validated beta.9 backend.

- Redesign the Lovelace card for a dedicated wide dashboard: six top KPIs, denser desktop grids, stronger visual hierarchy, a wider costs/fuel composition and compact secondary sections.
- Promote **Tank & range** to a spotlight panel with estimated fuel remaining, theoretical range, distance since latest fill-up, predicted next fill-up and a visual estimated tank-level bar.
- Show **ZIP updated** prominently in the header. The timestamp comes from the existing `last_app_sync` sensor, i.e. the local ZIP modification time preserved from Drive by the tested rclone workflow.
- Keep the same 42 backend sensors and beta.9 calculation model; this release is primarily frontend presentation plus a redraw fix.
- Add the six beta.9 range/sync sensors to the card's change signature so a new ZIP timestamp/range value redraws the card even when unrelated Fuelio values do not change.
- Collapse the records section by default to reduce vertical scrolling on desktop; detailed cost/fuel sections remain open.
- The complete beta.9 card remains preserved by the immutable release/tag `v0.1.0-beta.9`, so no loose backup JS file is added to the repository.

Upgrade through HACS, restart Home Assistant, re-copy `/config/custom_components/fuelio/www/ha-fuelio-card.js` to `/config/www/ha-fuelio-card.js`, update the existing resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.10`, and hard-refresh. A separate compact/mobile card can be designed later.

# HA-Fuelio v0.1.0-beta.9 🚙

Fuel-tank range forecasting and Fuelio source-sync visibility.

- Add **six read-only sensors** (42 total): distance since last fuel-up, estimated fuel remaining, estimated range remaining, estimated days to next fuel-up, estimated next fuel-up date, and last Fuelio app sync.
- Range estimation uses the primary tank's exported capacity and the latest full fill-up as a calibration point. Later partial fill-ups add their actual litres; estimated consumption since calibration is subtracted using the rolling mean of up to the latest two valid reported L/100 km values. Remaining fuel is physically bounded to 0..tank capacity. A partial fill therefore does not make the estimate unavailable.
- The next-fuel-up prediction divides theoretical remaining range by aggregate logged driving pace over up to the latest 30 calendar days. The predicted date represents **theoretical empty tank**, not a claim about when the driver will choose to refuel. Forecast attributes expose consumption basis/sample count, calibration date, partial-fill count, 30-day daily-distance basis and a normal/limited confidence label.
- The new source-sync sensor uses the local ZIP file modification time. In the tested rclone Google Drive workflow, rclone preserves Drive's modification time, so this surfaces when Fuelio/Drive last changed the sync ZIP. It is intentionally separate from Home Assistant's own polling/read time.
- The Lovelace card adds a current **Tank & range** overview panel and shows latest Fuelio sync in Versionsinformation. The old notice claiming range was not modelled is removed. Frontend version is beta.9.
- Existing 36 entity unique IDs remain unchanged; beta.9 only adds new keys. Raw trips, coordinates, VIN/plate, notes and source rows remain private and are not exposed.
- Google Drive downloading remains an external transport concern (for example the tested Rclone Backup add-on); HA-Fuelio itself still reads a local ZIP and stays read-only.

Upgrade through HACS, restart Home Assistant, re-copy `/config/custom_components/fuelio/www/ha-fuelio-card.js` to `/config/www/ha-fuelio-card.js`, update the existing JavaScript resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.9`, and hard-refresh. Real-HA validation is required before any promotion to `main`.

# HA-Fuelio v0.1.0-beta.8 🚙

Experimental time-aware consumed-fuel costing and vehicle overview. Keep beta.7 as a known reference until real Home Assistant validation.

- New responsive four-group current-period overview: latest odometer plus current month/year/since-import ODO distance; latest reported fuel consumption, litres bought this month/year, last up-to-two reported consumption mean; actual booked spending this month/year; estimated driving total SEK/km this month/year. Historical month selection changes only the Costs content, not the current overview.
- Selected historic month now displays observed ODO distance, logged TripLog trip count, and mean LOGGED trip length. These two kilometre measures are explicitly different.
- Monthly, yearly and lifetime aggregate attributes add estimated consumed-fuel spending and estimated consumed-fuel/total SEK per ODO-km. For each observed odometer interval, use at most the two most recent positive reported L/100km readings and latest valid price known at its START; the next refuel changes only subsequent intervals. Estimated total = estimated fuel + actual non-fuel expense, never add booked fuel twice. Incomplete fuel-price/consumption coverage yields unavailable period estimates; single-reading fallback is marked limited. Daily timestamp precision and tank mixing remain limitations.
- Existing six booked cash-outlay-per-ODO-km sensors remain separate and keep their established unique IDs/entity IDs (including old `logged_km` slugs). No new sensors: still **36 total**. Existing CostCategories, ZIP path and read-only privacy constraints remain.
- 33 synthetic Python tests and four frontend smoke/regression tests pass on dev, including late refuel does not reprice earlier travel, missing data, one consumption reading and month selector not changing overview. Real HA and Fuelio value comparison required before stable main promotion. Google Drive automatic download is not included.

Upgrade integration in HACS, restart HA, re-copy `/config/custom_components/fuelio/www/ha-fuelio-card.js` to `/config/www/ha-fuelio-card.js`, update the EXISTING single JavaScript resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.8`, and hard-refresh. Keep current YAML, config entry and private ZIP. Check that frontend version says beta.8 and exactly 36 sensors remain. The new estimated cost/km can show — if historical measurements are insufficient; this is intentional, not zero.

# HA-Fuelio v0.1.0-beta.7 🚙

Odometer semantics and overview fix for real-HA testing.

- Calculate month/year/import-lifetime fuel and actual-total SEK/km using ODO checkpoints from Fuelio fuel-ups and OBD trip StartOdo/EndOdo, not sum of TripDist. For each calendar period, last observation before period start is the baseline; end is latest observation inside period. If no pre-period checkpoint exists, start at the earliest in-period reading and mark `odo_coverage: partial_start`. No usable readings or rollback yields `unknown` rather than invented distance.
- Monthly breakdown attributes include `km` (observed odometer difference), `litres`, `logged_trip_km` (sanity check), and checkpoint dates/coverage. Category amounts and bounded aggregates remain. 36 unique sensor keys and IDs retained, including legacy `_logged_km` entity IDs; human-facing names clarify odometer basis.
- Header shows odometer plus current-month ODO delta, current-month litres, current-month actual expenditure and total SEK/ODO-km. It never follows the historical cost month selector. Fuel consumption/price remain in the Fuel section. Move whole-export estimated trip cost to its own explicitly non-actual summary.
- No automatic Drive download or stable main promotion. A nearest checkpoint can lie before the calendar boundary; these are observed-distance period allocations, not exact midnight readings. Validate against private Fuelio and real HA.

Upgrade HACS, reboot HA, re-copy card JS into `/config/www/ha-fuelio-card.js`, change the EXISTING sole module resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.7` and hard refresh. Keep YAML and local ZIP unchanged. Verify 36 sensors and test monthly transitions.
# HA-Fuelio v0.1.0-beta.6 🚙

Experimental period analytics release based on the beta.5 dashboard tests.

- Add six read-only SEK/km sensors: fuel and all actual spending for current calendar month, calendar year, and full imported history. Denominator is **logged trip km in the SAME period**, not total vehicle mileage. No logged km yields `unknown`, not zero. A new valid ZIP updates ratios on the existing five-minute polling cycle.
- Add current month and year fill-up count sensors; lifetime fill-up count remains existing stable sensor. Future-dated fill-ups are not counted.
- Parse optional `CostCategories` (`CostTypeID` → `Name`) and join actual `Costs.CostTypeID`; exclude templates, incomes and future expenses. Unknown category ID or missing section is `Okategoriserat`. Expose only aggregated name/amount, never private cost titles, notes, category internal IDs or raw rows.
- Monthly cost breakdown attributes now include logged km, fuel-ups, both cost/km ratios and category totals; add year aggregates and lifetime category totals. Attribute summaries are capped (120 months, 40 years, 20 category rows per group), with excess names combined under `Other categories`.
- The card shows per-category expenses, six period cost/km tiles, and a separate month/year/lifetime fill-up section; no false whole-vehicle cost/km claim. Four-column mode now requires >=850px.
- Preserve the existing 28 sensor IDs and unique IDs; eight new sensors bring the integration to **36 sensors**. Existing ZIP paths remain unchanged.

Upgrade the integration in HACS and restart. Re-copy `custom_components/fuelio/www/ha-fuelio-card.js` to `/config/www/ha-fuelio-card.js`, update the SINGLE Lovelace resource to `/local/ha-fuelio-card.js?v=0.1.0-beta.6`, then hard refresh. Keep existing card YAML. Compare categories and cost/km with your private Fuelio backup in real HA before stable promotion. `main` remains unchanged.
