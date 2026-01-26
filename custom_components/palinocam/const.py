"""Constants for the Palinocam integration."""

from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

# Integration domain
DOMAIN: Final = "palinocam"

# Platforms
PLATFORMS: Final = [Platform.SENSOR, Platform.BUTTON]

# API endpoints - Madrid Open Data Portal (direct URLs, avoiding redirects)
API_STATIONS_URL: Final = (
    "https://datos.comunidad.madrid/dataset/"
    "32eadfbb-6954-413d-83ed-7ceb77de72a9/resource/"
    "1c6f941c-3d5a-45ce-ba61-0f85b58ceab5/download/captadores_polen.json"
)
API_MEASUREMENTS_URL: Final = (
    "https://datos.comunidad.madrid/dataset/"
    "e608aace-3593-43a3-8c91-02332137fa83/resource/"
    "db5e3952-57f5-40f3-bb1d-906eb17aebb1/download/mediciones_polen.json"
)

# Prediction image URL template
# Format: YYYYMMDD_prediccion_{pollen_type}.png
# Available pollen types vary by season
PREDICTION_IMAGE_URL: Final = (
    "https://www.comunidad.madrid/sites/default/files/doc/sanidad/pole/"
    "{date}_prediccion_{pollen_type}.png"
)

# Pollen types that have prediction images (Spanish URL slug -> display name)
PREDICTION_POLLEN_TYPES: Final = {
    "cupresaceas": "Cupresáceas/Taxáceas",
    "gramineas": "Gramíneas",
    "olivo": "Olivo",
    "platano": "Plátano de paseo",
    "plantago": "Plantago",
}

# Station order in prediction images (top to bottom)
# Maps to the row index in the image
PREDICTION_STATION_ORDER: Final = [
    "ALCA",  # Alcalá de Henares
    "ALCO",  # Alcobendas
    "ARAN",  # Aranjuez
    "VILL",  # Collado Villalba
    "COSL",  # Coslada
    "GETA",  # Getafe
    "ROZA",  # Las Rozas
    "ALER",  # Madrid - Bº Salamanca
    "FACF",  # Madrid - C. Universitaria
]

# Note: AYTM (Arganzuela) and LEGA (Leganés) are not in the prediction images

# Update intervals
UPDATE_INTERVAL_HOURS: Final = 8
PREDICTION_UPDATE_INTERVAL_HOURS: Final = 4  # Predictions update more frequently

# Configuration keys
CONF_STATION: Final = "station"
CONF_STATION_NAME: Final = "station_name"
CONF_POLLEN_TYPES: Final = "pollen_types"
CONF_LATITUDE: Final = "latitude"
CONF_LONGITUDE: Final = "longitude"

# Attribution
ATTRIBUTION: Final = "Red Palinocam - Comunidad de Madrid"

# Stations data (from API - cached for config flow)
# Format: {code: {"name": str, "lat": float, "lon": float, "location": str}}
STATIONS: Final = {
    "ALCA": {
        "name": "Alcalá de Henares",
        "lat": 40.4804154917849,
        "lon": -3.37052949438418,
        "location": "Alcalá de Henares",
    },
    "ALCO": {
        "name": "Alcobendas",
        "lat": 40.5425948034526,
        "lon": -3.65271518301073,
        "location": "Alcobendas",
    },
    "ALER": {
        "name": "Madrid-Barrio Salamanca",
        "lat": 40.4366240370562,
        "lon": -3.67760333558707,
        "location": "Madrid (Clínica Subiza)",
    },
    "ARAN": {
        "name": "Aranjuez",
        "lat": 40.0317646037168,
        "lon": -3.59876239421336,
        "location": "Aranjuez",
    },
    "AYTM": {
        "name": "Madrid-Arganzuela",
        "lat": 40.4024868484067,
        "lon": -3.6954606876498,
        "location": "Madrid (Arganzuela)",
    },
    "COSL": {
        "name": "Coslada",
        "lat": 40.4262482129593,
        "lon": -3.56556913355383,
        "location": "Coslada",
    },
    "FACF": {
        "name": "Madrid-Ciudad Universitaria",
        "lat": 40.4453927616839,
        "lon": -3.72629304984224,
        "location": "Madrid (UCM)",
    },
    "GETA": {
        "name": "Getafe",
        "lat": 40.3101796436426,
        "lon": -3.73312846085018,
        "location": "Getafe",
    },
    "LEGA": {
        "name": "Leganés",
        "lat": 40.3283733027497,
        "lon": -3.7656139384507,
        "location": "Leganés",
    },
    "ROZA": {
        "name": "Las Rozas",
        "lat": 40.5237343154472,
        "lon": -3.8899358282652,
        "location": "Las Rozas de Madrid",
    },
    "VILL": {
        "name": "Collado Villalba",
        "lat": 40.654306013114,
        "lon": -4.00160408089932,
        "location": "Moralzarzal",
    },
}

