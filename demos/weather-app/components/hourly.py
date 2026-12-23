"""The next 24 hours as a chart: temperature as a line over the rain expected each hour as bars."""

import svgwriter as svg


def hourly_chart(info: dict[str, str], hours: list[dict[str, str]], *, width: float,
                 height: float) -> svg.charts.Plot:
    """Rain as bars on the right axis, and the temperature as a line with markers on the left.

    *info* is the place's row of ``places.csv``: its units and the range of each axis.
    """
    labels = [row["hour"] for row in hours]
    rain = svg.charts.Bar({f"Rain ({info['rain_unit']})": [float(row["rain"]) for row in hours]}, labels=labels)
    degrees = [float(row["temperature"]) for row in hours]
    temperature = svg.charts.Line({f"Temperature (°{info['unit']})": degrees}, labels=labels, markers=True,
                                  curve="smooth")
    return svg.charts.Plot(rain, temperature, right=0, width=width, height=height, y_range=(float(info["temp_min"]), float(info["temp_max"])),
                           right_range=(0, float(info["rain_max"])), y_format="{:.0f}°", right_format=info["rain_format"], ticks=4)
