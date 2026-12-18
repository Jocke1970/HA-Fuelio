"""Read-only Fuelio ZIP integration for Home Assistant."""
from __future__ import annotations

from datetime import timedelta
from collections import OrderedDict
from functools import partial
import asyncio
import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.components.http import StaticPathConfig, HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_CONSUMPTION_L_PER_100KM,
    ATTR_ENTITY_ID,
    ATTR_FUEL_LEFT_L,
    ATTR_RANGE_KM,
    CONF_ENABLE_CALENDAR,
    CONF_FILE_PATH,
    DEFAULT_ENABLE_CALENDAR,
    DOMAIN,
    SERVICE_CALIBRATE_FUEL_LEFT,
    SERVICE_CALIBRATE_RANGE,
    SERVICE_CLEAR_RANGE_CALIBRATION,
)
from .trip_details import MONTH_PATTERN, read_trip_month, trip_page
from .route_inventory import inventory_routes
from .route_match import correlate_trip_profiles
from .parser import (
    FuelioSnapshot,
    apply_fuel_left_calibration,
    apply_range_calibration,
    fuel_left_calibration_basis,
    load_snapshot,
    range_calibration_consumption,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor", "calendar"]
FRONTEND_URL = "/fuelio/ha-fuelio-card.js"
FRONTEND_FILE = Path(__file__).parent / "www" / "ha-fuelio-card.js"
MOBILE_FRONTEND_URL = "/fuelio/ha-fuelio-mobile-card.js"
MOBILE_FRONTEND_FILE = Path(__file__).parent / "www" / "ha-fuelio-mobile-card.js"
I18N_MODULE = Path(__file__).parent / "www" / "fuelio-i18n.js"
I18N_DIR = Path(__file__).parent / "www" / "i18n"
FRONTEND_REGISTERED = "_frontend_registered"
SERVICES_REGISTERED = "_services_registered"
CALIBRATION_STORE_VERSION = 1
TRIP_DETAILS_VIEW_REGISTERED = "_trip_details_view_registered"
ROUTE_PROFILES_VIEW_REGISTERED = "_route_profiles_view_registered"
TRIP_CACHE_MONTHS = 3


class FuelioCoordinator(DataUpdateCoordinator[FuelioSnapshot]):
    """Poll a local ZIP and apply an optional HA-local current-tank calibration."""

    def __init__(self, hass: HomeAssistant, path: str, entry_id: str) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(minutes=5))
        self.path = path
        self.entry_id = entry_id
        self._raw_snapshot: FuelioSnapshot | None = None
        self._trip_cache: OrderedDict[str, tuple[tuple[int, int], tuple[dict, ...]]] = OrderedDict()
        self._trip_cache_lock = asyncio.Lock()
        self._calibration: dict | None = None
        self._calibration_store = Store(
            hass,
            CALIBRATION_STORE_VERSION,
            f"{DOMAIN}.range_calibration.{entry_id}",
        )

    async def async_trip_page(self, month: str, page: int, include_locations: bool = False, include_speed: bool = False) -> dict:
        """Fetch a page without copying individual trips to Recorder states."""
        if not MONTH_PATTERN.fullmatch(month) or not 1 <= page <= 10000:
            raise ValueError("Invalid trip query")
        async with self._trip_cache_lock:
            # mtime+size is a quick check; if rclone refreshes in place the
            # mtime changes and the cached month is invalidated.
            stat = await self.hass.async_add_executor_job(Path(self.path).stat)
            stamp = (stat.st_mtime_ns, stat.st_size)
            cache_key = (month, include_locations)
            cached = self._trip_cache.get(cache_key)
            if cached is None or cached[0] != stamp:
                rows = await self.hass.async_add_executor_job(
                    partial(read_trip_month, self.path, month, include_locations=include_locations)
                )
                self._trip_cache[cache_key] = (stamp, rows)
            else:
                rows = cached[1]
            self._trip_cache.move_to_end(cache_key)
            while len(self._trip_cache) > TRIP_CACHE_MONTHS:
                self._trip_cache.popitem(last=False)
            result = trip_page(rows, month, page)
            if include_speed:
                route_inventory = await self.hass.async_add_executor_job(
                    partial(inventory_routes, self.path, month=month,
                            timezone=self.hass.config.time_zone)
                )
                if route_inventory["truncated"]:
                    result["speed_profile_status"] = "inventory_truncated"
                else:
                    matches = correlate_trip_profiles(
                        rows, route_inventory["profiles"], self.hass.config.time_zone
                    )
                    begin = (page - 1) * result["page_size"]
                    # Do not mutate cached month rows shared by ordinary requests.
                    result["items"] = [
                        {**item, "speed_profile": match}
                        for item, match in zip(result["items"], matches[begin:begin + result["page_size"]])
                    ]
                    result["speed_profile_status"] = route_inventory["status"]
            result["cache_months"] = len(self._trip_cache)
            return result

    async def async_route_profiles(self, limit: int = 100) -> dict:
        """Read imported profiles on demand, off the HA event loop."""
        return await self.hass.async_add_executor_job(
            partial(inventory_routes, self.path, limit=limit)
        )

    async def async_initialize(self) -> None:
        """Load an HA-local calibration before the first coordinator refresh."""
        stored = await self._calibration_store.async_load()
        self._calibration = stored if isinstance(stored, dict) else None

    async def _async_update_data(self) -> FuelioSnapshot:
        try:
            snapshot = await self.hass.async_add_executor_job(
                load_snapshot, self.path, dt_util.now().date()
            )
        except (OSError, ValueError):
            raise UpdateFailed("Cannot read Fuelio backup; check local ZIP file and format") from None

        self._raw_snapshot = snapshot
        calibration = self._calibration
        if calibration is None:
            return snapshot

        current_marker = snapshot.fuel_forecast.get("latest_primary_fillup_marker")
        anchor_marker = calibration.get("anchor_primary_fillup_marker")

        # b16 stored only the total primary-fill count. That could falsely reset
        # a calibration when a reload caught up with older/historical source
        # changes. Migrate legacy state to the stable latest-fill marker unless
        # the source clearly contains a fill-up after the calibration date.
        if anchor_marker is None:
            calibrated_at = dt_util.parse_datetime(str(calibration.get("calibrated_at", "")))
            calibration_day = calibrated_at.date() if calibrated_at is not None else None
            if (
                calibration_day is not None
                and snapshot.last_fillup_date is not None
                and snapshot.last_fillup_date > calibration_day
            ):
                _LOGGER.info("Clearing legacy Fuelio range calibration after a newer fill-up")
                self._calibration = None
                await self._calibration_store.async_remove()
                return snapshot
            calibration["anchor_primary_fillup_marker"] = current_marker
            calibration["anchor_primary_fillup_count"] = snapshot.fuel_forecast.get(
                "primary_fillup_count"
            )
            self._calibration = calibration
            await self._calibration_store.async_save(calibration)
            anchor_marker = current_marker

        if current_marker != anchor_marker:
            _LOGGER.info("Clearing Fuelio range calibration after a new primary-tank fill-up")
            self._calibration = None
            await self._calibration_store.async_remove()
            return snapshot

        try:
            if calibration.get("mode") == "fuel_left":
                return apply_fuel_left_calibration(
                    snapshot,
                    calibration["fuel_left_l"],
                    calibration["consumption_l_per_100km"],
                    anchor_available_l=calibration["anchor_available_l"],
                    anchor_distance_km=calibration["anchor_distance_km"],
                    target_range_km=calibration.get("target_range_km"),
                    obd_consumption_l_per_100km=calibration.get("obd_consumption_l_per_100km"),
                    consistency=calibration.get("consistency"),
                    calibrated_at=calibration.get("calibrated_at"),
                    today=dt_util.now().date(),
                )
            return apply_range_calibration(
                snapshot,
                calibration["consumption_l_per_100km"],
                target_range_km=calibration.get("target_range_km"),
                calibrated_at=calibration.get("calibrated_at"),
                today=dt_util.now().date(),
            )
        except (KeyError, TypeError, ValueError):
            _LOGGER.warning("Discarding invalid persisted Fuelio range calibration")
            self._calibration = None
            await self._calibration_store.async_remove()
            return snapshot

    async def async_calibrate_range(self, target_range_km: float) -> None:
        """Calibrate the current tank to the vehicle computer's remaining range."""
        base = self._raw_snapshot or self.data
        if base is None:
            raise ValueError("Fuelio data is not available")
        primary_fillups = base.fuel_forecast.get("primary_fillup_count")
        primary_marker = base.fuel_forecast.get("latest_primary_fillup_marker")
        if (
            not isinstance(primary_fillups, int)
            or primary_fillups < 1
            or not isinstance(primary_marker, str)
            or not primary_marker
        ):
            raise ValueError("A primary-tank fill-up is required before calibration")

        consumption = range_calibration_consumption(base, target_range_km)
        calibrated_at = dt_util.now().isoformat()
        self._calibration = {
            "anchor_primary_fillup_count": primary_fillups,
            "anchor_primary_fillup_marker": primary_marker,
            "consumption_l_per_100km": consumption,
            "target_range_km": round(float(target_range_km), 1),
            "calibrated_at": calibrated_at,
        }
        await self._calibration_store.async_save(self._calibration)
        self.async_set_updated_data(
            apply_range_calibration(
                base,
                consumption,
                target_range_km=target_range_km,
                calibrated_at=calibrated_at,
                today=dt_util.now().date(),
            )
        )

    async def async_calibrate_fuel_left(
        self,
        fuel_left_l: float,
        *,
        target_range_km: float | None = None,
        obd_consumption_l_per_100km: float | None = None,
    ) -> None:
        """Calibrate the current tank from an OBD fuel-left snapshot."""
        base = self._raw_snapshot or self.data
        if base is None:
            raise ValueError("Fuelio data is not available")
        primary_fillups = base.fuel_forecast.get("primary_fillup_count")
        primary_marker = base.fuel_forecast.get("latest_primary_fillup_marker")
        available = base.fuel_forecast.get("fuel_available_since_calibration_l")
        distance = base.fuel_forecast.get("distance_since_calibration_km")
        if (
            not isinstance(primary_fillups, int)
            or primary_fillups < 1
            or not isinstance(primary_marker, str)
            or not primary_marker
            or available is None
            or distance is None
        ):
            raise ValueError("A primary-tank fill-up is required before calibration")

        consumption, diagnostics = fuel_left_calibration_basis(
            base,
            fuel_left_l,
            target_range_km=target_range_km,
            obd_consumption_l_per_100km=obd_consumption_l_per_100km,
        )
        calibrated_at = dt_util.now().isoformat()
        self._calibration = {
            "mode": "fuel_left",
            "anchor_primary_fillup_count": primary_fillups,
            "anchor_primary_fillup_marker": primary_marker,
            "anchor_available_l": float(available),
            "anchor_distance_km": float(distance),
            "fuel_left_l": round(float(fuel_left_l), 2),
            "consumption_l_per_100km": consumption,
            "target_range_km": (
                round(float(target_range_km), 1) if target_range_km is not None else None
            ),
            "obd_consumption_l_per_100km": (
                round(float(obd_consumption_l_per_100km), 4)
                if obd_consumption_l_per_100km is not None else None
            ),
            "consistency": diagnostics["consistency"],
            "calibrated_at": calibrated_at,
        }
        await self._calibration_store.async_save(self._calibration)
        self.async_set_updated_data(
            apply_fuel_left_calibration(
                base,
                fuel_left_l,
                consumption,
                anchor_available_l=float(available),
                anchor_distance_km=float(distance),
                target_range_km=target_range_km,
                obd_consumption_l_per_100km=obd_consumption_l_per_100km,
                consistency=diagnostics["consistency"],
                calibrated_at=calibrated_at,
                today=dt_util.now().date(),
            )
        )

    async def async_clear_range_calibration(self) -> None:
        """Return immediately to the automatic Fuelio forecast."""
        self._calibration = None
        await self._calibration_store.async_remove()
        if self._raw_snapshot is not None:
            self.async_set_updated_data(self._raw_snapshot)
        else:
            await self.async_request_refresh()


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the bundled Lovelace card directly from the HACS integration."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(FRONTEND_REGISTERED):
        return
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(FRONTEND_URL, str(FRONTEND_FILE), cache_headers=False),
            StaticPathConfig(MOBILE_FRONTEND_URL, str(MOBILE_FRONTEND_FILE), cache_headers=False),
            StaticPathConfig("/fuelio/fuelio-i18n.js", str(I18N_MODULE), cache_headers=False),
            StaticPathConfig("/fuelio/i18n/en.json", str(I18N_DIR / "en.json"), cache_headers=False),
            StaticPathConfig("/fuelio/i18n/sv.json", str(I18N_DIR / "sv.json"), cache_headers=False),
        ]
    )
    domain_data[FRONTEND_REGISTERED] = True


