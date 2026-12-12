// Offline relief preparation for Japan. See JAPAN.md for the two baking steps.
// All procedural coordinates are global: adjacent tiles share the same gutters.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <omp.h>
#include <vector>
using namespace std;
struct P {
  float x, y;
  P operator+(P b) const { return {x + b.x, y + b.y}; }
  P operator-(P b) const { return {x - b.x, y - b.y}; }
  P operator*(float f) const { return {x * f, y * f}; }
  float len() const { return sqrtf(x * x + y * y); }
};
struct V {
  float x, y, z, w;
};
float mix(float a, float b, float t) { return a + (b - a) * t; }
float smooth(float l, float h, float x) {
  float t = clamp((x - l) / (h - l), 0.f, 1.f);
  return t * t * (3 - 2 * t);
}
float stone_hash(int x, int y) {
  uint32_t a = x * 0x85ebca6bu + y * 0xc2b2ae35u + 0x9e3779b9u;
  a ^= a >> 16;
  a *= 0x7feb352du;
  a ^= a >> 15;
  a *= 0x846ca68bu;
  a ^= a >> 16;
  return (a >> 8) * (1.f / 8388608.f) - 1.f;
}
float noise(P p) {
  int i = int(floorf(p.x)), j = int(floorf(p.y));
  float a = p.x - i, b = p.y - j;
  a = a * a * (3 - 2 * a);
  b = b * b * (3 - 2 * b);
  return mix(mix(stone_hash(i, j), stone_hash(i + 1, j), a),
             mix(stone_hash(i, j + 1), stone_hash(i + 1, j + 1), a), b);
}
P rot(P p) {
  return {p.x * .76484f + p.y * .64422f, p.y * .76484f - p.x * .64422f};
}
P warp(P p) { return {noise(p), noise(rot(p) + P{154, 89})}; }
static constexpr int nx = 4096, ny = 3277;
static int16_t dem[ny][nx];
float cub(float a, float b, float c, float d, float t) {
  return b + .5f * t *
                 (c - a +
                  t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)));
}
float height(P p) {
  float i = clamp(p.x * (nx / 3000.f) - .5f, 1.f, nx - 2.001f);
  float j = clamp(p.y * (ny / 2400.f) - .5f, 1.f, ny - 2.001f);
  int x = int(i), y = int(j);
  float s[4];
  for (int k = 0; k < 4; k++) {
    auto t = &dem[y - 1 + k][x];
    s[k] = cub(t[-1], t[0], t[1], t[2], i - x);
  }
  return cub(s[0], s[1], s[2], s[3], j - y);
}
static const P fuji = {1724.0f, 1555.91f};
V surface(P p) {
  P pos = {p.x, p.y * 1.22f};
  P n = pos + warp(pos * .27f) * .51f + warp(rot(pos) * .89f) * .157f;
  P bend = warp(n * .72f) * .245f + warp(rot(n) * 2.1f) * .075f +
           warp(n * 5.7f) * .031f + warp(rot(n) * 13.f) * .009f;
  float z = height(p + bend);
  // Angular arêtes and incised gullies, stretched down the actual DEM slope.
  P cross = {height(p + P{.59f, 0}) - height(p - P{.59f, 0}),
             .82f * (height(p + P{0, .59f}) - height(p - P{0, .59f}))};
  cross =
      cross * (1.f / sqrtf(cross.x * cross.x + cross.y * cross.y + 68500.f));
  P fold = n + warp(rot(n) * 1.7f) * .059f;
  P st = rot(fold) * .42f;
  P erosion = rot(cross) * .88f;
  float ridges = 0.f, amp = 163.f, cut = 0;
  for (int k = 0; k < 6; k++) {
    float u = noise(st) * .42f + noise(st - erosion) * .32f +
              noise(st + erosion) * .26f;
    float tooth = .35f - abs(u) * 1.66f;
    erosion = rot(erosion);
    ridges += amp * tooth;
    cut += tooth * (k == 0 ? .56f : .23f);
    st = rot(st) * 2.19f + P{12.95f, 37.14f};
    amp *= .505f;
  }
  float rock = noise(pos * 1.27f) * .48f + noise(rot(pos) * 3.79f) * .27f +
               noise(pos * 8.21f) * .18f + noise(rot(pos) * 20.11f) * .1f;
  float rim = 0;
  if ((p - fuji).len() < 16.f) {
    P v = p - fuji;
    v.y *= 1.24f;
    float r = v.len();
    P u = v * (1.f / max(r, .0001f));
    float a = atan2f(v.y, v.x);
    float radius = 1.04f + .122f * sinf(3 * a + .76f) +
                   .085f * sinf(5 * a + .23f) + .062f * noise(u * 6) +
                   .036f * noise(u * 16);
    float q = r / radius;
    float local = smooth(16.f, 7.2f, r);
    P dir = u + warp(v * .41f) * .086f + warp(v * 1.37f) * .026f +
            warp(v * 4.2f) * .009f;
    float ravine = .55f * noise(dir * 10.f + P{12, .33f * r}) +
                   .32f * noise(rot(dir) * 23.f + P{-.15f * r, 55}) +
                   .19f * noise(dir * 51.f + P{r * .5f, 37}) +
                   .08f * noise(rot(dir) * 123.f);
    float gully =
        1.f - smooth(.008f, .32f, abs(noise(dir * 12.f + P{111, .45f * r})));
    float shaft = (ravine * .67f + gully * .44f - .15f) * smooth(.86f, 2.4f, q);
    float fan = cosf(a * 4 + .67f) * .4f + cosf(a * 7 - .56f) * .18f +
                noise(dir * 6.7f) * .84f;
    float apron =
        noise(dir * 3.1f + P{12, 45}) + noise(dir * 1.1f + P{54, 2}) * .41f;
    float cone = 4160.f * expf(-.101f * r) - 125 * shaft + fan * 151 +
                 rock * 33 + apron * 215 * smooth(.98f, 5.1f, r);
    cone = mix(cone, height(p + bend * .6f), smooth(1.6f, 12.5f, r) * .58f);
    float wall = 3380 + 195 * smooth(.29f, .87f, q) +
                 175 * smooth(.71f, 1.04f, q) + rock * 105 +
                 noise(u * 9) * 62 * smooth(.42f, 1.f, q);
    cone = mix(wall, cone, smooth(.97f, 1.24f, q)) +
           74.f * expf(-135 * (q - 1.04f) * (q - 1.04f));
    z = mix(z, cone, local);
    cut = mix(cut, shaft + fan * .32f + apron * .59f, local);
    rim = 1 - smooth(.82f, 1.17f, q);
    ridges *= 1 - .38f * local;
  }
  return {z + ridges, cut, rock, rim};
}

