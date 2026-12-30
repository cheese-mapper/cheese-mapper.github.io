"""Generates assets/cheese.svg: a cheese whose surface is a forest orienteering map.
The terrain is a height model: contours, streams and paths follow it, and every
control is placed on a mapped feature. Needs: numpy shapely contourpy."""
import heapq, math, random, sys
import numpy as np
from contourpy import contour_generator
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

R = random.Random(5); N = 345; ST = 5
INK, BROWN, BLUE, WATER, PURPLE = "#1a1a1a", "#b8560f", "#0084c4", "#6cc8ee", "#b0119f"
YEL, HALF, G1, G2, G3 = "#ffbe45", "#ffdf9e", "#cdf0b6", "#8fd977", "#3aa83a"
ax = np.arange(-N, N+1, ST); X, Y = np.meshgrid(ax, ax)
# holes in the cheese are lakes: x, y, radius
LAKES = [(-196, 34, 30), (-28, -176, 24), (206, -168, 24), (-108, 176, 36), (252, 34, 20), (62, 6, 21), (176, 188, 27)]

def noise(scale, seed):
    r = np.random.RandomState(seed); z = np.zeros_like(X, float)
    for _ in range(26):
        a, k, p = r.uniform(0, 2*np.pi), r.normal(1, .3)/scale, r.uniform(0, 2*np.pi)
        z += np.cos(k*(X*np.cos(a) + Y*np.sin(a)) + p)
    return z/5
Z = 15*noise(68, 3) + 4*noise(26, 8) + .035*X - .03*Y
for x, y, h, s in [(-110, -78, 26, 62), (118, -88, 24, 52), (30, 112, 20, 50), (-235, 130, 14, 45), (118, 118, 12, 34)]:
    Z += h*np.exp(-((X-x)**2 + (Y-y)**2)/(2*s*s))
def at(F, x, y): return F[int(round((y+N)/ST)), int(round((x+N)/ST))]
for x, y, r in LAKES:
    D = np.hypot(X-x, Y-y); rim = Z[(D > r) & (D < r+9)].min() - 3
    w = np.clip((D-r)/(r*1.5), 0, 1); w = w*w*(3-2*w); Z = rim*(1-w) + Z*w

svg = []
def d(g):
    if g.geom_type == "Polygon": return "".join("M" + " ".join(f"{x:.1f} {y:.1f}" for x, y in list(r.coords)[:-1]) + "Z" for r in [g.exterior, *g.interiors])
    if g.geom_type == "LineString": return "M" + " ".join(f"{x:.1f} {y:.1f}" for x, y in g.coords)
    return "".join(d(q) for q in getattr(g, "geoms", []) if q.geom_type != "Point")
def put(g, **k):
    p = d(g)
    if p: svg.append(f'<path d="{p}" ' + " ".join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + "/>")
def line(g, c, w, **k): put(g, fill="none", stroke=c, stroke_width=w, stroke_linejoin="round", **k)
def region(F, lo):
    f, _ = contour_generator(X, Y, F, fill_type="OuterOffset").filled(lo, 1e9); o = []
    for p, off in zip(f, _):
        q = Polygon(p[off[0]:off[1]], [p[a:b] for a, b in zip(off[1:], off[2:])]).buffer(0)
        if q.area > 260: o.append(q.simplify(.5))
    return unary_union(o)
def smooth(p, n=2):
    for _ in range(n):
        q = [p[0]]
        for a, b in zip(p, p[1:]): q += [(.75*a[0]+.25*b[0], .75*a[1]+.25*b[1]), (.25*a[0]+.75*b[0], .25*a[1]+.75*b[1])]
        p = q + [p[-1]]
    return LineString(p).simplify(.35)

lakes = []
for i, (x, y, r) in enumerate(LAKES):
    lakes.append(Polygon([(x + r*(1+.07*math.sin(2*t+i)+.05*math.sin(3*t+2*i))*math.cos(t), y + r*(1+.07*math.sin(2*t+i)+.05*math.sin(3*t+2*i))*math.sin(t)) for t in np.arange(0, 6.28, .2)]))
