"""Veterinary clinics page with a Folium map (open to everyone, no login needed)."""

from flask import Blueprint, current_app, render_template, request

from ..services.clinic_service import (ClinicsDataMissingError, build_clinics_map, directions_link,
                                       filter_clinics, list_cities, load_clinics, parse_location,
                                       sort_by_distance)
from ..services.language_service import t

bp = Blueprint("clinics", __name__)


@bp.route("/clinics")
def clinics_page():
    try:
        cities = list_cities()
    except ClinicsDataMissingError as error:
        current_app.logger.error(str(error))
        return render_template("clinics.html", data_error=t("clinics.no_data"))

    city = request.args.get("city") if request.args.get("city") in cities else None
    clinics = filter_clinics(city)
    # "Clinics near me": the browser sends ?lat=..&lng=.. (from navigator.geolocation)
    location = parse_location(request.args.get("lat"), request.args.get("lng"))
    if location:
        clinics = sort_by_distance(clinics, location)
    return render_template("clinics.html", data_error=None, cities=cities, selected_city=city,
                           clinics=list(clinics.itertuples()), total=len(load_clinics()), location=location,
                           map_html=build_clinics_map(clinics, location), directions_link=directions_link)
