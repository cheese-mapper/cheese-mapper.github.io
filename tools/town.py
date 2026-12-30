"""Generates assets/town-map.svg, a fictional town drawn in the style of a sprint
orienteering map (ISSprOM). Units are metres. Needs: numpy shapely contourpy."""
import math, random, sys
import numpy as np
from contourpy import contour_generator
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union, polygonize, split
from shapely import affinity as af

R = random.Random(21)
W, H = 1000, 440
FRAME = box(-15, -15, W + 15, H + 15)
INK, BUILD, ROAD, PAVED = "#1a1a1a", "#6e6c6b", "#e6b994", "#f4dcc6"
YEL, HALF, OLIVE = "#ffbf4d", "#ffdd9b", "#a3b437"
G1, G2, G3 = "#c9efb4", "#8fd977", "#38a838"
BROWN, BLUE, WATER, PURPLE = "#c0642c", "#0095d3", "#86d3f1", "#b0119f"

def spline(p, closed=False, n=10):
    out = []; m = len(p)
    for i in range(m if closed else m - 1):
        a, b, c, d = [p[j % m] if closed else p[min(max(j, 0), m - 1)] for j in (i - 1, i, i + 1, i + 2)]
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2*b[q] + (c[q]-a[q])*t + (2*a[q]-5*b[q]+4*c[q]-d[q])*t*t + (3*b[q]-a[q]-3*c[q]+d[q])*t**3) for q in (0, 1)))
    out.append(out[0] if closed else p[-1])
    return LineString(out)

def polys(g):
    if g.is_empty: return []
    if g.geom_type == "Polygon": return [g]
    return [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]

def lines(g):
    if g.is_empty: return []
    if g.geom_type in ("LineString", "LinearRing"): return [g]
    return [y for x in getattr(g, "geoms", []) for y in lines(x)]

def axes(p):
    c = list(p.minimum_rotated_rectangle.exterior.coords)
    e = sorted([(math.dist(c[0], c[1]), c[0], c[1]), (math.dist(c[1], c[2]), c[1], c[2])], reverse=True)
    (l, a, b), (s, _, _) = e
    return l, s, math.atan2(b[1]-a[1], b[0]-a[0])

def cut(p, target, wobble=.1, out=None):
    """Recursive subdivision across the long axis, the way real blocks and plots form."""
    if p.area < target * R.uniform(.8, 1.5): return [p]
    l, s, a = axes(p); c = p.minimum_rotated_rectangle.centroid
    k = R.uniform(-.13, .13) * l; x, y = c.x + k*math.cos(a), c.y + k*math.sin(a)
    n = a + math.pi/2 + R.uniform(-wobble, wobble)
    ln = LineString([(x - 2e3*math.cos(n), y - 2e3*math.sin(n)), (x + 2e3*math.cos(n), y + 2e3*math.sin(n))])
    if out is not None: out += lines(ln.intersection(p))
    r = []
    for q in polys(split(p, ln)): r += cut(q, target, wobble, out)
    return r

def rect(x, y, w, h, a): return af.translate(af.rotate(box(-w/2, -h/2, w/2, h/2), math.degrees(a), origin=(0, 0)), x, y)

svg = {k: [] for k in "base ground green olive paved contour water stairs build line tree top".split()}
def d(g):
    s = ""
    if g.geom_type == "Polygon":
        for r in [g.exterior, *g.interiors]: s += "M" + " ".join(f"{x:.1f} {y:.1f}" for x, y in list(r.coords)[:-1]) + "Z"
    elif g.geom_type in ("LineString", "LinearRing"): s = "M" + " ".join(f"{x:.1f} {y:.1f}" for x, y in g.coords)
    else: s = "".join(d(x) for x in getattr(g, "geoms", []) if x.geom_type != "Point")
    return s
def put(layer, g, **k):
    p = d(g)
    if p: svg[layer].append(f'<path d="{p}" ' + " ".join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + "/>")
def area(layer, g, fill, stroke=None, sw=.35):
    put(layer, g, fill=fill, **({"stroke": stroke, "stroke_width": sw, "stroke_linejoin": "round"} if stroke else {}))
