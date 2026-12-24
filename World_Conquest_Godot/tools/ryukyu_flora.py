"""Bake twelve original nadir-view trees with Pillow. No source artwork required.

Run python tools/ryukyu_flora.py from the project. Rows: palm, mangrove,
broadleaf. Leave the shadows facing southeast when instancing the sprites.
"""
from cmath import exp
from math import cos, sin, tau, pi
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter


N, SS = 128, 4
TARGET = Path(__file__).resolve().parents[1] / "Assets/terrain/ryukyu_sources/flora.png"


def tint(rgb, gain=1., warm=0.):
    return tuple(max(0, min(255, round(v * gain + c * warm)))
                 for v, c in zip(rgb, (1., .64, .19)))


def unit(angle):
    return exp(1j * angle)


def xy(p):
    return (round((60 + p.real) * SS), round((60 + p.imag) * SS))


class Crown:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.u = self.rng.uniform
        self.image = Image.new("RGBA", (N * SS,) * 2)
        self.pen = ImageDraw.Draw(self.image)

    def poly(self, pts, ink):
        self.pen.polygon([xy(p) for p in pts], ink)

    def line(self, pts, ink, width):
        self.pen.line([xy(p) for p in pts], ink, max(1, round(SS * width)), joint="curve")

    def twig(self, p, q, width, bark):
        # A tapered fork with a fine, sunlit edge.
        n = 1j * (q - p) / abs(q - p)
        bend = n * self.u(-.12, .12) * abs(p - q)
        m = p + (q - p) * .59 + bend
        self.line([p, m, q], (31, 32, 19), width + .9)
        self.line([p, m], bark, width)
        self.line([m, q], bark, width * .7)
        self.line([p - .6j, m - .6j, q], tint(bark, 1.22, 18), width * .28)

    def frond(self, a, r, bend, rgb, fan):
        d = unit(a)
        def axis(t):
            return d * r * (t + 1j * bend * t * t)

        # Alternate long sunlit leaflets and cool underfolds on the curved rib.
        stalk = [axis(i / 16) for i in range(17)]
        self.line(stalk, (30, 48, 16), 2.2)
        for side in (-1, 1):
            lit = 1.11 if side * (d.real - d.imag) < 0 else .69
            n = self.rng.randint(10, 14)
            for i in range(n):
                t = (i + self.u(.1, .6)) / n
                if fan:
                    p = axis(.26)
                    v = d * unit(side * (.05 + .53 * t)) * r * (.77 - .11 * t) * self.u(.82, 1.)
                    width = .057 * r
                else:
                    p = axis(.08 + t * .87)
                    spread = sin(pi * (.05 + .93 * t)) ** .63
                    v = d * (1 + 2j * t * bend) * r * complex(.17 - .13 * t, side * .208 * spread)
                    width = .052 * r * (.93 - .40 * t)
                v *= self.u(.91, 1.09)
                q = p + v
                m = p + .48 * v - d * r * .035
                w = 1j * v * width / abs(v)
                col = tint(rgb, lit * self.u(.78, 1.19))
                self.poly([p - w * .67, m - w, q, m + w, p + w * .67], tint(col, .69))
                self.poly([p, m - w * .83, q, m + w * .15], col)
                self.line([p, m, q], tint(col, 1.12, 12), .56)
        self.line(stalk, tint(rgb, .92, 24), 1.3)
        self.line(stalk[1:12], tint(rgb, 1.19, 34), .65)

    def palm(self, variant):
        base = [(88, 132, 41), (73, 132, 58), (102, 138, 44), (61, 119, 52)][variant]
        start = self.u(0, tau)
        for level, count in enumerate([(9, 6), (7, 5), (10, 5), (8, 6)][variant]):
            angles = [start + (i + level * .53 + self.u(-.16, .16)) * tau / count for i in range(count)]
            for a in sorted(angles, key=lambda a: cos(a) + sin(a), reverse=True):
                r = self.u(40, 50) if not level else self.u(24, 37)
                sun = .82 + level * .31 - .13 * (cos(a) + sin(a))
                self.frond(a, r, self.u(-.28, .26), tint(base, sun, 9 * level),
                           variant % 2 and (level or self.u(0, 1) < .83))
        for i in range(4):
            v = unit(i * tau / 4 + start) * self.u(7, 13)
            self.poly([0j, (.34 + .14j) * v, v, (.31 - .16j) * v], tint(base, 1.18, 30))
            self.line([0j, .7 * v], (216, 205, 92), .85)

    def leaves(self, p, r, base):
        # Each lobe is a spray of little leaves around a shaded cushion.
        # Light falls from the northwest even on the smallest secondary tufts.
        self.poly([p + unit(i * tau / 12) * r * self.u(.65, 1.) for i in range(12)],
                  tint(base, .5))
        for i in range(46):
            a = self.u(0, tau)
            d = unit(a) * (1. - i / 55) ** .68
            c = p + r * d
            s = (1. - abs(d) * .43 - .29 * (d.real + d.imag)) * self.u(.73, 1.42)
            v = unit(a + self.u(-1., 1.)) * r * self.u(.17, .42)
            w = v * .48j
            self.poly([c - v, c - w, c + v, c + w], tint(base, s))
            self.poly([c - v, c - w, c + v], tint(base, s * 1.16, self.u(-3, 10)))

    def bloom(self, p, coral):
        for _ in range(self.rng.randint(8, 16)):
            c = p + unit(self.u(0, tau)) * self.u(0, 5.2)
            v = unit(self.u(0, tau)) * self.u(1.05, 2.45)
            self.poly([c - v, c + .86j * v, c + v, c - .7j * v], tint(coral, self.u(.76, 1.21)))
            self.line([c, c + v], (255, 166, 54), .95)

    def broadleaf(self, variant, mangrove):
        greens = [(48, 103, 56), (60, 110, 53), (55, 102, 49), (67, 115, 58)] if mangrove else [
            (91, 129, 44), (80, 137, 54), (95, 125, 44), (78, 119, 47)]
        base = greens[variant]
        angle = self.u(0, tau)
        if mangrove:
            for i in range(13):
                d = unit(angle + tau * (i + self.u(-.48, .48)) / 13)
                b = d * self.u(22, 32)
                q = d * self.u(34, 49) * complex(1, self.u(-.18, .18))
                bark = tint((105, 85, 49), self.u(.61, 1.1))
                self.twig(0j, b, 5., bark)
                self.twig(b, q, 2.3, bark)
                for side in [-1, 1]:
                    if self.u(0, 1) < .20: continue
                    tip = q * complex(self.u(.85, 1.08), self.u(.06, .23) * side)
                    self.twig(b + (q - b) * self.u(.27, .73), tip, 1.15, bark)
        centers = []
        for ring, count in enumerate((self.rng.randint(6, 8), 4, 1)):
            for i in range(count):
                a = angle + (i + ring * .41 + self.u(-.2, .2)) * tau / count
                r = [self.u(24, 32), self.u(10, 19), self.u(0, 6)][ring]
                p = unit(a) * r * (.96 if mangrove else 1.)
                size = self.u(.78, 1.03) * (14 if mangrove else 15)
                centers.append((ring, p, size))
                self.twig(0j, p, 4., (94, 77, 41))
        for ring, p, radius in sorted(centers, key=lambda x: x[0] * 38 - x[1].real - x[1].imag):
            brightness = .85 + ring * .17 - .0066 * (p.real + p.imag)
            color = tint(base, brightness * self.u(.86, 1.11))
            self.leaves(p, radius, tint(color, .76))
            for i in range(6):
                v = unit((i + self.u(-.3, .3)) * tau / 6) * self.u(.42, .78)
                c = p + radius * v
                self.leaves(c, radius * self.u(.43, .69), tint(color, 1 - .25 * (v.real + v.imag)))
            self.leaves(p - radius * .15j, radius * .48, tint(color, 1.22, 6))
            if not mangrove and self.u(0, 1) < [0., .18, .51, .87][variant]:
                self.bloom(p - radius * .28j, (221, 78 if variant == 2 else 53, 21))

    def finish(self):
        # Combine a soft cast shadow with the darker contact shadow.
        tree = self.image.resize((N, N), Image.Resampling.LANCZOS)
        result = Image.new("RGBA", tree.size)
        for dx, dy, blur, strength in [(5, 6, 3.2, .43), (1, 2, 1.6, .35)]:
            shadow = Image.new("RGBA", tree.size, (14, 24, 16))
            shade = tree.getchannel("A").filter(ImageFilter.GaussianBlur(blur))
            shadow.putalpha(shade.point(lambda v: v * strength))
            result.alpha_composite(shadow, (dx, dy))
        result.alpha_composite(tree)
        return result


def bake():
    atlas = Image.new("RGBA", (N * 4, N * 3))
    for row in range(3):
        for column in range(4):
            crown = Crown(17227 + row * 4 + column)
            if row == 0:
                crown.palm(column)
            else:
                crown.broadleaf(column, row == 1)
            atlas.paste(crown.finish(), (N * column, N * row))
    atlas.save(TARGET, optimize=True)


if __name__ == "__main__":
    bake()
