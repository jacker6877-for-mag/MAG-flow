"""등각(아이소메트릭) SVG 렌더러 — 요구사항 단계 기구 콘셉트 스케치용. 표준 라이브러리만 사용.

좌표: x 오른쪽, y 앞쪽, z 위 (mm). 보는 방향 (+1,+1,+1) → +x, +y, +z 면이 보인다.
shortcut: 면 중심 깊이 정렬(화가 알고리즘)이라 서로 관통하는 형상은 겹침이 틀릴 수 있음.
          콘셉트 스케치용이며, 정확한 형상은 기구 에이전트가 Fusion 360으로 만든다.
"""
import math

VIEW = (1.0, 1.0, 1.0)
LIGHT = (0.35, 0.55, 1.0)
_C30 = math.cos(math.pi / 6)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(v):
    n = math.sqrt(_dot(v, v))
    return tuple(x / n for x in v)


def _map(axis, u, v, a):
    # 2D 단면(u, v) + 축 위치 a → 3D. 좌표 순열이라 법선에도 같은 변환을 쓸 수 있다.
    return {"z": (u, v, a), "x": (a, u, v), "y": (u, a, v)}[axis]


def _shade(hex_color, k):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(min(255, int(c * k)) for c in (r, g, b))


def circle(cx, cy, r, n=16):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rrect(x0, y0, x1, y1, r, n=5):
    """모서리 반경 r인 사각형 (반시계 방향)."""
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


class Scene:
    def __init__(self, title=""):
        self.title = title
        self.faces = []   # (layer, depth, pts3d, fill, opacity)
        self.labels = []  # (p3d, text, dx, dy)
        self.notes = []   # 그림 아래 설명 줄

    def prism(self, poly, axis="z", a0=0.0, a1=1.0, color="#cccccc", layer=0, opacity=1.0):
        """poly(축에 수직인 2D 다각형)를 axis 방향으로 a0~a1만큼 돌출. opacity<1이면 내부가 비쳐 보인다(X-ray 배치도)."""
        area = sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))
        if area > 0:  # 시계 방향이면 반시계로 뒤집어 바깥 법선을 맞춘다
            poly = poly[::-1]
        ax = _map(axis, 0, 0, 1)
        for a, sign in ((a1, 1), (a0, -1)):
            self._face([_map(axis, u, v, a) for u, v in poly], tuple(sign * c for c in ax), color, layer, opacity)
        for i in range(len(poly)):
            (u0, v0), (u1, v1) = poly[i], poly[(i + 1) % len(poly)]
            n = _map(axis, v1 - v0, -(u1 - u0), 0)
            pts = [_map(axis, u0, v0, a0), _map(axis, u1, v1, a0), _map(axis, u1, v1, a1), _map(axis, u0, v0, a1)]
            self._face(pts, n, color, layer, opacity)

    def box(self, x0, y0, z0, x1, y1, z1, color="#cccccc", layer=0, opacity=1.0):
        self.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "z", z0, z1, color, layer, opacity)

    def label(self, p3d, text, dx=40, dy=-30):
        self.labels.append((p3d, text, dx, dy))

    def _face(self, pts, normal, color, layer, opacity=1.0):
        if math.sqrt(_dot(normal, normal)) < 1e-12 or _dot(normal, VIEW) <= 1e-9:
            return
        n = _norm(normal)
        k = 0.62 + 0.45 * max(0.0, _dot(n, _norm(LIGHT)))
        c = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
        self.faces.append((layer, _dot(c, VIEW), pts, _shade(color, k), opacity))


def _proj(p, s):
    x, y, z = p
    return ((x - y) * _C30 * s, ((x + y) * 0.5 - z) * s)


def _scene_svg(scene, s, ox, oy):
    """scene을 (ox, oy) 기준으로 그린 SVG 조각과 폭·높이를 돌려준다."""
    pts2 = [_proj(f[2][i], s) for f in scene.faces for i in range(len(f[2]))]
    minx, maxx = min(p[0] for p in pts2), max(p[0] for p in pts2)
    miny, maxy = min(p[1] for p in pts2), max(p[1] for p in pts2)
    pad_l, pad_r, pad_t = 170, 220, 60  # 좌우 여백은 지시선 라벨 자리
    tx, ty = ox + pad_l - minx, oy + pad_t - miny
    out = []
    if scene.title:
        out.append(f'<text x="{ox + 30}" y="{oy + 28}" class="t">{scene.title}</text>')
    for _, _, f, fill, op in sorted(scene.faces, key=lambda r: (r[0], r[1])):
        d = " ".join(f"{_proj(p, s)[0] + tx:.1f},{_proj(p, s)[1] + ty:.1f}" for p in f)
        extra = f' fill-opacity="{op}" stroke-opacity="{min(1.0, op + 0.3):.2f}"' if op < 1 else ""
        out.append(f'<polygon points="{d}" fill="{fill}"{extra} stroke="#333" stroke-width="0.6" stroke-linejoin="round"/>')
    for p, text, dx, dy in scene.labels:
        x, y = _proj(p, s)
        x, y = x + tx, y + ty
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="#c0392b"/>')
        out.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + dx:.1f}" y2="{y + dy:.1f}" stroke="#c0392b" stroke-width="1"/>')
        anchor = "start" if dx >= 0 else "end"
        out.append(f'<text x="{x + dx + (4 if dx >= 0 else -4):.1f}" y="{y + dy + 4:.1f}" class="l" text-anchor="{anchor}">{text}</text>')
    h = pad_t + (maxy - miny) + 40
    for i, note in enumerate(scene.notes):
        out.append(f'<text x="{ox + 30}" y="{oy + h + 18 * i:.1f}" class="n">{note}</text>')
    w = pad_l + (maxx - minx) + pad_r
    return "\n".join(out), w, h + 18 * len(scene.notes) + 10


_STYLE = ('<style>text{font-family:"Malgun Gothic","Apple SD Gothic Neo",sans-serif;fill:#222}'
          '.t{font-size:18px;font-weight:bold}.l{font-size:13px}.n{font-size:13px;fill:#444}</style>')


def render(scenes, path, scale=6.0):
    """scene 여러 개를 가로로 나란히 그려 SVG 파일 하나로 저장."""
    parts, x, hmax = [], 0.0, 0.0
    for sc in scenes:
        svg, w, h = _scene_svg(sc, scale, x, 0)
        parts.append(svg)
        x += w
        hmax = max(hmax, h)
    body = "\n".join(parts)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{x:.0f}" height="{hmax:.0f}" '
           f'viewBox="0 0 {x:.0f} {hmax:.0f}">{_STYLE}<rect width="100%" height="100%" fill="#fff"/>\n{body}\n</svg>')
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    return path


if __name__ == "__main__":  # 자가 점검: 상자 → 보이는 면 3개, 둥근 사각 기둥 → 윗면 + 보이는 옆면들
    sc = Scene()
    sc.box(0, 0, 0, 10, 10, 10)
    assert len(sc.faces) == 3, len(sc.faces)
    sc2 = Scene()
    sc2.prism(rrect(0, 0, 10, 10, 2), "z", 0, 5)
    assert 3 < len(sc2.faces) < len(rrect(0, 0, 10, 10, 2)) + 2, len(sc2.faces)
    print("iso_svg self-check ok")