// Dilate peaks by a height-dependent radius, feathering at the foothills.
// Every summit >= 1,650 m is fully represented, including isolated volcanoes.
constexpr int map_w = 3000, map_h = 2400;
static float mask[map_h + 1][map_w + 1];
void find_ranges() {
  for (int j = 0; j < ny; j++)
    for (int i = 0; i < nx; i++) {
      int h = dem[j][i];
      if (h <= 1420)
        continue;
      float cx = (i + .5f) * map_w / nx, cy = (j + .5f) * map_h / ny;
      float radius = clamp((h - 1400) * .021f, 2.f, 24.f);
      float strength = smooth(1420, 1650, float(h));
      for (int y = max(0, int(cy - radius)); y <= min(map_h, int(cy + radius));
           y++)
        for (int x = max(0, int(cx - radius));
             x <= min(map_w, int(cx + radius)); x++) {
          float d2 = (x - cx) * (x - cx) + (y - cy) * (y - cy);
          mask[y][x] = max(
              mask[y][x], strength * smooth(1.f, .24f, d2 / (radius * radius)));
        }
    }
}
float weight(P p) {
  int x = int(p.x), y = int(p.y);
  if (x < 0 || y < 0 || x >= map_w || y >= map_h)
    return 0;
  return mix(mix(mask[y][x], mask[y][x + 1], p.x - x),
             mix(mask[y + 1][x], mask[y + 1][x + 1], p.x - x), p.y - y);
}
constexpr int pixels = 24, units = 16, pad = 8, side = units * pixels + 2 * pad;
constexpr int block = 3, margin = 12 * pixels + pad,
              W = pixels * units * block + 2 * margin;