LK = unary_union(lakes)

# shortest routes over the terrain: avoid climbing and water, as real paths do
def route(a, b, climb=1.3, wet=True, step=2):
    I = lambda v: int(round((v+N)/ST)); s, e = (I(a[1]), I(a[0])), (I(b[1]), I(b[0])); n = len(ax)
    block = np.zeros_like(Z, bool)
    if wet:
        for x, y, r in LAKES: block |= np.hypot(X-x, Y-y) < r*1.12 + 6
    dist, prev, q = {s: 0}, {}, [(0, s)]
    while q:
        c, u = heapq.heappop(q)
        if u == e: break
        if c > dist[u]: continue
        for i, j in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1), (1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)]:
            v = (u[0]+i, u[1]+j)
            if 0 <= v[0] < n and 0 <= v[1] < n and not block[v]:
                w = c + math.hypot(i, j) + climb*abs(Z[v]-Z[u])
                if w < dist.get(v, 1e9): dist[v] = w; prev[v] = u; heapq.heappush(q, (w, v))
    p = [e]
    while p[-1] != s: p.append(prev[p[-1]])
    p = [(X[k], Y[k]) for k in p[::-1]]
    return smooth(p[:-1:step] + [p[-1]])

# streams run downhill between lakes; carve their valleys so the contours bend upstream
streams = []
for x0, y0, x1, y1 in [(-196, 34, -108, 176), (-28, -176, 62, 6), (62, 6, 176, 188), (252, 34, 176, 188), (206, -168, 330, -60)]:
    q = [p for p in route((x0, y0), (x1, y1), 3.5, False, 4).coords]; L = LineString(q); m = int(L.length/9); c = []
    for k in range(m+1):
        a, b = L.interpolate(k/m, normalized=True), L.interpolate(min(1, k/m+.01), normalized=True); h = math.dist((a.x, a.y), (b.x, b.y)) or 1
        w = 5*math.sin(k*.9+x0)*math.sin(math.pi*k/m); c.append((a.x-(b.y-a.y)/h*w, a.y+(b.x-a.x)/h*w))
    z0, z1 = at(Z, x0, y0), at(Z, x1, y1); D = np.full(Z.shape, 1e9); T = np.zeros(Z.shape)
    for k in range(0, m+1):
        e = np.hypot(X-c[k][0], Y-c[k][1]); n = e < D; D[n] = e[n]; T[n] = z0+(z1-z0)*k/m
    w = np.exp(-(D/24)**2); Z = np.where(Z > T, Z*(1-w)+T*w, Z); streams.append(smooth(c, 1))

# vegetation: mostly white runnable forest, clearings on gentle ground, thickets
put(Point(0, 0).buffer(N-8), fill="#fff")
yel = region(noise(52, 14), .62).difference(LK); half = region(noise(40, 31), 1.0).difference(yel)
put(half, fill=HALF); put(yel, fill=YEL)
wood = lambda F, lo: region(F, lo).difference(yel.buffer(1.5)).difference(half)
g = noise(38, 44); put(wood(g, .78), fill=G1); put(wood(g, 1.15), fill=G2); put(wood(g, 1.5), fill=G3)
line(yel.boundary, INK, 1.7, stroke_dasharray="0 5", stroke_linecap="round")

marsh = unary_union([Point(x, y).buffer(r*1.75) for x, y, r in (LAKES[0], LAKES[3], LAKES[6])]).intersection(region(-Z + np.array(0), -1e8)).difference(LK.buffer(2))
for y in range(-N, N, 7):
    m = LineString([(-N, y), (N, y)]).intersection(marsh)
    for q in getattr(m, "geoms", [m]):
        if q.length > 10: line(q, BLUE, 1.5)

