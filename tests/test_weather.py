import asyncio

from app.weather import fetch_live_weather


def test_weather_is_skipped_without_complete_coordinates():
    assert asyncio.run(fetch_live_weather(None, 0.0)) is None
    assert asyncio.run(fetch_live_weather(0.0, None)) is None


def test_weather_is_skipped_for_invalid_coordinates():
    assert asyncio.run(fetch_live_weather(91.0, 0.0)) is None
    assert asyncio.run(fetch_live_weather(0.0, 181.0)) is None


def test_weather_context_is_built_from_provider_response(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "current": {
                    "temperature_2m": 22.5,
                    "precipitation": 1.2,
                    "wind_speed_10m": 12.0,
                }
            }

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url, params):
            assert params["latitude"] == 12.9716
            return Response()

    monkeypatch.setattr("app.weather.httpx.AsyncClient", lambda **_kwargs: Client())
    result = asyncio.run(fetch_live_weather(12.9716, 77.5946))

    assert result.available is True
    assert result.temperature_c == 22.5
    assert result.wind_kmh == 12.0
    assert "1.2 mm" in result.weather_summary


def test_weather_provider_error_returns_safe_unavailable_context(monkeypatch):
    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            raise RuntimeError("provider unavailable")

    monkeypatch.setattr("app.weather.httpx.AsyncClient", lambda **_kwargs: Client())
    result = asyncio.run(fetch_live_weather(12.9716, 77.5946))

    assert result.available is False
    assert "unavailable" in result.weather_summary