# Pollen types with Spanish name, English name, icon, and allergy weight
# Weight is used for allergy risk calculation (higher = more allergenic)
POLLEN_TYPES: Final = {
    "Abedul": {
        "en": "Birch",
        "icon": "mdi:tree",
        "weight": 3,
        "thresholds": (15, 50, 100, 200),
    },
    "Aligustre": {
        "en": "Privet",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Aliso": {
        "en": "Alder",
        "icon": "mdi:tree-outline",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Arce": {
        "en": "Maple",
        "icon": "mdi:leaf-maple",
        "weight": 1,
        "thresholds": (10, 50, 100, 200),
    },
    "Artemisia": {
        "en": "Mugwort",
        "icon": "mdi:flower-pollen",
        "weight": 3,
        "thresholds": (5, 15, 30, 60),
    },
    "Castaño": {
        "en": "Chestnut",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Compuestas": {
        "en": "Composites",
        "icon": "mdi:flower",
        "weight": 2,
        "thresholds": (10, 30, 60, 100),
    },
    "Corylus": {
        "en": "Hazel",
        "icon": "mdi:nature",
        "weight": 3,
        "thresholds": (10, 50, 100, 200),
    },
    "Cupresáceas/Taxáceas": {
        "en": "Cypress/Yew",
        "icon": "mdi:pine-tree",
        "weight": 5,
        "thresholds": (50, 200, 500, 1000),
    },
    "Ericaceae": {
        "en": "Heather",
        "icon": "mdi:flower",
        "weight": 1,
        "thresholds": (10, 50, 100, 200),
    },
    "Eucalipto": {
        "en": "Eucalyptus",
        "icon": "mdi:tree",
        "weight": 1,
        "thresholds": (10, 50, 100, 200),
    },
    "Fresno": {
        "en": "Ash",
        "icon": "mdi:tree",
        "weight": 3,
        "thresholds": (15, 50, 100, 200),
    },
    "Gramíneas": {
        "en": "Grasses",
        "icon": "mdi:grass",
        "weight": 5,
        "thresholds": (25, 50, 100, 200),
    },
    "Moreras": {
        "en": "Mulberry",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Olivo": {
        "en": "Olive",
        "icon": "mdi:leaf",
        "weight": 5,
        "thresholds": (25, 50, 200, 400),
    },
    "Olmos": {
        "en": "Elm",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Otros": {
        "en": "Other",
        "icon": "mdi:flower-pollen",
        "weight": 1,
        "thresholds": (10, 50, 100, 200),
    },
    "Pinos": {
        "en": "Pine",
        "icon": "mdi:pine-tree",
        "weight": 1,
        "thresholds": (50, 200, 500, 1000),
    },
    "Plantago": {
        "en": "Plantain",
        "icon": "mdi:flower-pollen",
        "weight": 4,
        "thresholds": (10, 25, 50, 100),
    },
    "Plátano de paseo": {
        "en": "Plane Tree",
        "icon": "mdi:tree",
        "weight": 4,
        "thresholds": (50, 100, 300, 600),
    },
    "PNI (Polen no identificado)": {
        "en": "Unidentified Pollen",
        "icon": "mdi:help-circle",
        "weight": 0,
        "thresholds": (10, 50, 100, 200),
    },
    "Populus": {
        "en": "Poplar",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (20, 100, 200, 400),
    },
    "Quenopodiáceas/Amarantáceas": {
        "en": "Goosefoot/Amaranth",
        "icon": "mdi:flower-pollen",
        "weight": 3,
        "thresholds": (10, 30, 60, 100),
    },
    "Quercus": {
        "en": "Oak",
        "icon": "mdi:leaf",
        "weight": 3,
        "thresholds": (15, 50, 100, 200),
    },
    "Rumex (Acederas)": {
        "en": "Sorrel",
        "icon": "mdi:flower-pollen",
        "weight": 2,
        "thresholds": (10, 30, 60, 100),
    },
    "Sauces": {
        "en": "Willow",
        "icon": "mdi:tree",
        "weight": 2,
        "thresholds": (10, 50, 100, 200),
    },
    "Urticaceae (Ortigas)": {
        "en": "Nettles",
        "icon": "mdi:leaf",
        "weight": 3,
        "thresholds": (10, 30, 60, 100),
    },
}

# Default pollen types to pre-select (most allergenic ones)
DEFAULT_POLLEN_TYPES: Final = [
    "Gramíneas",
    "Olivo",
    "Cupresáceas/Taxáceas",
    "Plátano de paseo",
    "Plantago",
    "Quercus",
    "Artemisia",
    "Urticaceae (Ortigas)",
]

# Pollen level names
LEVEL_NAMES: Final = {
    "es": ["Nulo", "Bajo", "Moderado", "Alto", "Muy alto"],
    "en": ["None", "Low", "Moderate", "High", "Very High"],
}

# Prediction levels (from images) - note: different from measurement levels
# Images use: Bajo, Medio, Alto, Muy Alto (no "Nulo")
PREDICTION_LEVEL_NAMES: Final = {
    "es": ["Bajo", "Medio", "Alto", "Muy Alto"],
    "en": ["Low", "Medium", "High", "Very High"],
}

# Prediction level colors (RGB ranges for detection from images)
# Green = Bajo/Low, Yellow = Medio/Medium, Orange = Alto/High, Red = Muy Alto/Very High
PREDICTION_COLORS: Final = {
    "bajo": {"r": (0, 150), "g": (128, 255), "b": (0, 100)},      # Green
    "medio": {"r": (200, 255), "g": (200, 255), "b": (0, 100)},   # Yellow
    "alto": {"r": (200, 255), "g": (100, 180), "b": (0, 100)},    # Orange
    "muy_alto": {"r": (180, 255), "g": (0, 100), "b": (0, 100)},  # Red
}


def get_pollen_level(pollen_type: str, grains: int) -> int:
    """Convert grains/m³ to level (0-4) based on pollen type thresholds."""
    if grains == 0:
        return 0

    pollen_info = POLLEN_TYPES.get(pollen_type, {})
    thresholds = pollen_info.get("thresholds", (10, 50, 100, 200))

    if grains <= thresholds[0]:
        return 1  # Low
    elif grains <= thresholds[1]:
        return 2  # Moderate
    elif grains <= thresholds[2]:
        return 3  # High
    else:
        return 4  # Very High


def get_level_name(level: int, lang: str = "en") -> str:
    """Get the level name for a given level number."""
    names = LEVEL_NAMES.get(lang, LEVEL_NAMES["en"])
    if 0 <= level < len(names):
        return names[level]
    return names[-1]
