import math
from reportlab.graphics.shapes import Drawing, Polygon, String, Circle, Line, Group
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.units import mm

from geo_core.pdf.styles import score_color, DEFAULT_PRIMARY_COLOR, UNICODE_FONT


def build_radar_chart(
    scores: dict[str, float],
    size: int = 260,
    primary_color: Color = DEFAULT_PRIMARY_COLOR,
) -> Drawing:
    """Build a 6-axis radar/spider chart as a ReportLab Drawing."""
    drawing = Drawing(size, size)
    cx, cy = size / 2, size / 2
    radius = size / 2 - 30

    labels = list(scores.keys())
    values = [scores[k] for k in labels]
    n = len(labels)

    # Grid rings at 25, 50, 75, 100
    grid_color = HexColor("#e5e7eb")
    for ring in [25, 50, 75, 100]:
        r = radius * ring / 100
        points = []
        for i in range(n):
            angle = math.pi / 2 + 2 * math.pi * i / n
            points.extend([cx + r * math.cos(angle), cy + r * math.sin(angle)])
        poly = Polygon(points)
        poly.strokeColor = grid_color
        poly.strokeWidth = 0.5
        poly.fillColor = None
        drawing.add(poly)

    # Axis lines
    for i in range(n):
        angle = math.pi / 2 + 2 * math.pi * i / n
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        line = Line(cx, cy, x, y)
        line.strokeColor = grid_color
        line.strokeWidth = 0.5
        drawing.add(line)

    # Score polygon
    fill = Color(primary_color.red, primary_color.green, primary_color.blue, 0.25)
    score_points = []
    for i, val in enumerate(values):
        angle = math.pi / 2 + 2 * math.pi * i / n
        r = radius * val / 100
        score_points.extend([cx + r * math.cos(angle), cy + r * math.sin(angle)])
    poly = Polygon(score_points)
    poly.fillColor = fill
    poly.strokeColor = primary_color
    poly.strokeWidth = 1.5
    drawing.add(poly)

    # Score dots + labels
    for i, (label, val) in enumerate(zip(labels, values)):
        angle = math.pi / 2 + 2 * math.pi * i / n
        r = radius * val / 100
        dot_x = cx + r * math.cos(angle)
        dot_y = cy + r * math.sin(angle)
        dot = Circle(dot_x, dot_y, 3)
        dot.fillColor = primary_color
        dot.strokeColor = None
        drawing.add(dot)

        lx = cx + (radius + 16) * math.cos(angle)
        ly = cy + (radius + 16) * math.sin(angle)
        s = String(lx, ly - 3, f"{label} ({int(val)})")
        s.fontName = UNICODE_FONT
        s.fontSize = 7
        s.fillColor = HexColor("#374151")
        s.textAnchor = "middle"
        drawing.add(s)

    return drawing


def build_platform_bar_chart(
    platforms: dict[str, float],
    width: int = 400,
    bar_height: int = 22,
    gap: int = 8,
) -> Drawing:
    """Build horizontal bar chart for platform readiness scores."""
    from reportlab.graphics.shapes import Rect

    label_width = 100
    bar_area = width - label_width - 10
    n = len(platforms)
    height = n * (bar_height + gap) + gap

    drawing = Drawing(width, height)

    for i, (name, score) in enumerate(platforms.items()):
        y = height - (i + 1) * (bar_height + gap)

        s = String(label_width - 5, y + bar_height / 2 - 3, name)
        s.fontName = UNICODE_FONT
        s.fontSize = 9
        s.fillColor = HexColor("#374151")
        s.textAnchor = "end"
        drawing.add(s)

        bg = Rect(label_width, y, bar_area, bar_height)
        bg.fillColor = HexColor("#f3f4f6")
        bg.strokeColor = None
        bg.rx = 3
        bg.ry = 3
        drawing.add(bg)

        bar_w = bar_area * min(score, 100) / 100
        if bar_w > 0:
            bar = Rect(label_width, y, bar_w, bar_height)
            bar.fillColor = score_color(score)
            bar.strokeColor = None
            bar.rx = 3
            bar.ry = 3
            drawing.add(bar)

        score_text = String(label_width + bar_w + 5, y + bar_height / 2 - 3, str(int(score)))
        score_text.fontName = UNICODE_FONT
        score_text.fontSize = 8
        score_text.fillColor = HexColor("#6b7280")
        drawing.add(score_text)

    return drawing