constexpr float step = 1.f / pixels;
static bool relevant(int x0, int y0, int length) {
  for (int y = max(0, y0 - 1); y <= min(map_h, y0 + length + 1); y++)
    for (int x = max(0, x0 - 1); x <= min(map_w, x0 + length + 1); x++)
      if (mask[y][x] > .001f)
        return true;
  return false;
}
static P point(int x, int y) {
  return {(x + .5f) / pixels, (y + .5f) / pixels};
}
// Per-pixel horizon occlusion and soft northwest lighting. The twelve-unit
// border includes the full shadow ray, independent of how tiles are grouped.
V light_pixel(const vector<V> &surface_map, int index) {
  float z = surface_map[index].x;
  auto h = [&](int i, int j) { return surface_map[index + j * W + i].x; };
  auto normal = [&](int d) {
    return P{h(d, 0) - h(-d, 0), (h(0, d) - h(0, -d)) * .82f} *
           (1 / (2 * d * step));
  };
  P slope = normal(1) * .49f + normal(2) * .25f + normal(5) * .18f +
            normal(11) * .08f;
  float ao = 0, light = 0;
  for (int j = 0; j < 8; j++) {
    float dx = cosf(j * .785398f), dy = sinf(j * .785398f);
    float horiz = 0;
    for (int d : {2, 6, 13, 28, 58, 109}) {
      float rise =
          h(int(roundf(dx * d)), int(roundf(dy * d * .82f))) - z - 1.7f;
      horiz = max(horiz, rise / (d * step));
    }
    ao += min(1.f, horiz / 550.f) / 8.f;
  }
  for (int j = -1; j <= 1; j++) {
    float dx = -.63f + j * .094f, dy = -.64f - j * .065f, oc = 0;
    for (int d = 2; d < 345; d += max(2, d / 7)) {
      float rise = h(int(roundf(dx * d)), int(roundf(dy * d))) - z - 4.f;
      oc = max(oc, rise / (step * d));
    }
    light += smooth(190, 440, oc) / 3.f;
  }
  return {slope.x, slope.y, ao, light};
}
int main(int argc, char **argv) {
  if (argc != 3)
    return 1;
  FILE *src = fopen(argv[1], "rb");
  if (!src || fread(dem, 2, nx * ny, src) != nx * ny)
    return 2;
  fclose(src);
  if (height(fuji) < 3200 || height(fuji) > 3900)
    return 3;
  FILE *out = fopen(argv[2], "wb");
  if (!out)
    return 4;
  omp_set_num_threads(min(10, omp_get_max_threads()));
  find_ranges();
  vector<V> relief(W * W), form(side * side), light(side * side);
  int count = 0;
  for (int y0 = 0; y0 < map_h; y0 += block * units)
    for (int x0 = 0; x0 < map_w; x0 += block * units) {
      if (!relevant(x0, y0, block * units))
        continue;
#pragma omp parallel for schedule(dynamic)
      for (int y = 0; y < W; y++)
        for (int x = 0; x < W; x++) {
          P p = point(x0 * pixels + x - margin, y0 * pixels + y - margin);
          // Only the shadow horizon needs the neighbouring lowlands.
          float base = height(p);
          relief[y * W + x] = base < 420.f ? V{base, 0, 0, 0} : surface(p);
        }
      for (int ty = 0; ty < block; ty++)
        for (int tx = 0; tx < block; tx++) {
          int ox = x0 + tx * units, oy = y0 + ty * units;
          if (!relevant(ox, oy, units))
            continue;
#pragma omp parallel for schedule(dynamic)
          for (int y = 0; y < side; y++)
            for (int x = 0; x < side; x++) {
              int k = y * side + x;
              int index = (ty * units * pixels + y + margin - pad) * W +
                          (tx * units * pixels + x + margin - pad);
              V data = relief[index];
              float fade =
                  weight(point(ox * pixels + x - pad, oy * pixels + y - pad));
              // The full-strength inner crater is the only use of positive w.
              if (data.w == 0)
                data.w = fade - 1.f;
              form[k] = data;
              light[k] = fade > .0001f && data.x > 490
                             ? light_pixel(relief, index)
                             : V{};
            }
          int32_t origin[2] = {ox, oy};
          if (fwrite(origin, 4, 2, out) != 2 ||
              fwrite(form.data(), sizeof(V), form.size(), out) != form.size() ||
              fwrite(light.data(), sizeof(V), light.size(), out) !=
                  light.size())
            return 5;
          if (++count % 50 == 0) {
            printf("%d tiles\n", count);
            fflush(stdout);
          }
        }
    }
  if (fclose(out))
    return 6;
  printf("%d mountain tiles baked\n", count);
  return 0;
}
