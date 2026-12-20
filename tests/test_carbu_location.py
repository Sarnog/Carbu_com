"""Tests for storing the carbu.com location in the config entry."""
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.carbu_com.const import CARBU_LOCATION, DOMAIN
from custom_components.carbu_com.utils import ComponentSession

LOCATION = {
    "id": "BE_a_377",
    "ac": "BE_a_377",
    "n": "Baarle-Hertog",
    "pn": "Anvers",
    "c": "BE",
    "cn": "Belgique",
    "pc": "2387",
    "rn": "Anvers",
}
STORED_LOCATION = {"id": "BE_a_377", "n": "Baarle-Hertog", "pn": "Anvers", "cn": "Belgique"}
STATION = {
    "id": "3439",
    "name": "Shell Baarle-Hertog",
    "url": "https://carbu.com/belgie/index.php/station/shell/baarle-hertog/2387/3439",
    "logo_url": "",
    "brand": "Shell",
    "address": "Turnhoutseweg 42, 2387 Baarle-Hertog",
    "postalcode": "2387",
    "locality": "Baarle-Hertog",
    "price": "1.75",
    "lat": "51.431023",
    "lon": "4.932036",
    "fuelname": "Super 95 (E10)",
    "distance": 0.0,
    "date": "20/12/26",
    "country": "BE",
}
STATION_NAME = f"{STATION['name']}, {STATION['address']}"
ENTRY_DATA = {
    "country": "BE",
    "postalcode": "2387",
    "town": "Baarle-Hertog",
    "GEO_API_KEY": "",
    "filter": "",
    "super95": True,
    "super95_e5": False,
    "super98": False,
    "diesel": False,
    "lpg": False,
    "logo_with_price": True,
    "individualstation": True,
    "oilstd": False,
    "oilextra": False,
    "quantity": 1000,
    "station": STATION_NAME,
}


def mock_carbu():
    """Replace every carbu.com request with fixed data. Returns the patchers."""
    return (
        patch.object(ComponentSession, "convertPostalCode", autospec=True, return_value=LOCATION),
        patch.object(ComponentSession, "convertPostalCodeMultiMatch", autospec=True, return_value=[LOCATION]),
        patch.object(ComponentSession, "getFuelPrices", autospec=True, return_value=[STATION]),
        patch.object(ComponentSession, "getFuelPrediction", autospec=True, return_value=None),
        patch.object(ComponentSession, "getFuelOfficial", autospec=True, return_value=None),
    )


async def setup_entry(hass, data):
    entry = MockConfigEntry(domain=DOMAIN, data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_stores_location(hass):
    """A new setup saves the location of the chosen town in the entry."""
    lookup, multi, prices, prediction, official = mock_carbu()
    with lookup, multi, prices, prediction, official:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {key: ENTRY_DATA[key] for key in ("country", "postalcode", "GEO_API_KEY", "filter", "super95", "super95_e5", "super98", "diesel", "lpg", "logo_with_price")},
        )
        assert result["step_id"] == "town_carbu"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"town": "Baarle-Hertog", "individualstation": True, "oilstd": False, "oilextra": False, "quantity": 1000},
        )
        assert result["step_id"] == "station"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": STATION_NAME})
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CARBU_LOCATION] == STORED_LOCATION


async def test_stored_location_skips_lookup(hass):
    """An entry with a stored location doesn't ask carbu.com for it."""
    lookup, multi, prices, prediction, official = mock_carbu()
    with lookup as convert, multi, prices as get_prices, prediction, official:
        await setup_entry(hass, {**ENTRY_DATA, CARBU_LOCATION: STORED_LOCATION})

    convert.assert_not_called()
    # the stored id is what the price request uses
    assert get_prices.call_args.args[4] == "BE_a_377"


async def test_existing_entry_gets_location_saved(hass):
    """An entry from before this change looks the location up once and saves it."""
    lookup, multi, prices, prediction, official = mock_carbu()
    with lookup as convert, multi, prices, prediction, official:
        entry = await setup_entry(hass, ENTRY_DATA)
        assert convert.call_count == 1
        assert entry.data[CARBU_LOCATION] == STORED_LOCATION

        # after a reload (as after a restart) it uses the saved location
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert convert.call_count == 1


async def test_options_flow_keeps_location(hass):
    """Saving via Configure keeps the stored location."""
    lookup, multi, prices, prediction, official = mock_carbu()
    with lookup, multi, prices, prediction, official:
        entry = await setup_entry(hass, {**ENTRY_DATA, CARBU_LOCATION: STORED_LOCATION})
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"GEO_API_KEY": "", "filter": "", "logo_with_price": True}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data[CARBU_LOCATION] == STORED_LOCATION