def build_trend_line_chart(
    points: list[tuple[str, float]],
    width: int = 460,
    height: int = 140,
    primary_color: Color = DEFAULT_PRIMARY_COLOR,
    y_label: str = "SoV %",
) -> Drawing:
    """Build a simple line chart for Share-of-Voice trend over time.

    points: list of (label, value) pairs, oldest first. Values 0..100.
    Returns an empty drawing if fewer than 2 points.
    """
    from reportlab.graphics.shapes import Rect, Polygon, PolyLine

    drawing = Drawing(width, height)

    if not points or len(points) < 2:
        # Placeholder
        s = String(
            width / 2,
            height / 2 - 4,
            "Not enough history to show a trend.",
        )
        s.fontName = UNICODE_FONT
        s.fontSize = 9
        s.fillColor = HexColor("#9ca3af")
        s.textAnchor = "middle"
        drawing.add(s)
        return drawing

    # Plot area
    padding_left = 36
    padding_right = 12
    padding_top = 10
    padding_bottom = 22
    plot_w = width - padding_left - padding_right
    plot_h = height - padding_top - padding_bottom
    plot_x0 = padding_left
    plot_y0 = padding_bottom

    # Background
    bg = Rect(plot_x0, plot_y0, plot_w, plot_h)
    bg.fillColor = HexColor("#f9fafb")
    bg.strokeColor = None
    drawing.add(bg)

    # Y gridlines at 0, 25, 50, 75, 100
    for pct in (0, 25, 50, 75, 100):
        y = plot_y0 + plot_h * pct / 100
        line = Line(plot_x0, y, plot_x0 + plot_w, y)
        line.strokeColor = HexColor("#e5e7eb")
        line.strokeWidth = 0.5
        drawing.add(line)

        lbl = String(plot_x0 - 4, y - 3, f"{pct}%")
        lbl.fontName = UNICODE_FONT
        lbl.fontSize = 7
        lbl.fillColor = HexColor("#9ca3af")
        lbl.textAnchor = "end"
        drawing.add(lbl)

    n = len(points)
    x_step = plot_w / max(n - 1, 1)

    # Area fill under line
    area_pts = [plot_x0, plot_y0]
    for i, (_, val) in enumerate(points):
        x = plot_x0 + i * x_step
        y = plot_y0 + plot_h * max(0.0, min(100.0, float(val))) / 100
        area_pts.extend([x, y])
    area_pts.extend([plot_x0 + (n - 1) * x_step, plot_y0])
    area = Polygon(area_pts)
    area.fillColor = Color(primary_color.red, primary_color.green, primary_color.blue, 0.15)
    area.strokeColor = None
    drawing.add(area)

    # Line
    line_pts = []
    for i, (_, val) in enumerate(points):
        x = plot_x0 + i * x_step
        y = plot_y0 + plot_h * max(0.0, min(100.0, float(val))) / 100
        line_pts.extend([x, y])
    pline = PolyLine(line_pts)
    pline.strokeColor = primary_color
    pline.strokeWidth = 1.5
    drawing.add(pline)

    # Dots + x labels (every nth label to avoid overlap)
    label_every = max(1, n // 6)
    for i, (label, val) in enumerate(points):
        x = plot_x0 + i * x_step
        y = plot_y0 + plot_h * max(0.0, min(100.0, float(val))) / 100
        dot = Circle(x, y, 2.2)
        dot.fillColor = primary_color
        dot.strokeColor = None
        drawing.add(dot)

        if i % label_every == 0 or i == n - 1:
            xs = String(x, plot_y0 - 11, str(label))
            xs.fontName = UNICODE_FONT
            xs.fontSize = 7
            xs.fillColor = HexColor("#6b7280")
            xs.textAnchor = "middle"
            drawing.add(xs)

    return drawing
