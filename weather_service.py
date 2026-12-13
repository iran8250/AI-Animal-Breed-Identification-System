
import requests
from config import Config


def get_weather(lat, lon):
    """Get weather using supplied coordinates for the existing weather API."""
    api_key = Config.WEATHER_API_KEY

    if not api_key:
        return {
            "success": False,
            "error": "Weather API key is not configured."
        }

    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={
            "lat": lat,
            "lon": lon,
            "appid": api_key,
            "units": "metric"
        },
        timeout=15
    )

    response.raise_for_status()
    data = response.json()

    return {
        "success": True,
        "city": data.get("name", "Unknown"),
        "temperature": round(data["main"]["temp"], 1),
        "feels_like": round(data["main"]["feels_like"], 1),
        "humidity": data["main"]["humidity"],
        "pressure": data["main"]["pressure"],
        "weather": data["weather"][0]["description"],
        "wind_speed": data["wind"]["speed"],
        "latitude": lat,
        "longitude": lon
    }


def get_weather_for_native_region(location):
    """Get weather for the predicted breed's native home tract."""
    location = (location or "").strip()
    api_key = Config.WEATHER_API_KEY

    if not location:
        return {
            "success": False,
            "error": "Breed native home tract is missing."
        }

    if not api_key:
        return {
            "success": False,
            "error": "Weather API key is not configured."
        }

    normalized = location.lower().strip()

    if normalized in {"haryana", "haryana, india"}:
        latitude, longitude = 29.0588, 76.0856
        reference_note = (
            "Regional estimate for Haryana using a representative "
            "point near the state's geographic centre. "
            "Conditions vary by district."
        )

    else:
        geo_response = requests.get(
            "https://api.openweathermap.org/geo/1.0/direct",
            params={
                "q": f"{location},IN",
                "limit": 1,
                "appid": api_key
            },
            timeout=15
        )

        geo_response.raise_for_status()
        places = geo_response.json()

        if not places:
            return {
                "success": False,
                "error": f"Could not find native location: {location}"
            }

        latitude = places[0]["lat"]
        longitude = places[0]["lon"]

        reference_note = (
            "Weather reference location: "
            + places[0].get("name", location)
        )

    weather_response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={
            "lat": latitude,
            "lon": longitude,
            "appid": api_key,
            "units": "metric"
        },
        timeout=15
    )

    weather_response.raise_for_status()
    payload = weather_response.json()

    return {
        "success": True,
        "native_location": location,
        "reference_note": reference_note,
        "temperature": round(payload["main"]["temp"], 1),
        "feels_like": round(payload["main"]["feels_like"], 1),
        "humidity": payload["main"]["humidity"],
        "pressure": payload["main"]["pressure"],
        "weather": payload["weather"][0]["description"],
        "wind_speed": payload["wind"]["speed"],
        "latitude": latitude,
        "longitude": longitude
    }