def _coordinator_for_entity(hass: HomeAssistant, entity_id: str) -> FuelioCoordinator:
    registry_entry = er.async_get(hass).async_get(entity_id)
    if (
        registry_entry is None
        or registry_entry.platform != DOMAIN
        or registry_entry.config_entry_id is None
    ):
        raise ServiceValidationError("Select an entity from the Fuelio integration")
    coordinator = hass.data.get(DOMAIN, {}).get(registry_entry.config_entry_id)
    if not isinstance(coordinator, FuelioCoordinator):
        raise ServiceValidationError("Fuelio config entry is not loaded")
    return coordinator


async def _async_register_services(hass: HomeAssistant) -> None:
    """Register HA-local range calibration services once."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(SERVICES_REGISTERED):
        return

    async def calibrate(call: ServiceCall) -> None:
        coordinator = _coordinator_for_entity(hass, call.data[ATTR_ENTITY_ID])
        try:
            await coordinator.async_calibrate_range(call.data[ATTR_RANGE_KM])
        except ValueError as exc:
            raise ServiceValidationError(str(exc)) from exc

    async def calibrate_fuel_left(call: ServiceCall) -> None:
        coordinator = _coordinator_for_entity(hass, call.data[ATTR_ENTITY_ID])
        try:
            await coordinator.async_calibrate_fuel_left(
                call.data[ATTR_FUEL_LEFT_L],
                target_range_km=call.data.get(ATTR_RANGE_KM),
                obd_consumption_l_per_100km=call.data.get(ATTR_CONSUMPTION_L_PER_100KM),
            )
        except ValueError as exc:
            raise ServiceValidationError(str(exc)) from exc

    async def clear(call: ServiceCall) -> None:
        coordinator = _coordinator_for_entity(hass, call.data[ATTR_ENTITY_ID])
        await coordinator.async_clear_range_calibration()

    hass.services.async_register(
        DOMAIN,
        SERVICE_CALIBRATE_RANGE,
        calibrate,
        schema=vol.Schema({
            vol.Required(ATTR_ENTITY_ID): cv.entity_id,
            vol.Required(ATTR_RANGE_KM): vol.All(vol.Coerce(float), vol.Range(min=1, max=5000)),
        }),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CALIBRATE_FUEL_LEFT,
        calibrate_fuel_left,
        schema=vol.Schema({
            vol.Required(ATTR_ENTITY_ID): cv.entity_id,
            vol.Required(ATTR_FUEL_LEFT_L): vol.All(vol.Coerce(float), vol.Range(min=0, max=500)),
            vol.Optional(ATTR_RANGE_KM): vol.All(vol.Coerce(float), vol.Range(min=1, max=5000)),
            vol.Optional(ATTR_CONSUMPTION_L_PER_100KM): vol.All(
                vol.Coerce(float), vol.Range(min=0.1, max=100)
            ),
        }),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAR_RANGE_CALIBRATION,
        clear,
        schema=vol.Schema({
            vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        }),
    )
    domain_data[SERVICES_REGISTERED] = True



class FuelioTripDetailsView(HomeAssistantView):
    """Authenticated read-only endpoint for one vehicle's bounded trip pages."""

    url = "/api/fuelio/trips"
    name = "api:fuelio:trips"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request):
        from aiohttp import web

        entity_id = request.query.get("entity_id", "")
        month = request.query.get("month", "")
        raw_page = request.query.get("page", "1")
        include_locations = request.query.get("include_locations", "0")
        include_speed = request.query.get("include_speed", "0")
        if include_locations not in ("0", "1"):
            raise web.HTTPBadRequest(text="Invalid location flag")
        if include_speed not in ("0", "1"):
            raise web.HTTPBadRequest(text="Invalid speed flag")
        if not MONTH_PATTERN.fullmatch(month) or not raw_page.isascii() or not raw_page.isdecimal():
            raise web.HTTPBadRequest(text="Invalid month or page")
        page = int(raw_page)
        if not 1 <= page <= 10000:
            raise web.HTTPBadRequest(text="Page out of range")
        # Resolve the selected summary sensor in HA's authoritative registry.
        # This preserves per-vehicle isolation without relying on localized
        # entity names, user-supplied entry IDs or frontend registry metadata.
        registered = er.async_get(self.hass).async_get(entity_id)
        if not registered or registered.platform != DOMAIN or not registered.config_entry_id:
            raise web.HTTPNotFound(text="Fuelio sensor not available")
        coordinator = self.hass.data.get(DOMAIN, {}).get(registered.config_entry_id)
        if not isinstance(coordinator, FuelioCoordinator):
            raise web.HTTPNotFound(text="Fuelio entry not available")
        try:
            response = await coordinator.async_trip_page(month, page, include_locations == "1", include_speed == "1")
        except (OSError, ValueError):
            raise web.HTTPServiceUnavailable(text="Fuelio ZIP unavailable or invalid") from None
        return self.json(response)


