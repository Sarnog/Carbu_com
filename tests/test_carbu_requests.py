"""Tests that carbu.com requests use the browser-like curl_cffi session."""
import json
from unittest.mock import MagicMock, patch

from curl_cffi import requests as cffi_requests
import requests

from custom_components.carbu_com import utils
from custom_components.carbu_com.utils import ComponentSession, FuelType

LOCATION = [{"id": "BE_a_377", "n": "Baarle-Hertog", "pn": "Anvers", "c": "BE", "cn": "Belgique", "pc": "2387"}]


def fake_response(text):
    response = MagicMock()
    response.status_code = 200
    response.text = text
    return response


def test_session_impersonates_chrome():
    """The carbu.com session is a curl_cffi session that impersonates Chrome."""
    with patch.object(utils.cffi_requests, "Session", wraps=cffi_requests.Session) as session_class:
        ComponentSession("")
    assert session_class.call_args.kwargs["impersonate"] == "chrome"


def test_location_lookup_uses_curl_cffi():
    """The location lookup goes through curl_cffi, not plain requests."""
    session = ComponentSession("")
    with patch.object(session.carbu, "get", return_value=fake_response(json.dumps(LOCATION))) as carbu_get, \
         patch.object(requests.Session, "get") as plain_get:
        location = session.convertPostalCode("2387", "BE", "Baarle-Hertog")

    assert location["id"] == "BE_a_377"
    assert "carbu.com" in carbu_get.call_args.args[0]
    plain_get.assert_not_called()


def test_price_page_uses_curl_cffi():
    """The BE price page goes through curl_cffi, not plain requests."""
    session = ComponentSession("")
    with patch.object(session.carbu, "get", return_value=fake_response("<html></html>")) as carbu_get, \
         patch.object(requests.Session, "get") as plain_get:
        stations = session.getFuelPrices("2387", "BE", "Baarle-Hertog", "BE_a_377", FuelType.SUPER95, True)

    assert stations == []
    assert "liste-stations-service" in carbu_get.call_args.args[0]
    plain_get.assert_not_called()
