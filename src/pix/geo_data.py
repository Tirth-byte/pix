"""Offline India ADM1 boundary loading and region-name resolution."""

from __future__ import annotations

from importlib.resources import files
from functools import lru_cache
import re
import unicodedata

import geopandas as gpd


BOUNDARY_VERSION = "geoBoundaries IND ADM1 (IND-ADM1-1811400, source updated 2023-01-19 / build 2023-12-12)"
BOUNDARY_LICENSE = "CC BY 2.5 IN"
BOUNDARY_URL = "https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/"

ISO_NAMES = {
    "IN-AN": "Andaman and Nicobar Islands", "IN-AP": "Andhra Pradesh",
    "IN-AR": "Arunachal Pradesh", "IN-AS": "Assam", "IN-BR": "Bihar",
    "IN-CH": "Chandigarh", "IN-CT": "Chhattisgarh",
    "IN-DH": "Dadra and Nagar Haveli and Daman and Diu", "IN-DL": "Delhi",
    "IN-GA": "Goa", "IN-GJ": "Gujarat", "IN-HP": "Himachal Pradesh",
    "IN-HR": "Haryana", "IN-JH": "Jharkhand", "IN-JK": "Jammu and Kashmir",
    "IN-KA": "Karnataka", "IN-KL": "Kerala", "IN-LA": "Ladakh",
    "IN-LD": "Lakshadweep", "IN-MH": "Maharashtra", "IN-ML": "Meghalaya",
    "IN-MN": "Manipur", "IN-MP": "Madhya Pradesh", "IN-MZ": "Mizoram",
    "IN-NL": "Nagaland", "IN-OR": "Odisha", "IN-PB": "Punjab",
    "IN-PY": "Puducherry", "IN-RJ": "Rajasthan", "IN-SK": "Sikkim",
    "IN-TG": "Telangana", "IN-TN": "Tamil Nadu", "IN-TR": "Tripura",
    "IN-UP": "Uttar Pradesh", "IN-UT": "Uttarakhand", "IN-WB": "West Bengal",
}


def _key(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = text.replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


ALIASES = {
    "orissa": "Odisha", "uttaranchal": "Uttarakhand", "pondicherry": "Puducherry",
    "nct of delhi": "Delhi", "national capital territory of delhi": "Delhi",
    "jammu kashmir": "Jammu and Kashmir", "jammu and kashmir ut": "Jammu and Kashmir",
    "andaman nicobar": "Andaman and Nicobar Islands",
    "andaman and nicobar": "Andaman and Nicobar Islands",
    "dadra nagar haveli daman diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra and nagar haveli and daman and diu ut": "Dadra and Nagar Haveli and Daman and Diu",
}

_LOOKUP = {_key(name): name for name in ISO_NAMES.values()}
_LOOKUP.update({_key(code): name for code, name in ISO_NAMES.items()})
_LOOKUP.update({_key(alias): name for alias, name in ALIASES.items()})


def canonical_name(value: object) -> str | None:
    """Return the canonical display name for a recognized region label."""
    return _LOOKUP.get(_key(value))


@lru_cache(maxsize=1)
def _cached_india_adm1() -> gpd.GeoDataFrame:
    """Load, validate, and project the bundled 36-feature ADM1 boundary."""
    path = files("pix").joinpath("data/india_adm1.geojson")
    frame = gpd.read_file(path)
    if len(frame) != 36 or set(frame["shapeISO"]) != set(ISO_NAMES):
        raise RuntimeError("Bundled India ADM1 boundary failed its feature/ISO integrity check.")
    frame = frame[["shapeISO", "geometry"]].copy()
    frame["name"] = frame["shapeISO"].map(ISO_NAMES)
    if frame.crs is None:
        frame = frame.set_crs("EPSG:4326")
    if not frame.geometry.is_valid.all():
        frame.geometry = frame.geometry.make_valid()
    # Albers equal-area projection keeps proportional geometry and gives India
    # a stable map aspect without requiring an online CRS service.
    crs = "+proj=aea +lat_1=12 +lat_2=30 +lat_0=20 +lon_0=80 +datum=WGS84 +units=m +no_defs"
    return frame.to_crs(crs).sort_values("shapeISO").reset_index(drop=True)


def load_india_adm1() -> gpd.GeoDataFrame:
    """Return an independent copy of the validated cached boundary frame."""
    return _cached_india_adm1().copy()