class FuelioRouteProfilesView(HomeAssistantView):
    """Authenticated, vehicle-selected, coordinate-free DATA inventory."""

    url = "/api/fuelio/route_profiles"
    name = "api:fuelio:route_profiles"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request):
        from aiohttp import web

        entity_id = request.query.get("entity_id", "")
        raw_limit = request.query.get("limit", "100")
        if not raw_limit.isascii() or not raw_limit.isdecimal():
            raise web.HTTPBadRequest(text="Invalid limit")
        limit = int(raw_limit)
        if not 1 <= limit <= 100:
            raise web.HTTPBadRequest(text="Invalid limit")
        registered = er.async_get(self.hass).async_get(entity_id)
        if not registered or registered.platform != DOMAIN or not registered.config_entry_id:
            raise web.HTTPNotFound(text="Fuelio sensor not available")
        coordinator = self.hass.data.get(DOMAIN, {}).get(registered.config_entry_id)
        if not isinstance(coordinator, FuelioCoordinator):
            raise web.HTTPNotFound(text="Fuelio entry not available")
        try:
            result = await coordinator.async_route_profiles(limit=limit)
        except (OSError, ValueError):
            raise web.HTTPServiceUnavailable(text="Route inventory unavailable") from None
        return self.json(result)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up integration-global resources and services."""
    await _async_register_services(hass)
    domain_data = hass.data.setdefault(DOMAIN, {})
    if not domain_data.get(TRIP_DETAILS_VIEW_REGISTERED):
        hass.http.register_view(FuelioTripDetailsView(hass))
        domain_data[TRIP_DETAILS_VIEW_REGISTERED] = True
    if not domain_data.get(ROUTE_PROFILES_VIEW_REGISTERED):
        hass.http.register_view(FuelioRouteProfilesView(hass))
        domain_data[ROUTE_PROFILES_VIEW_REGISTERED] = True
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload Fuelio when an option changes."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a configured Fuelio backup."""
    await _async_register_frontend(hass)
    coordinator = FuelioCoordinator(hass, entry.options.get(CONF_FILE_PATH, entry.data[CONF_FILE_PATH]), entry.entry_id)
    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    setup_platforms = ["sensor"]
    if entry.options.get(CONF_ENABLE_CALENDAR, DEFAULT_ENABLE_CALENDAR):
        setup_platforms.append("calendar")
    await hass.config_entries.async_forward_entry_setups(entry, setup_platforms)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Fuelio sensors."""
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