def fence(g, gap=7, tick=1.9):
    for l in lines(g):
        put("line", l, fill="none", stroke=INK, stroke_width=.65)
        t = []
        for i in range(1, int(l.length // gap) + 1):
            a, b = l.interpolate(i*gap - .5), l.interpolate(i*gap)
            q = math.atan2(b.y-a.y, b.x-a.x) + math.radians(60); t.append(LineString([b, (b.x + tick*math.cos(q), b.y + tick*math.sin(q))]))
        if t: put("line", unary_union(t), fill="none", stroke=INK, stroke_width=.55)
features, trees = [], []
def tree(x, y, big=None):
    big = R.random() < .45 if big is None else big
    trees.append(Point(x, y).buffer(1.6))
    svg["tree"].append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{1.75 if big else 1.15}" ' + (f'fill="#fff" stroke="{G3}" stroke-width=".95"/>' if big else f'fill="{G3}"/>'))
def scatter(p, n, gap=5, big=None):
    x0, y0, x1, y1 = p.bounds; got = []
    for _ in range(n * 12):
        q = Point(R.uniform(x0, x1), R.uniform(y0, y1))
        if len(got) < n and p.contains(q) and all(q.distance(g) > gap for g in got): got.append(q); tree(q.x, q.y, big)

# --- skeleton: river, ring road on the old wall, roads leading out ---------------------------
river_l = spline([(-30, 262), (120, 296), (290, 334), (430, 326), (560, 304), (700, 326), (850, 372), (1030, 380)])
river = river_l.buffer(13)
ring = spline([(238, 168), (262, 92), (345, 56), (440, 52), (540, 72), (612, 122), (622, 190), (580, 252), (490, 281), (390, 284), (290, 250)], True)
out = [spline(p) for p in [
    [(-30, 176), (80, 158), (170, 172), (238, 168)], [(440, 52), (432, 10), (446, -30)],
    [(612, 122), (720, 118), (850, 150), (1030, 142)], [(540, 72), (590, 20), (640, -30)],
    [(400, 283), (404, 330), (380, 392), (392, 470)], [(580, 252), (612, 318), (640, 380), (628, 470)],
    [(392, 402), (510, 392), (638, 398)], [(638, 380), (760, 396), (880, 428), (930, 470)],
    [(800, 136), (786, 210), (806, 280), (800, 356), (792, 402)], [(720, 118), (742, 50), (724, -30)], [(238, 168), (212, 90), (236, 40), (215, -30)]]]
main = [ring, *out]
high = [spline([(238, 168), (300, 158), (366, 170), (430, 160), (520, 172), (620, 168)]), spline([(440, 52), (428, 110), (440, 160), (424, 220), (400, 283)])]
quay = [river_l.parallel_offset(21, "left"), river_l.parallel_offset(21, "right")]
quay = [l for q in quay for l in lines(q)]
ringp = Polygon(ring.coords)

def height(x, y):
    hill = 27*np.exp(-(((x-98)/72)**2 + ((y-62)/50)**2)) + 3*np.exp(-(((x-140)/20)**2 + ((y-95)/16)**2))
    ne = 15*np.exp(-(((x-905)/150)**2 + ((y+20)/105)**2)) + 1.6*np.sin(x/47+1)*np.cos(y/39)
    south = np.maximum(0, y-350)*.07
    return hill + ne + south + 1.1*np.sin(x/31+y/53) + .7*np.cos(x/19-y/23)

def kind(p):
    c = p.representative_point()
    if ringp.contains(c): return "old"
    if c.x < 235 and c.y < 170: return "castle"
    if c.x < 400 and c.y > 300: return "park"
    if c.x < 300: return "slab"
    if c.y > 300 and c.x < 640: return "peri"
    if c.x > 800 and c.y < 145 or c.x > 735 and c.y < 120: return "villa"
    if c.x > 800 and c.y < 330: return "school"
    if c.y > 390: return "villa"
    if c.x > 622 and c.y > 120: return "slab"
    return "peri" if c.y < 120 and c.x < 640 else "villa"

land = FRAME.difference(river)
net = unary_union([*main, *high, *quay, river_l, FRAME.exterior])
side = []
for r in polygonize(net):
    k = kind(r)
    t = {"old": 2300, "peri": 4200, "villa": 6200, "slab": 9500}.get(k)
    if t:
        ls = []; cut(r, t, .09, ls); side += [(l, k) for l in ls]
road = unary_union([l.buffer(5.6) for l in main] + [l.buffer(4) for l in high] + [l.buffer(3.4) for l in quay]).intersection(FRAME)
lanes = unary_union([l.buffer({"old": R.uniform(2, 3.2)}.get(k, 3.2), cap_style=2) for l, k in side])
bridges = unary_union([l.buffer(5.6, cap_style=2) for l in out[4:6]] + [LineString([(488, 270), (494, 350)]).buffer(2, cap_style=2)])
square = Polygon([(394, 142), (452, 136), (461, 183), (430, 192), (398, 186)])
church = af.rotate(unary_union([box(-19, -6.5, 15, 6.5), box(-2, -11, 7, 11), Point(15, 0).buffer(6.5), box(-26, -4.5, -18, 4.5)]), 8, origin=(0, 0))
church = af.translate(church, 500, 208); close = church.buffer(9, join_style=2)

area("base", FRAME, PAVED)
area("base", unary_union([l.buffer(5.6) for l in main]), ROAD, INK, .3)
paths, buildings, walls = [], [], []
blocks = land.difference(unary_union([road, lanes, square, close, bridges]))
blocks = [b for p in polys(blocks.buffer(-1.6).buffer(1.6)) for b in [p.simplify(.25)] if b.area > 45]

def house(p, gap):
    l, s, a = axes(p); c = p.representative_point() if not p.contains(p.centroid) else p.centroid
    w, h = min(R.uniform(11, 18), l-gap), min(R.uniform(8.5, 12), s-gap)
    if min(w, h) < 5: return None
    b = rect(c.x, c.y, w, h, a)
    if R.random() < .5: b = b.union(af.rotate(rect(c.x + w*.28, c.y + h*.42, w*.42, h*.75, 0), math.degrees(a), origin=(c.x, c.y)))
    return b if p.buffer(-.8).contains(b) else None

def perimeter(b, lot, dep, yard):
    inner = b.buffer(-dep[1]); parts = []
    lots = cut(b, lot, .05); R.shuffle(lots); skip = max(1, len(lots)//7)
    for i, p in enumerate(lots):
        ringpart = p.intersection(b.difference(b.buffer(-R.uniform(*dep), join_style=2)))
        if i < skip and b.area > 700:
            if i == 0 and R.random() < .6: area("build", p.intersection(b.difference(inner)), "#cfcbc8", INK, .3)
            continue
        parts.append(ringpart)
    u = unary_union(parts).buffer(.25, join_style=2).buffer(-.25, join_style=2).intersection(b)
    u = unary_union([q for q in polys(u) if q.area > 30]); buildings.append(u)
    for c in polys(b.difference(u).buffer(-.7).buffer(.7)):
        if c.area < 25: continue
        k = R.choices(yard, k=1)[0]
        if k: area("olive" if k == OLIVE else "ground", c, k, INK, .25)
        if c.area > 160:
            if R.random() < .55:
                a = axes(c); q = rect(c.centroid.x, c.centroid.y, R.uniform(7, 12), R.uniform(5, 8), a[2])
                if c.buffer(-2).contains(q): buildings.append(q)
            if k != OLIVE:
                scatter(c.buffer(-2.5), int(c.area/150)+1, 5)
                l, s, a = axes(c); m = c.centroid
                w = LineString([(m.x-90*math.sin(a), m.y+90*math.cos(a)), (m.x, m.y)]).intersection(c)
                walls.extend(x for x in lines(w) if x.length > 5)

for b in blocks:
    k = kind(b); wet = b.distance(river) < 9 and b.minimum_rotated_rectangle.area > 0 and b.area/b.length < 6
    if wet:
        area("ground", b, YEL, INK, .25); scatter(b.buffer(-2), int(b.area/90), 8, True); continue
    if k == "old": perimeter(b, 210, (9, 15), [None, None, PAVED, YEL, OLIVE])
    elif k == "peri": perimeter(b, 330, (11, 14), [YEL, YEL, OLIVE, None])
    elif k == "villa":
        area("olive", b, OLIVE, INK, .25)
        for p in cut(b, 520, .05):
            q = house(p, 5)
            if q: buildings.append(q)
            if R.random() < .5:
                l, s, a = axes(p); e = rect(p.centroid.x + l*.33*math.cos(a), p.centroid.y + l*.33*math.sin(a), 5, 3.6, a)
                if p.contains(e) and (not q or e.distance(q) > 1.5): buildings.append(e)
            if R.random() < .25: fence(p.exterior.intersection(b.buffer(-2)))
        rim = b.buffer(-.7).exterior; n = rim.length; s = 0
        while s < n:
            e = s + R.uniform(18, 55); seg = LineString([rim.interpolate(min(t, n)) for t in np.arange(s, min(e, n)+.1, 1.5)]) if min(e, n)-s > 3 else None
            if seg:
                if R.random() < .55: put("line", seg, fill="none", stroke="#1f7a32", stroke_width=1.3)
                else: fence(seg)
            s = e + R.uniform(3, 9)
    elif k == "slab":
        area("ground", b, YEL, INK, .25); l, s, a = axes(b); c = b.centroid; placed = []
        horiz = R.random() < .5; step = R.uniform(25, 31); L = R.uniform(34, 52)
        for i in range(-6, 7):
            for j in range(-3, 4):
                u, v = (j*(L+13), i*step) if horiz else (i*step, j*(L+13))
                q = rect(c.x+u*math.cos(a)-v*math.sin(a), c.y+u*math.sin(a)+v*math.cos(a), L if horiz else 11.5, 11.5 if horiz else L, a)
                if b.buffer(-4).contains(q) and R.random() < .93:
                    if R.random() < .5: q = q.union(af.translate(q, 3*math.cos(a), 3*math.sin(a)).intersection(af.scale(q, 1.2, 1.2)).buffer(0))
                    placed.append(q)
        placed = [q for q in placed if q.geom_type == "Polygon"]; buildings.extend(placed)
        for q in placed:  # footpath along each front, joined to the nearest street
            l2, s2, a2 = axes(q); o = 8.6
            f = LineString([(q.centroid.x + t*math.cos(a2) - o*math.sin(a2), q.centroid.y + t*math.sin(a2) + o*math.cos(a2)) for t in (-80, 80)]).intersection(b)
            paths.extend((x, 1.1) for x in lines(f) if x.length > 12)
        free = b.buffer(-4).difference(unary_union([q.buffer(4) for q in placed] or [Point(0, 0)])); scatter(free, int(b.area/210), 6)
        spots = [p for p in cut(free, 330) if p.geom_type == "Polygon" and p.area > 120] if free.geom_type == "Polygon" else []
        for p in spots[:2]:
            q = Point(p.centroid).buffer(5.5)
            if free.contains(q): area("paved", q, HALF, INK, .25); svg["line"].append(f'<path d="M{p.centroid.x-1.4:.1f} {p.centroid.y-1.4:.1f}l2.8 2.8m0-2.8l-2.8 2.8" stroke="{INK}" stroke-width=".7"/>')
    elif k == "park":
        area("ground", b, YEL, INK, .25); inn = b.buffer(-5)
        if b.area > 4000:
            for x, y, r in [(70, 372, 34), (175, 412, 30), (318, 402, 30), (255, 366, 17), (20, 420, 30)]:
                g = spline([(x + r*R.uniform(.75, 1.2)*1.35*math.cos(t), y + r*R.uniform(.7, 1.1)*math.sin(t)) for t in np.arange(0, 6.2, .9)], True)
                g = Polygon(g.coords).intersection(inn); area("green", g, "#fff"); scatter(g, 4, 9)
                q = af.scale(g, .45, .5); area("green", q, R.choice([G1, G2]))
            pond = Polygon(spline([(196, 366), (214, 358), (236, 364), (232, 380), (212, 388), (198, 380)], True).coords)
            area("water", pond, WATER, INK, .7); features.append(("pond", Point(196, 372)))
            for p in ([(-20, 398), (60, 396), (120, 382), (180, 392), (240, 396), (300, 376), (392, 386)], [(120, 330), (128, 356), (120, 382), (112, 420), (120, 460)], [(180, 392), (188, 352), (230, 348), (300, 376), (290, 420), (300, 460)], [(60, 396), (40, 350), (20, 310)]):
                paths.append((spline(p).intersection(b), 1.5))
            scatter(inn.difference(pond.buffer(4)), 60, 9)
    elif k == "castle":
        area("green", b, "#fff", INK, .25)
        for x, y, rx, ry, c in [(40, 36, 26, 20, G1), (152, 40, 20, 26, G2), (60, 112, 30, 12, G1), (170, 118, 24, 14, YEL), (15, 120, 24, 22, YEL), (110, 12, 26, 9, G3), (190, 20, 14, 20, HALF)]:
            g = Polygon(spline([(x + rx*R.uniform(.7, 1.25)*math.cos(t), y + ry*R.uniform(.7, 1.25)*math.sin(t)) for t in np.arange(0, 6.2, .8)], True).coords); area("green", g.intersection(b), c)
        if b.contains(Point(98, 62)):
            plat = Polygon([(74, 50), (98, 42), (124, 52), (122, 76), (96, 84), (75, 74)]); area("paved", plat, PAVED, INK, .25)
            keep = unary_union([box(79, 51, 92, 72), box(79, 66, 112, 77), rect(116, 57, 9, 9, .2)]); buildings.append(keep)
            put("line", LineString(list(plat.exterior.coords)[1:]), fill="none", stroke=INK, stroke_width=1.5, stroke_linejoin="round")
            features.append(("castle wall", Point(124, 52)))
            for p in ([(98, 42), (132, 30), (158, 62), (140, 98), (92, 104), (52, 92), (34, 120), (60, 162)], [(140, 98), (178, 90), (216, 100)], [(34, 120), (0, 96), (-20, 92)]): paths.append((spline(p).intersection(b), 1.2))
            for i in range(11): put("stairs", LineString([(122+i*2.1, 73+i*2.6), (126+i*2.1, 70+i*2.6)]), stroke=INK, stroke_width=.45)
            for x, y in [(66, 40), (70, 90), (132, 84), (58, 62), (146, 20), (84, 28), (28, 76)]:
                svg["line"].append(f'<circle cx="{x}" cy="{y}" r="1.1" fill="{INK}"/>')
            features.append(("boulder", Point(28, 76)))
        scatter(b.buffer(-4), 16, 16)
    elif k == "school":
        area("ground", b, YEL, INK, .25)
        if b.area > 9000:
            f = rect(912, 292, 96, 56, .1)
            area("paved", af.scale(f, 1.13, 1.18).buffer(9).intersection(b), PAVED, INK, .3); area("paved", f, YEL, INK, .3)
            s = unary_union([rect(880, 196, 84, 15, .06), rect(846, 214, 15, 44, .06), rect(890, 214, 15, 34, .06), rect(942, 206, 28, 24, .06)]); buildings.append(s)
            area("paved", s.buffer(9, join_style=2).intersection(b), PAVED, INK, .25)
        scatter(b.buffer(-3).difference(box(835, 180, 985, 340)), 26, 8)

area("green", close, YEL, INK, .25); buildings.append(church)
for a in range(0, 360, 40):
    x, y = 500 + 31*math.cos(math.radians(a)), 208 + 17*math.sin(math.radians(a))
    if close.buffer(-1).contains(Point(x, y)) and church.distance(Point(x, y)) > 2.5: tree(x, y, True)
area("water", river, WATER, INK, .9)
area("stairs", bridges.intersection(river.buffer(3)), ROAD, INK, .5)
for x, y in [(412, 176), (446, 150)]: svg["line"].append(f'<circle cx="{x}" cy="{y}" r="2" fill="{WATER}" stroke="{BLUE}" stroke-width=".8"/>'); features.append(("fountain", Point(x, y)))
for t in range(8): tree(400 + t*7, 143.5 - t*.75, True)
for l in [ring]:  # avenue trees along the ring
    for off in (8.2, -8.2):
        for s in lines(l.parallel_offset(abs(off), "left" if off > 0 else "right")):
            for t in np.arange(4, s.length, 11):
                p = s.interpolate(t)
                if R.random() < .5 and not unary_union(buildings).buffer(1.5).contains(p): tree(p.x, p.y, True)

B = unary_union([b.buffer(0) for b in buildings]).intersection(FRAME)
if paths:
    u = unary_union([p.buffer(w) for p, w in paths if not p.is_empty]).difference(B.buffer(.4)); area("paved", u, PAVED, INK, .3)
gx, gy = np.meshgrid(np.arange(-15, W+16, 4.), np.arange(-15, H+16, 4.)); cg = contour_generator(gx, gy, height(gx, gy))
hide = unary_union([B.buffer(.8), river, road, square])
for i, lv in enumerate(np.arange(-1, 32, 2.5)):
    for c in cg.lines(lv):
        if len(c) > 5:
            for l in lines(LineString(c).simplify(.3).difference(hide)):
                if l.length > 9: put("contour", l, fill="none", stroke=BROWN, stroke_width=.95 if i % 5 == 2 else .55, stroke_linecap="round")
area("build", B, BUILD, INK, .55)
for w in walls: put("line", w.difference(B), fill="none", stroke=INK, stroke_width=.95)
for x in range(60, W, 125): put("top", LineString([(x+9, -15), (x-9, H+15)]).difference(B), fill="none", stroke=BLUE, stroke_width=.35)

# --- course: every control sits on a real feature ------------------------------------------
olive = unary_union([b for b in blocks if kind(b) == "villa"])
corners = []
for b in polys(B):
    c = list(b.exterior.coords)[:-1]
    for i, p in enumerate(c):
        a, e = c[i-1], c[(i+1) % len(c)]
        ang = abs(math.degrees(math.atan2(a[1]-p[1], a[0]-p[0]) - math.atan2(e[1]-p[1], e[0]-p[0]))) % 360
        if 70 < min(ang, 360-ang) < 110 and math.dist(a, p) > 5 and math.dist(e, p) > 5 and olive.distance(Point(p)) > 4: corners.append(("building corner", Point(p)))
want = [(168, 402), (196, 372), (28, 76), (124, 52), (312, 118), (412, 176), (505, 118), (690, 196), (850, 236), (740, 300), (556, 372), (452, 372), (350, 232)]
pts, names = [], []
for w in want:
    best = min(features + corners, key=lambda f: f[1].distance(Point(w)) - (12 if f in features else 0)); pts.append(best[1]); names.append(best[0])
pts[0] = Point(120, 382); names[0] = "path junction"
r = 7.2; top = svg["top"]; top.append(f'<g fill="none" stroke="{PURPLE}" stroke-width="1.15" stroke-linejoin="round">')
for a, b in zip(pts, pts[1:]):
    L = a.distance(b); u, v = (b.x-a.x)/L, (b.y-a.y)/L
    top.append(f'<path d="M{a.x+u*(r+1.6):.1f} {a.y+v*(r+1.6):.1f}L{b.x-u*(r+1.6):.1f} {b.y-v*(r+1.6):.1f}"/>')
a, b = pts[0], pts[1]; ang = math.degrees(math.atan2(b.y-a.y, b.x-a.x)) + 90
top.append(f'<path d="M0-8.6L7.4 4.3H-7.4Z" transform="translate({a.x:.1f} {a.y:.1f}) rotate({ang:.0f})"/>')
for p in pts[1:]: top.append(f'<circle cx="{p.x:.1f}" cy="{p.y:.1f}" r="{r}"/>')
top.append(f'<circle cx="{pts[-1].x:.1f}" cy="{pts[-1].y:.1f}" r="{r-2.2}"/></g><g fill="{PURPLE}" font-family="Arial,Helvetica,sans-serif" font-size="13" stroke="#fff" stroke-width="2.2" stroke-linejoin="round" paint-order="stroke">')
for i, p in enumerate(pts[1:-1], 1): top.append(f'<text x="{p.x+8.5:.1f}" y="{p.y-6:.1f}">{i}</text>')
top.append("</g>")
print(*[f"{i}: {n} ({p.x:.0f},{p.y:.0f})" for i, (n, p) in enumerate(zip(names, pts))], sep="\n")
with open(sys.argv[1], "w", newline="\n") as f:
    f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{2*W}" height="{2*H}">\n' + "\n".join(f"<g>{''.join(v)}</g>" for v in svg.values()) + "\n</svg>\n")
