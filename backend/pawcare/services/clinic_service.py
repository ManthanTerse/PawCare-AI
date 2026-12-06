"""
Veterinary clinics map (Folium).

Data: data/mumbai_region_veterinary_clinics.csv
      columns: clinic_name, city, latitude, longitude, address, source
The CSV is read once and kept in memory. Folium turns the clinics into an
interactive Leaflet map (HTML) that the template shows inside the page.
"""

from functools import lru_cache
from html import escape

import folium
import pandas as pd
from folium.plugins import MarkerCluster

from ..config import PROJECT_ROOT
from .language_service import t

CLINICS_FILE = PROJECT_ROOT / "data" / "mumbai_region_veterinary_clinics.csv"
REQUIRED_COLUMNS = ["clinic_name", "city", "latitude", "longitude", "address", "source"]


class ClinicsDataMissingError(Exception):
    """Raised when the clinics CSV is missing or has the wrong columns."""


@lru_cache(maxsize=1)
def load_clinics():
    """Read and clean the clinics CSV (rows without coordinates are skipped)."""
    if not CLINICS_FILE.exists():
        raise ClinicsDataMissingError(f"{CLINICS_FILE} not found")
    clinics = pd.read_csv(CLINICS_FILE, encoding="utf-8-sig")
    missing = [column for column in REQUIRED_COLUMNS if column not in clinics.columns]
    if missing:
        raise ClinicsDataMissingError(f"Missing columns in clinics CSV: {missing}")
    clinics = clinics.dropna(subset=["latitude", "longitude"])
    return clinics.sort_values(["city", "clinic_name"]).reset_index(drop=True)


def list_cities():
    return sorted(load_clinics()["city"].dropna().unique().tolist())


def filter_clinics(city=None):
    clinics = load_clinics()
    return clinics[clinics["city"] == city] if city else clinics


def directions_link(row):
    return f"https://www.google.com/maps/dir/?api=1&destination={row.latitude},{row.longitude}"


def popup_html(row):
    """Small HTML card shown when a marker is clicked (labels are translated)."""
    return (f"<b>{escape(row.clinic_name)}</b><br><small>{escape(row.city)}</small><br>"
            f"<small><b>{t('clinics.address')}:</b> {escape(row.address)}</small><br>"
            f"<a href='{escape(directions_link(row))}' target='_blank' rel='noopener'>{t('clinics.directions')}</a> · "
            f"<a href='{escape(row.source)}' target='_blank' rel='noopener'>{t('clinics.source')}</a>")


def build_clinics_map(clinics):
    """Return the map as HTML (an <iframe>) ready to put in a template."""
    figure = folium.Figure(height=540)
    clinic_map = folium.Map(location=[clinics.latitude.mean(), clinics.longitude.mean()],
                            zoom_start=11 if clinics.city.nunique() == 1 else 10, tiles="OpenStreetMap")
    clinic_map.add_to(figure)
    cluster = MarkerCluster().add_to(clinic_map)
    for row in clinics.itertuples():
        folium.Marker(location=[row.latitude, row.longitude], tooltip=row.clinic_name,
                      popup=folium.Popup(popup_html(row), max_width=300),
                      icon=folium.Icon(color="green", icon="plus-sign")).add_to(cluster)
    if len(clinics) > 1:
        clinic_map.fit_bounds([[clinics.latitude.min(), clinics.longitude.min()],
                               [clinics.latitude.max(), clinics.longitude.max()]])
    return figure._repr_html_()