lo, hi = np.percentile(Z, [2, 99.5]); IV = 5; levels = np.arange(math.floor(lo/IV)*IV, hi, IV); cg = contour_generator(X, Y, Z)
for i, lv in enumerate(levels):
    for c in cg.lines(lv):
        L = LineString(c)
        if L.length < 26: continue
        if (c[0] == c[-1]).all() and L.length < 60 and Polygon(c).area < 120: continue
        line(L.simplify(.3).difference(LK.buffer(3)), BROWN, 3.6 if i % 5 == 0 else 1.9, stroke_linecap="round")

for s in streams: line(s.difference(LK), BLUE, 3)
put(LK, fill=WATER, stroke=INK, stroke_width=3)

road = route((-335, 85), (335, -45), .5); paths = [route((-90, -330), (0, 80), .9), route((-215, -255), (-60, -60), .9), route((0, 80), (60, 335), .9), route((140, 20), (225, 255), .9), route((40, -40), (290, -190), .9)]
for p in paths[2:]: line(p, INK, 3, stroke_dasharray="12 5")
for p in paths[:2]: line(p, INK, 3, stroke_dasharray="12 5")
line(road, INK, 8); line(road, "#e6b994", 4.6)

def spot(x, y, r=60, high=True):
    M = np.hypot(X-x, Y-y) < r; F = np.where(M, Z if high else -Z, -1e9); k = np.unravel_index(F.argmax(), F.shape); return float(X[k]), float(Y[k])
gy, gx = np.gradient(Z, ST); steep = np.hypot(gx, gy)
def cliff(x, y, r=50, n=5):
    M = np.where((np.hypot(X-x, Y-y) < r), steep, -1); k = np.unravel_index(M.argmax(), M.shape); p = [(float(X[k]), float(Y[k]))]
    for sgn in (1, -1):
        q = p[0] if sgn == 1 else p[-1]
        for _ in range(n):
            a, b = at(gx, *q), at(gy, *q); h = math.hypot(a, b) or 1; q = (q[0]-sgn*b/h*4, q[1]+sgn*a/h*4)
            p = [q]+p if sgn == 1 else p+[q]
    line(LineString(p), INK, 4)
    for q in p[1:-1:2]:
        a, b = at(gx, *q), at(gy, *q); h = math.hypot(a, b) or 1; line(LineString([q, (q[0]-a/h*8, q[1]-b/h*8)]), INK, 2.2)
    return p[len(p)//2]
def boulder(x, y): svg.append(f'<circle cx="{x}" cy="{y}" r="4.6" fill="{INK}"/>'); return x, y
c1 = cliff(-150, -130); c2 = cliff(60, 150, 40); cliff(165, -50); cliff(-255, 95, 40)
for x, y in [(-60, -110), (-75, -120), (150, -130), (-20, 170), (-260, -60), (100, -230), (225, 100), (-170, 105), (280, -70), (20, -110)]: boulder(x, y)
b1 = boulder(118, -196)
hill = spot(-110, -78, 45); svg.append(f'<circle cx="{hill[0]}" cy="{hill[1]}" r="5" fill="{BROWN}"/>')
hut = (-62, 232); svg.append(f'<path d="M{hut[0]-8} {hut[1]-6}l15-3 2 12-15 3z" fill="{INK}"/>')
for x in range(-260, 330, 130): line(LineString([(x+12, -N), (x-12, N)]), BLUE, 1.1)

# --- course: start at a path end, then feature to feature ---------------------------------
def meet(a, b, near):
    p = a.intersection(b); c = [p] if p.geom_type == "Point" else [q if q.geom_type == "Point" else q.centroid for q in getattr(p, "geoms", [])]
    c = c or [a.interpolate(a.project(Point(near)))]; q = min(c, key=lambda q: q.distance(Point(near))); return q.x, q.y
lakeedge = lambda i, a: (LAKES[i][0] + LAKES[i][2]*math.cos(a), LAKES[i][1] + LAKES[i][2]*math.sin(a))
course = [("road", (lambda q: (q.x, q.y))(road.interpolate(62))), ("cliff", c1), ("lake edge", lakeedge(1, .4)), ("boulder", b1), ("path/road junction", meet(paths[4], road, (60, -30))), ("cliff", c2), ("hut", hut), ("lake edge", lakeedge(6, 3.6))]
pts = [p for _, p in course]; print(*[f"{i}: {n} ({p[0]:.0f},{p[1]:.0f})" for i, (n, p) in enumerate(course)], sep="\n")
r = 23; g = [f'<g fill="none" stroke="{PURPLE}" stroke-width="6" stroke-linejoin="round">']
for a, b in zip(pts, pts[1:]):
    L = math.dist(a, b); u, v = (b[0]-a[0])/L, (b[1]-a[1])/L; m = r+6
    g.append(f'<path d="M{a[0]+u*m:.0f} {a[1]+v*m:.0f}L{b[0]-u*m:.0f} {b[1]-v*m:.0f}"/>')
a, b = pts[:2]; t = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))+90
g.append(f'<path d="M0-27L23.4 13.5H-23.4Z" transform="translate({a[0]:.0f} {a[1]:.0f}) rotate({t:.0f})"/>')
for x, y in pts[1:]: g.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}"/>')
g.append(f'<circle cx="{pts[-1][0]:.0f}" cy="{pts[-1][1]:.0f}" r="15"/></g>'); svg += g

