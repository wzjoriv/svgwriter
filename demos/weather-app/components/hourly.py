"""The next 24 hours as a chart: temperature as a line over the rain expected each hour as bars."""

import svgwriter as svg


def hourly_chart(hours: list[dict[str, str]], *, width: float, height: float) -> svg.charts.Plot:
    """Rain in inches as bars on the right axis, and the temperature as a line with markers on the left."""
    labels = [row["hour"] for row in hours]
    rain = svg.charts.Bar({"Rain (in)": [float(row["rain"]) for row in hours]}, labels=labels)
    temperature = svg.charts.Line({"Temperature (°F)": [float(row["temperature"]) for row in hours]}, labels=labels,
                                  markers=True, curve="smooth")
    return svg.charts.Plot(rain, temperature, right=0, width=width, height=height, y_range=(40, 70),
                           right_range=(0, 0.2), y_format="{:.0f}°", right_format="{:.2f}", ticks=4)
