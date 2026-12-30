"""Regional colour and sand masks for the Australian terrain bake.

These are soft, hand-drawn game-scale zones, not a reconstruction of rainfall
in 1400. Land clipping, elevation and the larger lake outlines belong to the
caller. Source guides for vegetation, extent and longitudinal ridge trends:

* DCCEEW, IBRA 7: https://www.dcceew.gov.au/environment/land/nrs/science/ibra
* BOM climate maps: https://www.bom.gov.au/climate/maps/averages/climate-classification/
* P. Hesse: https://serc.carleton.edu/vignettes/collection/35438.html
* K. Fitzsimmons: https://serc.carleton.edu/vignettes/collection/35389.html
* NASA: https://science.nasa.gov/earth/earth-observatory/great-sandy-desert-australia-80850/
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# Positive degrees south internally. Generate on a fixed geodetic lattice to
# keep the sample independent of the bake's projection, chunk size and order.
_WEST, _NORTH = 110, 8
_PPD = 32
_SIZE = 47 * _PPD, 38 * _PPD


def _mix(a, b, weight):
    return a + (b - a) * weight


def _sample(field, x, y):
    """Bilinear interpolation in lattice coordinates, including outer pixels."""
    x = x.clip(0, field.shape[1] - 1)
    y = y.clip(0, field.shape[0] - 1)
    i = np.minimum(x.astype(np.int32), field.shape[1] - 2)
    j = np.minimum(y.astype(np.int32), field.shape[0] - 2)
    fx, fy = x - i.astype(np.float32), y - j.astype(np.float32)
    return _mix(_mix(field[j, i], field[j, i+1], fx),
                _mix(field[j+1, i], field[j+1, i+1], fx), fy)


def _feather(radius, *regions):
    canvas = Image.new("L", _SIZE)
    draw = ImageDraw.Draw(canvas)
    for outline in regions:
        points = [((east - _WEST) * _PPD, (south - _NORTH) * _PPD)
                  for east, south in zip(outline[::2], outline[1::2])]
        draw.polygon(points, fill=255)
    blurred = canvas.filter(ImageFilter.GaussianBlur(radius * _PPD))
    return np.asarray(blurred, np.float32) / 255


@lru_cache(maxsize=1)
def _biomes():
    dry = np.full(_SIZE[::-1], .40, np.float32)

    def paint(value, radius, *regions):
        dry[:] += (value - dry) * _feather(radius, *regions)

    # Tropical savanna, Gulf plains and the Brigalow Belt grade into the
    # inland grasslands. The west coast stays dry almost to Geraldton.
    paint(.58, .77, (
        111,15, 123,16, 126,14.7, 131,14, 136,14.8, 139,16, 142,12.5,
        143,13.4, 144,17.2, 146,19.5, 149.4,21.8, 150.7,25, 150.1,29,
        148.2,33.2, 145.4,35.9, 141,36.1, 139,34.3, 135,34.1, 131,33.2,
        123.6,33, 118,31.7, 113,29, 111,27))
    paint(.73, .85, (
        111,18.3, 121,18.2, 125,17.8, 131,17, 137,18.1, 141.5,19,
        144.3,21.8, 146.4,25.3, 147.8,29.3, 145,33.6, 141.4,34.6,
        137.4,32.7, 132,32.4, 125.8,32.8, 119.5,30.5, 111,27.6))
    paint(.84, .64, (
        111,21.3, 116.8,20.2, 120.5,21, 124.3,19.1, 131,19.6, 134,21,
        136.6,21.9, 139.4,20.9, 142.1,22.7, 144.8,27.4, 144.1,31.7,
        142.6,32.9, 139.7,31.5, 135,31.8, 128,30.1, 124.2,30.6,
        120,28.9, 117,26.8, 112.3,25.5))

    # Pilbara ironstone, Barkly grasslands, Gibson gravel and the stony
    # uplands west and east of Kati Thanda. High aridity need not imply sand.
    paint(.73, .29, (115.2,22, 118,21.3, 120.7,22.2, 119.8,23.5,
                      117.5,23.2, 115.9,22.8))
    paint(.67, .42, (132,17.6, 135,16.9, 138.9,18.6, 139.6,20.6,
                      138,21.5, 135.6,20.4, 133.6,20.5))
    paint(.92, .37, (122.8,23.9, 126.2,22.8, 128.5,23.5, 129,25,
                      127.5,26.3, 125.2,25.7, 122.8,25.8))
    paint(.965, .56, (
        132.4,26.7, 135.1,25.7, 137,25.1, 139.8,24.5, 141.8,25.5,
        141.3,27.8, 140.4,29.6, 138.2,29.9, 137,31.4, 135.4,30.5,
        134.2,29.1, 132,28.6))
    # Nullarbor limestone and the treeless coastal plain.
    paint(.79, .29, (123.2,30.7, 125.1,29.9, 128.4,29.8, 131.4,30,
                      133.7,31.6, 132.2,32.7, 127.6,33, 124.4,32.3))

    # Cooler ranges interrupt the central desert, with a second break for
    # the Flinders and Mount Lofty ranges between Torrens and Frome.
    paint(.64, .19,
          (130.5,23.1, 132.1,23.4, 133.7,23.6, 135.3,23, 135.9,23.4,
           133.9,24, 132.4,24.1, 130.4,23.5),
          (126.6,25.8, 128.4,25.2, 129.5,25.9, 131.6,25.9, 132.8,26.4,
           130.3,26.5, 128.8,26.2, 127.6,26.7))
    paint(.52, .21, (139.3,29.9, 139.75,30.1, 139.2,31.4, 138.6,32.6,
                      139.3,34.7, 138.5,35.5, 138.1,33, 138.25,31.7))

    # Kimberley plateau, Top End and the Gulf-facing side of Cape York.
    paint(.36, .44, (122.8,15.2, 126,12.5, 130.5,11, 138.1,10.4,
                      137,13.7, 133.3,14.5, 130.4,13.8, 128,15.4, 125.5,16.8))
    paint(.28, .34, (140,10, 142.6,9.3, 144.3,13.9, 143.5,16.9, 141.8,14.6))
    # Queensland wet tropics, the drier Burdekin gap and the coastal ranges.
    paint(.24, .38, (144,14.3, 146.2,15.5, 149,19.5, 152.9,22.7,
                      155,26.8, 154,30.5, 151.7,34.9, 150.3,36.7, 148,35.4,
                      149.6,33.9, 150.5,31.7, 151.1,28, 150.4,25.4, 149,22.3,
                      146.8,20.5, 145.1,19.1, 144.9,16.5))
    paint(.065, .18,
          (145.1,15.1, 146.3,15.8, 146.7,18.8, 146,19, 145.1,17.45),
          (148.6,20.1, 149.6,20.2, 149.3,21.9, 148.35,21.2),
          (152.5,26.4, 153.5,26.6, 153.8,29.3, 152.4,31.9, 151.6,31.5,
           152.7,29.3, 152.1,28.1))
    # Southeast forests and alpine catchments, including the Otways.
    paint(.18, .34, (149.6,33.3, 151.6,34, 150.2,38.9, 145.7,39.4,
                      141.2,38.9, 141.6,37.1, 144.5,37, 147.7,36, 148,35))
    paint(.085, .2,
          (145.1,37.5, 146.8,36.9, 148.3,35.6, 149,36.9, 147.2,37.8, 146,38),
          (143.4,38.4, 144.2,38.6, 143.7,39.3, 142.6,38.6))
    # Southwest kwongan, wetter jarrah/karri country, southern woodlands.
    paint(.37, .44, (113,28.5, 115.8,29, 118.1,31.7, 122.7,32.6,
                      124.7,33.6, 119,36.3, 113,35.7))
    paint(.15, .29, (114.7,31.2, 116.25,31.5, 116.7,33.4, 118.6,34.9,
                      117.4,35.6, 114,34.8))
    paint(.075, .18, (114.8,33.9, 116.1,34, 117.6,35, 115.7,35.2))
    # Tasmania's west coast catches the westerlies. Midlands rain shadow.
    paint(.20, .32, (142.6,40, 149.3,39.8, 149.6,44.7, 142.8,44.5))
    paint(.045, .28, (143.5,40.5, 145.6,40.4, 146.8,42, 146.9,43.9,
                       143.3,43.8))
    paint(.37, .19, (146.8,41.2, 147.6,41.5, 147.9,42.4, 147.5,43.2,
                      147,42.6, 146.7,41.7))

    dunes = np.zeros_like(dry)
    south, east = np.ogrid[:_SIZE[1], :_SIZE[0]]
    south = _NORTH + south.astype(np.float32) / _PPD
    east = _WEST + east.astype(np.float32) / _PPD

    # Two distinct rotations in the western and central dunefields. The axes
    # use half turns clockwise from east, preserving 0.25 = NW to SE.
    angle = _mix(.065, .90, ((south - 23.8) / 2.8).clip(0, 1))
    angle = _mix(angle, .38 + .043 * (south - 25), ((east - 131) / 4).clip(0, 1))
    angle = angle.clip(.02, .975)

    def field(strength, aridity, axis, radius, outline):
        edge = _feather(radius, outline)
        np.maximum(dunes, edge * strength, out=dunes)
        dry[:] += (aridity - dry) * edge
        angle[:] += (axis - angle) * edge

    # Great Sandy, Little Sandy, patchier Tanami and western sandplains.
    field(.94, .945, .044 + .011 * (east - 121), .27, (
        120.7,19.9, 122,18.9, 124,18.6, 126.5,19.8, 128.5,20.1, 129.4,21.2,
        130.5,21.85, 129.2,22.7, 127.4,22.3, 126.2,23.4, 124.9,22.9,
        123.8,23.4, 122.5,21.8, 121.3,21.5))
    field(.71, .90, .084 + .026 * (south - 22), .21, (
        120.2,22.6, 121.9,22.1, 123,22.9, 123.8,24.9, 121.1,24.5, 120.3,23.9))
    field(.46, .825, .18 + .018 * (east - 130), .32, (
        127.5,18.8, 129,18.3, 131,19.1, 132.9,20.6, 132.5,22.3, 130.3,22.2,
        129.1,20.3, 127.5,20.2))
    field(.38, .82, .93, .26, (
        113.1,24.4, 114.2,23.1, 115.4,24.1, 116.2,25.7, 115.3,26.9, 113.5,26))
    # Great Victoria, bounded by the ranges and the karst plain.
    field(.87, .934, .932 - .014 * (east - 124), .30, (
        122.6,27.9, 123.7,26.4, 126.4,26.1, 126.6,27, 128.9,26.4,
        130.9,26.9, 132.2,26.5, 133.6,27.2, 134.1,28.5, 132.1,29.3,
        131.1,30.1, 129,29.5, 126.8,30, 124.9,29.2, 123.7,29.3))
    # Central sand plains west of the Finke. Simpson ridges turn from
    # oblique in the northwest towards nearly meridional at the Eyre basin.
    field(.52, .865, .16 + .026 * (east - 130), .23, (
        128.7,23.2, 130,22.5, 131,22.8, 130.1,24.1, 132.8,24.4,
        133.8,25.4, 132,25.8, 130.7,24.9, 128.9,24.9))
    field(1., .975, .32 + .020 * (east - 135) + .019 * (south - 24), .21, (
        134.1,24.1, 135.6,23.4, 137,22.75, 138.6,23.5, 138.9,24.6,
        139.5,25.6, 138.9,26.6, 137.9,27.3, 136.7,26.9, 135.9,25.8,
        135.2,25.9, 134.6,24.7))
    # Tirari, Strzelecki and the smaller vegetated Mallee dunefield.
    field(.82, .965, .48, .13, (
        137.5,27.2, 138.3,26.7, 139.1,27.3, 139.1,28.5, 138.3,29.2, 137.6,28.7))
    field(.85, .92, .52 + .025 * (south - 28), .20, (
        139.8,27.9, 141.6,27.1, 142.45,28.2, 141.45,29.1, 140.75,30.4,
        140.1,30.3, 139.1,28.8))
    field(.33, .63, .93, .27, (
        139.35,34.4, 141.2,33.8, 143.6,34.6, 142.8,35.7, 141.4,36.4, 139.6,35.8))

    # Warp the soft boundaries, never the lake coordinates. Different scales
    # break up long edges without assigning a random biome to each pixel.
    rng = np.random.default_rng(1400)

    def noise(scale):
        shape = tuple(round(n / (_PPD * scale)) for n in _SIZE[::-1])
        values = rng.uniform(-1, 1, shape).astype(np.float32)
        return np.asarray(Image.fromarray(values).resize(_SIZE, Image.Resampling.BICUBIC))

    def displacement():
        return .19 * noise(.67) + .078 * noise(.21) + .028 * noise(.073)

    x = (east - _WEST + displacement()) * _PPD
    y = (south - _NORTH + displacement()) * _PPD
    mottling = noise(.33) + .57 * noise(.092)
    dry = _sample(dry, x, y) + .047 * mottling + .023 * noise(.049)
    dunes = _sample(dunes, x, y) * (.91 + .21 * mottling + .12 * noise(.16))
    angle = _sample(angle, x, y) + .018 * noise(1.2) + .008 * noise(.35)
    return tuple(layer.clip(0, 1) for layer in (dry, dunes, angle))


@lru_cache(maxsize=1)
def _salt():
    # 100 pixels per degree, NW corner (112 E, 19 S).
    canvas = Image.new("L", (3501, 1801))
    draw = ImageDraw.Draw(canvas)
    for lon, south, *rings in _PLAYAS:
        for index, ring in enumerate(rings):
            points = np.fromstring(ring, dtype=np.int32, sep=" ").reshape(-1, 2)
            points += (lon - 11200, south - 1900)
            draw.polygon(points.ravel().tolist(), fill=0 if index else 255)
    return np.asarray(canvas.filter(ImageFilter.GaussianBlur(.7)), np.float32) / 255


def sample(lon, lat):
    """Return aridity, dune cover, axial direction and minor salt pans in [0,1].

    Input arrays are longitude east and signed latitude in degrees. Direction
    is in half turns clockwise from east. Values outside land are immaterial.
    """
    east = np.asarray(lon, np.float32)
    south = -np.asarray(lat, np.float32)
    x, y = (east - _WEST) * _PPD, (south - _NORTH) * _PPD
    dry, dunes, axis = (_sample(layer, x, y) for layer in _biomes())
    pans = _sample(_salt(), (east - 112) * 100, (south - 19) * 100)
    return dry, dunes * (1 - pans), axis, pans


# Public-domain Natural Earth v5.0.0, 1:10m Lakes + Reservoirs, Australia
# supplement only (ne_10m_lakes_australia, featurecla = Alkaline Lake).
# https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-lakes/
# 68 outlines simplified at 0.009 degrees. Each ring stores successive pairs
# of east/south offsets from the given NW corner. Units are hundredths of a degree.
_PLAYAS = (
    (11574, 2957,  # Yarra Yarra Lake
     '7 11 11 15 11 20 9 22 2 16 0 8 2 0 4 1 4 7',
    ),
    (12432, 2130,  # Percival Lakes
     '55 7 53 7 44 5 43 8 35 10 32 12 24 16 9 19 0 18 18 14 32 8 33 5 '
     '41 5 46 1 53 3 55 5 68 6 71 5 72 7 64 8',
    ),
    (11951, 3301,  # Lake King
     '10 7 12 9 11 18 6 23 6 18 8 15 8 12 3 9 3 7 0 3 2 0',
    ),
    (12065, 3286,  # Lake Tay
     '6 13 13 9 10 6 13 5 12 4 21 0 20 7 13 12 11 16 5 18 1 16 3 13',
    ),
    (12251, 3017,  # Lake Rebecca
     '20 9 29 8 39 18 43 19 43 21 47 22 48 25 46 26 43 25 41 22 35 18 32 13 '
     '29 12 29 11 12 12 8 10 2 10 0 9 4 6 2 2 3 0 6 3 20 7',
    ),
    (12113, 2992,  # Lake Goonarrie
     '10 9 11 11 8 15 5 16 1 6 2 3 0 2 3 1 10 1 12 2 10 4',
    ),
    (12281, 2947,  # Lake Minigwal
     '35 6 37 3 39 2 38 7 41 8 45 11 52 13 60 20 57 20 53 18 45 17 39 17 '
     '34 9 26 9 26 11 24 13 24 8 6 4 0 0 15 3 23 0 31 6',
    ),
    (12653, 2903,  # Jubilee Lake
     '8 12 10 10 9 7 5 9 1 14 0 12 3 2 5 3 7 0 12 3 13 5 13 11 '
     '11 16',
    ),
    (12063, 2874,  # Lake Raeside
     '28 0 34 1 33 5 36 5 37 7 40 5 51 13 46 12 40 8 37 10 34 8 12 10 '
     '10 8 5 9 0 5 17 7 19 6 21 2',
    ),
    (12113, 2773,  # Lake Darlot
     '37 5 14 4 4 10 2 8 0 4 6 0 17 2 24 1 32 4 36 3 36 0 41 1 '
     '41 3 43 2 49 3 46 9 37 7',
    ),
    (11936, 2754,  # Lake Mason
     '49 4 22 5 17 11 15 17 5 21 5 22 3 22 2 24 0 23 3 19 6 19 7 17 '
     '12 16 15 8 20 3 26 3 28 0 39 1 40 2 48 2 50 3',
    ),
    (12291, 2522,  # Lake Burnside
     '11 4 12 7 9 14 12 13 16 9 20 12 19 15 12 16 11 25 7 27 6 25 8 20 '
     '4 17 6 11 4 11 3 13 1 12 1 3 1 2 5 0',
    ),
    (14193, 3325,  # Travellers Lake
     '6 0 9 2 13 6 12 9 9 11 5 10 0 4 1 1',
    ),
    (13813, 2803,  # Lake Mulapula
     '2 11 0 5 2 0 8 3 11 3 16 0 17 0 18 2 17 10 14 9 12 6 3 4 '
     '2 7 7 14 5 14',
    ),
    (13780, 2734,  # Lake Warrandirinna
     '17 15 9 8 4 8 1 7 0 4 2 1 3 0 8 6 15 9 23 10 24 14 21 15 '
     '20 19 22 22 29 23 29 27 26 23 22 25 20 24 19 23 19 18',
    ),
    (13768, 2605,  # Unnamed pan
     '15 30 16 34 7 32 0 9 2 10 9 26 9 23 6 10 5 0 8 10',
    ),
    (12880, 2111,  # Lake White
     '6 20 9 12 3 9 8 6 8 4 5 3 5 5 1 5 2 2 5 0 19 1 20 5 '
     '13 6 9 8 16 10 9 17 10 24 8 23',
    ),
    (11722, 3085,  # Cowcowing Lakes
     '1 15 9 13 11 9 18 6 21 1 23 2 20 10 22 12 15 13 10 20 6 21 0 18',
    ),
    (12371, 2214,  # Lake Auld
     '7 41 3 43 0 42 7 32 10 23 9 18 3 8 3 4 5 0 6 5 9 8 15 20 '
     '11 28 14 36 8 38',
    ),
    (11911, 3339,  # Lake Magenta
     '9 11 8 14 5 18 2 8 0 6 2 2 7 0 10 2 10 8',
    ),
    (12028, 3228,  # Unnamed pan
     '8 12 12 9 11 5 22 4 27 0 28 1 25 5 27 7 12 13 9 16 6 16 5 13 '
     '0 10 1 6 5 11',
    ),
    (11925, 3063,  # Lake Deborah East
     '27 11 23 17 24 19 20 23 20 29 24 32 18 34 14 29 17 25 18 18 21 18 20 15 '
     '22 14 21 7 19 5 15 5 12 8 7 9 0 5 3 4 6 0 11 2 14 0 24 4 '
     '24 8 28 8',
    ),
    (12202, 2981,  # Lake Rebecca
     '35 22 45 27 42 28 33 26 29 20 20 16 16 13 11 12 7 6 1 5 1 2 6 0 '
     '13 0 17 8',
    ),
    (12179, 2931,  # Lake Raeside
     '26 22 22 23 19 19 14 16 12 11 8 9 5 3 0 0 4 0 10 6 17 8 26 18 '
     '30 19 42 18 45 20 43 21 40 20 38 25 37 24 34 20 29 20',
    ),
    (12404, 2865,  # Lake Rason
     '46 13 50 16 48 19 39 16 38 12 30 6 17 3 13 4 6 12 2 12 0 10 1 9 '
     '5 8 11 4 14 1 28 2 31 1 32 3 37 4 43 9',
    ),
    (11905, 2835,  # Lake Noondie
     '49 13 55 11 55 5 60 2 63 3 73 4 86 0 86 4 83 7 70 5 65 7 60 7 '
     '57 15 52 22 43 23 42 28 35 27 28 31 21 30 23 38 25 42 21 44 16 44 18 39 '
     '13 33 13 31 11 29 4 25 1 27 0 26 3 21 18 26 29 22 38 22',
    ),
    (12155, 2797,  # Lake Irwin
     '20 12 24 16 32 18 32 20 37 21 42 28 41 29 32 26 26 22 21 15 12 8 0 3 '
     '6 1 16 1 15 6',
    ),
    (12413, 2794,  # Yeo Lake
     '13 3 30 0 33 2 37 7 41 8 42 11 40 12 36 10 30 11 28 9 32 8 31 7 '
     '26 5 23 6 24 8 22 9 19 8 19 6 0 7 4 3',
    ),
    (12027, 2671,  # Lake Way
     '28 21 28 22 23 22 9 12 3 10 0 5 0 2 3 0 6 1 8 0 12 5 13 7 '
     '17 8 23 14 24 18',
    ),
    (14297, 3364,  # Lake Mungo
     '10 18 6 11 6 6 1 3 0 2 2 0 7 1 15 11 13 17',
    ),
    (14369, 3312,  # Moornanyah Lake
     '19 6 15 3 15 6 14 7 9 4 7 4 9 13 6 17 5 18 3 15 4 13 1 12 '
     '1 9 9 0 10 2 15 1 24 4',
    ),
    (13666, 3268,  # Lake Gilles
     '25 0 26 3 26 5 11 17 5 28 1 31 1 27 4 25 2 21 4 20 4 12 6 11 '
     '11 14 14 10 14 4 16 2',
    ),
    (13718, 3142,  # Pernatty Lagoon
     '3 10 0 0 4 0 10 10 8 18 14 21 9 26 6 25 1 15',
    ),
    (13633, 3106,  # Lake Hart
     '10 11 10 14 7 17 2 15 2 11 0 7 3 1 5 0 14 3 11 8',
    ),
    (13760, 2686,  # Lake Umaroona
     '23 16 23 13 19 11 17 7 4 5 0 3 0 2 9 0 19 2 25 13 31 17 36 17 '
     '46 25 48 29 31 21 29 24 27 24',
    ),
    (13718, 2663,  # Lake Griselda
     '15 17 13 0 14 0 15 2 16 11 18 20 24 27 26 37 17 36 21 47 20 49 14 44 '
     '11 37 6 34 0 14 4 16 9 27 11 28 13 26 16 30 22 33 22 29',
    ),
    (13766, 2620,  # Unnamed pan
     '13 25 16 27 20 35 19 39 14 38 10 33 4 15 2 12 0 0 8 19',
    ),
    (12864, 2417,  # Lake Hopkins
     '18 2 20 0 25 1 23 4 23 9 19 11 13 10 7 12 0 7 5 7 8 2',
    ),
    (11665, 2910,  # Mongers Lake
     '33 30 26 32 24 29 18 29 17 35 11 36 6 40 6 45 10 46 10 57 14 61 15 70 '
     '18 74 15 78 17 79 16 83 15 83 13 82 13 75 11 76 10 75 11 69 8 59 5 56 '
     '6 54 6 47 0 40 1 35 3 35 6 37 15 33 20 27 30 29 41 26 45 18 55 12 '
     '57 3 60 0 64 2 64 4 59 8 52 18 46 19 42 27',
    ),
    (11817, 2681,  # Lake Annean
     '3 0 9 8 16 9 18 7 22 9 23 11 21 13 22 16 19 18 13 19 9 13 6 15 '
     '4 14 0 5 1 0',
    ),
    (12279, 2194,  # Lake Dora
     '27 15 27 18 29 22 27 24 30 28 30 31 25 30 25 26 20 22 19 17 13 16 9 10 '
     '2 9 0 4 4 3 8 5 10 4 12 0 16 3 13 6 14 6 21 8 27 6 31 7 '
     '32 11 27 11 24 13',
    ),
    (12175, 3237,  # Lake Dundas
     '13 28 13 30 11 33 8 35 3 34 0 31 1 27 1 20 5 9 2 7 2 6 4 2 '
     '6 0 6 7 10 7 13 5 15 7 13 17 17 24',
    ),
    (12194, 3110,  # Unnamed pan
     '14 6 17 8 17 6 29 3 29 1 33 0 35 3 40 2 51 3 46 7 40 7 39 9 '
     '34 11 31 11 29 13 14 13 4 10 2 12 1 11 1 6',
    ),
    (12184, 3056,  # Lake Yindarlgooda
     '7 28 5 29 2 21 0 21 0 19 2 17 3 15 11 12 11 5 13 2 15 3 14 7 '
     '21 9 22 9 19 3 20 0 23 1 29 5 44 6 38 11 36 8 35 8 34 12 31 17 '
     '27 15 19 17 13 17 10 27',
    ),
    (13097, 2914,  # Lake Dey-Dey
     '1 5 5 0 11 0 13 8 15 9 9 11 3 11 0 8',
    ),
    (12394, 2748,  # Lake Throssell
     '30 11 19 18 6 20 1 22 0 21 4 17 11 15 18 11 16 8 19 6 23 5 27 1 '
     '31 0 32 6',
    ),
    (14330, 3317,  # Mulurulu Lake
     '2 9 0 5 1 3 5 0 10 2 12 10 10 13 4 12 4 11',
    ),
    (14200, 3255,  # Lake Tandou
     '6 16 4 15 3 10 0 3 1 1 8 1 14 8 12 15 8 17',
    ),
    (14391, 3159,  # Poopelloe Lake
     '9 10 1 4 0 0 5 0 15 5 16 12',
    ),
    (13759, 2657,  # Peera Peera Poolanna Lake
     '29 24 24 17 23 17 19 18 14 16 11 19 8 18 0 4 0 0 7 2 11 7 14 9 '
     '26 12 33 25 37 24 41 26 42 23 38 8 38 7 40 8 45 24 46 25 49 24 53 33 '
     '53 47 51 46 49 32 47 27 46 27 44 30 41 30 41 35 36 28 33 28',
    ),
    (13970, 2475,  # Lake Machattie
     '0 5 5 1 10 1 16 2 18 0 18 5 10 12 6 12 1 11',
    ),
    (14583, 2151,  # Lake Buchanan
     '8 16 0 9 0 2 1 0 6 2 5 4 9 9 11 18',
    ),
    (13235, 2280,  # Lake Lewis
     '19 12 15 13 19 16 23 16 24 18 19 19 16 15 11 14 4 7 2 7 1 8 0 7 '
     '7 0 9 3 14 4 15 2 19 6 21 11',
    ),
    (11764, 2744,  # Lake Austin
     '6 21 7 18 1 8 0 3 1 0 4 1 4 6 9 5 12 8 16 9 26 15 32 15 '
     '34 17 40 21 44 21 48 23 52 23 55 28 61 29 64 33 64 38 63 39 55 36 49 35 '
     '44 28 38 31 33 36 30 31 35 25 31 24 30 20 28 21 26 20 20 24 17 24 8 24 '
     '5 22',
    ),
    (12032, 3239,  # Lake Hope
     '10 19 0 18 3 16 5 11 10 9 12 5 18 3 18 6 21 7 22 3 25 3 25 0 '
     '27 1 29 5 27 9 29 14 28 15 22 11 19 15 20 19 18 23 13 22 13 20',
    ),
    (12157, 3113,  # Lake Lefroy
     '8 10 11 9 12 5 25 0 29 1 32 8 37 11 34 13 25 12 18 18 13 20 13 22 '
     '18 26 19 29 15 37 7 37 10 35 10 31 13 30 5 26 3 27 4 35 1 37 0 33 '
     '2 27 1 21 6 16 6 11',
    ),
    (14277, 3524,  # Lake Tyrrell
     '9 21 4 20 2 17 2 8 0 6 2 3 8 0 9 4 7 7 13 15 12 19',
    ),
    (13533, 3193,  # Lake Acraman
     '10 17 6 19 0 10 0 6 3 1 15 1 20 5 21 9 19 15',
    ),
    (13654, 3164,  # Lake Macfarlane
     '9 42 13 43 17 41 17 39 8 36 7 33 10 29 15 28 10 23 7 19 5 9 3 9 '
     '1 6 0 0 4 3 7 4 8 5 7 8 14 14 14 22 21 29 23 29 25 26 31 29 '
     '24 41 21 44 20 48 17 48 19 51 18 52 16 53 14 52 13 48 20 45 11 44',
    ),
    (13534, 2879,  # Lake Cadibarrawirracanna
     '26 12 26 16 24 17 18 14 11 13 7 7 4 10 2 9 0 8 2 0 17 4 25 9',
    ),
    (13996, 2958,  # Lake Callabonna
     '17 41 18 32 16 23 11 22 7 23 0 15 1 7 0 4 3 4 4 0 17 0 20 2 '
     '18 6 19 10 18 16 23 20 24 25 20 30 22 42 16 47',
    ),
    (13890, 2884,  # Lake Gregory
     '8 1 16 2 19 9 22 9 28 16 23 16 19 19 14 20 10 18 5 10 1 12 1 10 '
     '4 5 7 4',
    ),
    (14569, 2226,  # Lake Galilee
     '3 13 4 9 12 6 19 1 23 1 25 0 27 1 29 1 29 3 24 6 13 10 24 18 '
     '12 20 6 17 1 17 0 16',
    ),
    (12850, 2129,  # Lake Wills
     '3 9 4 7 6 7 12 1 17 1 16 3 20 11 23 11 24 14 24 16 20 18 21 21 '
     '19 27 15 25 7 23 11 20 10 18 2 15 0 13 3 12',
    ),
    (12726, 2010,  # Lake Gregory
     '15 16 12 6 14 4 16 8 25 3 27 8 26 13 18 20 11 21 6 15 4 11 1 11 '
     '0 10 0 5 4 0 5 3 2 6 3 8 9 12 11 18 14 19',
    ),
    (11349, 2361,  # Lake Macleod
     '9 38 20 21 27 13 32 2 35 0 40 0 40 10 33 16 30 30 27 31 26 36 29 36 '
     '31 33 33 33 38 34 42 37 47 47 40 48 41 51 38 52 36 56 34 57 34 51 32 50 '
     '26 59 23 70 20 72 18 72 13 79 13 85 10 92 5 101 3 97 5 94 3 88 1 89 '
     '0 88 0 81 4 72 3 58 6 53 5 42',
    ),
    (13645, 3126,  # Island Lagoon
     '5 20 2 15 2 7 0 5 1 0 3 0 5 5 4 14 9 17 14 18 16 14 15 13 '
     '11 14 9 13 11 4 12 2 17 6 37 12 38 15 50 16 48 19 38 19 35 21 32 30 '
     '35 40 32 42 31 41 22 38 24 29 19 27 10 28 8 28 7 25 13 24 14 21 10 20',
    ),
    (13940, 2913,  # Lake Blanche
     '9 6 21 0 31 4 41 13 45 19 44 23 42 25 45 34 42 37 41 36 32 28 24 25 '
     '23 21 18 17 13 15 8 15 8 12 1 6 0 1 2 0 3 0 5 1 4 6 7 8',
    ),
)