# --- the cheese itself --------------------------------------------------------------------
pt = lambda a: (330*math.cos(math.radians(a)), 330*math.sin(math.radians(a)))
p1, p2 = pt(20), pt(75); s1, s2 = [(370+x, 270+y*.636) for x, y in (p1, p2)]; HH = 105
f = lambda p: "%.1f %.1f" % p; dn = lambda p: (p[0], p[1]+HH); A = "A330 210 0 0 "
hole = lambda c, l: "".join(f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="{c}"/>' for x, y, a, b in l)
rim = 'fill="none" stroke="#ffe08a" stroke-width="7" stroke-linejoin="round"'
o = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 680"><defs>
<linearGradient id="r"><stop offset="0" stop-color="#e8871c"/><stop offset=".45" stop-color="#cf6512"/><stop offset="1" stop-color="#8f3d0b"/></linearGradient>
<linearGradient id="i"><stop offset="0" stop-color="#d9951f"/><stop offset="1" stop-color="#f3b43a"/></linearGradient>
<clipPath id="a"><path d="M0 0L{f(p1)} A330 330 0 1 0 {f(p2)} Z"/></clipPath><clipPath id="b"><path d="M0 0L{f(p1)} A330 330 0 0 1 {f(p2)} Z"/></clipPath>
<g id="t">{chr(10).join(svg)}</g></defs>
<ellipse cx="420" cy="440" rx="385" ry="222" fill="#062a1c"/>
<path d="M370 270L{f(s1)} L{f(dn(s1))} L370 375Z" fill="url(#i)"/>{hole("#a8650f", [(470,345,17,13),(590,375,22,16),(640,420,10,8)])}
<path d="M700 270{A}1 {f(s1)} L{f(dn(s1))}{A}0 700 375Z" fill="#8f3d0b"/>
<path d="M{f(s2)}{A}1 40 270V375{A}0 {f(dn(s2))}Z" fill="url(#r)"/>
<g transform="translate(370 270) scale(1 .636)"><g clip-path="url(#a)"><use href="#t"/></g><path d="M0 0L{f(p1)} A330 330 0 1 0 {f(p2)} Z" {rim}/></g>
<g transform="translate(105 88)"><path d="M370 270L{f(s2)} L{f(dn(s2))} L370 375Z" fill="#b9761a"/>{hole("#7d470b", [(396,372,8,14),(428,452,9,17)])}
<path d="M{f(s1)}{A}1 {f(s2)} L{f(dn(s2))}{A}0 {f(dn(s1))}Z" fill="url(#r)"/>
<g transform="translate(370 270) scale(1 .636)"><g clip-path="url(#b)"><use href="#t"/></g><path d="M0 0L{f(p1)} A330 330 0 0 1 {f(p2)} Z" {rim}/></g></g>
</svg>
'''
open(sys.argv[1], "w", newline="\n").write(o)
