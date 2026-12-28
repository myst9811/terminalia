// The moving logo of fastfetch. Draws fastfetch/logo.png as a neon sign that is
// traced, struck by a blade along its diagonal cut, and cools down to its colors.
//   logo                      what fastfetch runs: room for the logo; then it plays in the background
//   logo hold ID              only the room, for the dashboard, which plays it itself:
//   logo stay ID COLS ROWS    plays, then glints now and then while someone is looking
//   logo pipe ID COLS ROWS W H  plays into its output, for Neovim's start screen; W x H is a cell in pixels
//   logo frame T FILE ...     single frames as raw RGBA, to look at while changing this file
// Ghostty shows real pixels in text cells (the kitty graphics protocol). Frames go
// through shared memory, so nothing is written to disk. In easy mode the logo stands
// still, and terminals without this protocol get the ghost from fastfetch/art.
// With fastfetch/logo.gif there, that animation plays instead of the neon sign, in the sign's
// colours: once, then its first frame; on the dashboard again every GLINT_EVERY seconds.
#include <ImageIO/ImageIO.h>
#include <dispatch/dispatch.h>
#include <fcntl.h>
#include <mach-o/dyld.h>
#include <math.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

// ---- Timing in seconds ----
#define TRACE 0.62f   // the outline is complete
#define STRIKE 0.70f  // the blade starts
#define SWING 0.11f   // and has passed
#define END 2.6f      // nothing moves any more
#define FPS 120
#define GLINT 1.5f    // length of the glint in the dashboard
#define GLINT_FPS 60
#define GLINT_EVERY 12

typedef struct { float r, g, b; } rgb;
static const rgb PINK = {1, .435, .710}, VIOLET = {.690, .518, .941}, BLUE = {.431, .659, 1}, WHITE = {1, .97, 1};

static float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static float ease(float a, float b, float x) { x = clampf((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static rgb mix(rgb a, rgb b, float t) { return (rgb){a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t}; }

// ---- The shape, measured once ----
// Maps have one sample per pixel of the picture, with room around it for the glow.
#define PAD 96
enum { LEFT, RIGHT, DISC, PARTS }; // the two halves and the darker quarter disc
static int mw, mh;                 // size of the maps
static float cx, cy;               // middle of the logo in them
static float *shape[PARTS];        // distance to the edge, below 0 inside
static float *path[2];             // how far along the outline the nearest edge is, 0..1
static float *shine[PARTS];        // light on the edges, as if lit from the top left
// The cut: a point on it, its direction (up and to the right) and across it (down and to the right).
static float px, py;
static const float ax = .7355f, ay = -.6775f, bx = .6775f, by = .7355f;

static void edt_line(const float *f, float *d, int *who, int *v, float *z, int n) {
  int k = 0;
  v[0] = 0; z[0] = -1e20f; z[1] = 1e20f;
  for (int q = 1; q < n; q++) {
    float s;
    while ((s = ((f[q] + (float)q * q) - (f[v[k]] + (float)v[k] * v[k])) / (2.f * (q - v[k]))) <= z[k] && k > 0) k--;
    if (s <= z[k]) { v[k] = q; z[k] = -1e20f; z[k + 1] = 1e20f; continue; }
    v[++k] = q; z[k] = s; z[k + 1] = 1e20f;
  }
  for (int q = 0, j = 0; q < n; q++) {
    while (z[j + 1] < q) j++;
    d[q] = (float)(q - v[j]) * (q - v[j]) + f[v[j]];
    who[q] = v[j];
  }
}
// Squared distance to the nearest point with 0 in f, and which point that is.
static void edt(float *f, int *near) {
  int n = mw > mh ? mw : mh;
  float *a = malloc(n * 4), *d = malloc(n * 4), *z = malloc((n + 1) * 4);
  int *v = malloc(n * 4), *who = malloc(n * 4);
  for (int x = 0; x < mw; x++) {
    for (int y = 0; y < mh; y++) a[y] = f[y * mw + x];
    edt_line(a, d, who, v, z, mh);
    for (int y = 0; y < mh; y++) { f[y * mw + x] = d[y]; if (near) near[y * mw + x] = who[y] * mw + x; }
  }
  int *row = near ? malloc(mw * 4) : NULL;
  for (int y = 0; y < mh; y++) {
    memcpy(a, f + y * mw, mw * 4);
    edt_line(a, f + y * mw, who, v, z, mw);
    if (near) {
      memcpy(row, near + y * mw, mw * 4);
      for (int x = 0; x < mw; x++) near[y * mw + x] = row[who[x]];
    }
  }
  free(a); free(d); free(z); free(v); free(who); free(row);
}

static float *distances(const float *cover) { // below 0 inside
  float *out = malloc(mw * mh * 4), *in = malloc(mw * mh * 4);
  for (int i = 0; i < mw * mh; i++) {
    float o = fmaxf(0, .5f - cover[i]), n = fmaxf(0, cover[i] - .5f);
    out[i] = cover[i] >= 1 ? 0 : cover[i] <= 0 ? 1e12f : o * o;
    in[i] = cover[i] <= 0 ? 0 : cover[i] >= 1 ? 1e12f : n * n;
  }
  edt(out, NULL); edt(in, NULL);
  for (int i = 0; i < mw * mh; i++) out[i] = sqrtf(out[i]) - sqrtf(in[i]);
  free(in);
  return out;
}

// Walks around every outline of a part and notes, for every pixel, how far along
// the nearest edge is. Each walk starts where the blade will enter and goes both ways.
static float *along(const float *d) {
  float *place = malloc(mw * mh * 4), *f = malloc(mw * mh * 4);
  char *seen = calloc(mw * mh, 1);
  int *walk = malloc(mw * mh * 4), *near = malloc(mw * mh * 4);
  for (int i = 0; i < mw * mh; i++) f[i] = 1e12f, place[i] = 0;
#define IN(x, y) (d[(y) * mw + (x)] < 0)
  static const int dx[] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[] = {0, 1, 1, 1, 0, -1, -1, -1};
  for (int y = 1; y < mh - 1; y++)
    for (int x = 1; x < mw - 1; x++) {
      if (!IN(x, y) || IN(x - 1, y) || seen[y * mw + x]) continue;
      int n = 0, X = x, Y = y, from = 4, first = -1;
      do { // Moore neighbours, clockwise, starting next to where we came from
        walk[n++] = Y * mw + X; seen[Y * mw + X] = 1;
        int k = 1;
        while (k <= 8 && !IN(X + dx[(from + k) & 7], Y + dy[(from + k) & 7])) k++;
        if (k > 8) break;
        int go = (from + k) & 7;
        if (X == x && Y == y) { if (first < 0) first = go; else if (first == go) break; }
        X += dx[go]; Y += dy[go]; from = (go + 4) & 7;
      } while (n < mw * mh - 1);
      if (n < 60) continue;
      int start = 0; float best = 1e9f;
      for (int i = 0; i < n; i++) { float e = (walk[i] % mw) * ax + (walk[i] / mw) * ay; if (e < best) best = e, start = i; }
      for (int i = 0; i < n; i++) {
        float u = (float)((i - start + n) % n) / n;
        place[walk[i]] = 2 * fminf(u, 1 - u); f[walk[i]] = 0;
      }
    }
  edt(f, near);
  float *out = malloc(mw * mh * 4);
  for (int i = 0; i < mw * mh; i++) out[i] = place[near[i]];
  free(place); free(f); free(seen); free(walk); free(near);
  return out;
}

static int measure(const char *file) {
  CFURLRef url = CFURLCreateFromFileSystemRepresentation(NULL, (const UInt8 *)file, strlen(file), false);
  CGImageSourceRef src = CGImageSourceCreateWithURL(url, NULL);
  CGImageRef img = src ? CGImageSourceCreateImageAtIndex(src, 0, NULL) : NULL;
  if (!img) return -1;
  int w = (int)CGImageGetWidth(img), h = (int)CGImageGetHeight(img);
  unsigned char *g = calloc(w, h);
  CGColorSpaceRef gray = CGColorSpaceCreateWithName(kCGColorSpaceGenericGrayGamma2_2);
  CGContextRef c = CGBitmapContextCreate(g, w, h, 8, w, gray, kCGImageAlphaNone);
  CGContextDrawImage(c, CGRectMake(0, 0, w, h), img);
  int back = g[w * 4 + 4], x0 = w, x1 = 0, y0 = h, y1 = 0; // the corner is background
  for (int y = 2; y < h - 2; y++) for (int x = 2; x < w - 2; x++) if (g[y * w + x] > (back + 255) / 2) {
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  }
  mw = x1 - x0 + 1 + 2 * PAD; mh = y1 - y0 + 1 + 2 * PAD; cx = mw / 2.f; cy = mh / 2.f;
  px = 172 - x0 + PAD; py = 546 - y0 + PAD;
  float **part = calloc(PARTS, sizeof *part);
  for (int k = 0; k < PARTS; k++) part[k] = calloc(mw * mh, 4);
#define G(x, y) ((x) < 2 || (y) < 2 || (x) >= w - 2 || (y) >= h - 2 ? back : g[(y) * w + (x)])
  // The disc is the only flat gray (100). Gray on other edges is just smoothing.
  char *solid = calloc(mw * mh, 1);
  for (int y = 0; y < mh; y++) for (int x = 0; x < mw; x++) {
    int n = 0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) n += abs(G(x + x0 - PAD + i, y + y0 - PAD + j) - 100) < 4;
    solid[y * mw + x] = n == 9;
  }
  for (int y = 0; y < mh; y++) for (int x = 0; x < mw; x++) {
    float v = G(x + x0 - PAD, y + y0 - PAD), across = (x - px) * bx + (y - py) * by;
    int flat = 0;
    for (int j = -3; j <= 3 && !flat; j++) for (int i = -3; i <= 3; i++)
      if (y + j >= 0 && y + j < mh && x + i >= 0 && x + i < mw && solid[(y + j) * mw + x + i]) flat = 1;
    float whole = clampf((v - back) / (flat ? 100.f - back : 255.f - back), 0, 1);
    part[across < 0 ? LEFT : RIGHT][y * mw + x] = whole;
    if (flat && across < 0) part[DISC][y * mw + x] = v <= 100 ? whole : clampf((255 - v) / 155, 0, 1);
  }
  free(solid);
  dispatch_apply(PARTS, DISPATCH_APPLY_AUTO, ^(size_t k) {
    float *d = shape[k] = distances(part[k]), *s = shine[k] = malloc(mw * mh * 4);
    for (int y = 0; y < mh; y++) for (int x = 0; x < mw; x++) {
      int i = y * mw + x, l = x ? i - 1 : i, r = x < mw - 1 ? i + 1 : i, u = y ? i - mw : i, n = y < mh - 1 ? i + mw : i;
      float nx = d[r] - d[l], ny = d[n] - d[u], len = sqrtf(nx * nx + ny * ny) + 1e-5f;
      s[i] = -(nx * .55f + ny * .83f) / len;
    }
    if (k < 2) path[k] = along(d);
    free(part[k]);
  });
  free(g); free(part);
  return 0;
}

static inline float at(const float *m, float x, float y) { // smooth between samples
  x = clampf(x, 0, mw - 1.01f); y = clampf(y, 0, mh - 1.01f);
  int X = (int)x, Y = (int)y; float u = x - X, v = y - Y; const float *p = m + Y * mw + X;
  return (p[0] * (1 - u) + p[1] * u) * (1 - v) + (p[mw] * (1 - u) + p[mw + 1] * u) * v;
}

// ---- Sparks ----
#define SPARKS 150
typedef struct { float x, y, vx, vy, born, life, size; } spark;
static spark sparks[SPARKS];
static float chance(unsigned *s) { *s ^= *s << 13; *s ^= *s >> 17; *s ^= *s << 5; return (*s & 0xffffff) / 16777216.f; }
static void scatter(void) {
  unsigned s = 20261226;
  for (int i = 0; i < SPARKS; i++) {
    float l = chance(&s), side = chance(&s) < .5f ? -1 : 1, fast = 60 + 420 * powf(chance(&s), 2.2f), run = 120 + 460 * chance(&s) * chance(&s);
    sparks[i] = (spark){px + ax * l * 520, py + ay * l * 520, bx * side * fast + ax * run, by * side * fast + ay * run,
                        STRIKE + SWING * l, .30f + .75f * chance(&s) * chance(&s), .8f + 1.1f * chance(&s)};
  }
}

// ---- One frame ----
typedef struct { int w, h; float scale; } canvas;
static rgb tint(float across, float along_cut) { // pink at the top left, blue at the bottom right
  float t = ease(-300, 300, across + along_cut / 6 - 40);
  return t < .5f ? mix(PINK, VIOLET, t * 2) : mix(VIOLET, BLUE, t * 2 - 1);
}
static void add(float *c, rgb l, float n) { // light on top of what is there
  c[0] += l.r * n * (1 - c[0]); c[1] += l.g * n * (1 - c[1]); c[2] += l.b * n * (1 - c[2]);
}

// t: time since the start. glint: 0..1 through the dashboard's glint, or below 0. A glint
// needs the picture at rest too, and draws only the strips where it differs from that.
static void draw(unsigned char *out, canvas c, float t, float glint, const unsigned char *rest) {
  float since = t - STRIKE;
  // The halves are one piece until the blade passes, then spring apart and settle.
  float hit = since - SWING * .5f, apart = hit <= 0 ? 0 : 1 - expf(-hit * 9) * cosf(hit * 17);
  float shut = 19 * (1 - apart), slide = hit <= 0 ? 0 : 26 * expf(-hit * 6.5f) * sinf(fminf(hit * 14, 3.1416f));
  float fringe = hit <= 0 ? 0 : 7 * expf(-hit * 7);                  // colors come apart for a moment
  float traced = powf(clampf(t / TRACE, 0, 1), 1.25f) * 1.02f;
  float lines = t < STRIKE ? 1 : expf(-fmaxf(hit, 0) * 5);
  float flood = hit <= 0 ? -60 : 760 * powf(hit / .62f, 1.35f);       // how far the color has run from the cut
  float glow = .20f + .55f * expf(-fmaxf(hit, 0) * 2.6f) * (hit > 0);
  float head = since < 0 ? -1e9f : -80 + 760 * since / SWING, blade = since < 0 ? 0 : expf(-fmaxf(since - SWING, 0) * 11);
  float disc_on = ease(.42f, .95f, hit), disc_flash = hit < .42f ? 0 : expf(-(hit - .42f) * 4.5f);
  float sheen = glint >= 0 ? -520 + 1040 * glint : hit > .75f ? -560 + 1240 * ease(.75f, 1.75f, hit) : -1e9f;
  float edge = glint >= 0 ? sinf(glint * 3.1416f) : 0;

  float *light = calloc(c.w * c.h * 3, 4); // sparks
  for (int i = 0; i < SPARKS && since > 0 && since < 1.4f; i++) {
    spark s = sparks[i]; float a = t - s.born;
    if (a < 0 || a > s.life) continue;
    float drag = (1 - expf(-3.2f * a)) / 3.2f, slow = expf(-3.2f * a);
    float x = (s.x + s.vx * drag - cx) * c.scale + c.w / 2.f, y = (s.y + s.vy * drag + 210 * a * a - cy) * c.scale + c.h / 2.f;
    float ux = s.vx * slow, uy = s.vy * slow + 420 * a, tail = .022f * c.scale; // a streak against the movement
    float ex = -ux * tail, ey = -uy * tail, len2 = ex * ex + ey * ey + .01f, fade = 1 - a / s.life, R = 6 * s.size;
    rgb hot = fade > .6f ? mix(PINK, WHITE, (fade - .6f) * 2.5f) : mix(VIOLET, PINK, fade / .6f);
    for (int Y = (int)fmaxf(0, fminf(y, y + ey) - R); Y < fminf(c.h, fmaxf(y, y + ey) + R); Y++)
      for (int X = (int)fmaxf(0, fminf(x, x + ex) - R); X < fminf(c.w, fmaxf(x, x + ex) + R); X++) {
        float k = clampf(((X - x) * ex + (Y - y) * ey) / len2, 0, 1), qx = X - x - ex * k, qy = Y - y - ey * k, q2 = qx * qx + qy * qy;
        float n = (expf(-q2 / (.9f * s.size * s.size)) + .16f * expf(-q2 / (9 * s.size * s.size))) * (1 - .8f * k) * fminf(1, fade * 1.6f);
        float *p = light + (Y * c.w + X) * 3; p[0] += hot.r * n; p[1] += hot.g * n; p[2] += hot.b * n;
      }
  }

  dispatch_apply(c.h, DISPATCH_APPLY_AUTO, ^(size_t Y) {
    unsigned char *o = out + Y * c.w * 4;
    for (int X = 0; X < c.w; X++, o += 4) {
      float x = (X + .5f - c.w / 2.f) / c.scale + cx, y = (Y + .5f - c.h / 2.f) / c.scale + cy;
      float e = (x - px) * bx + (y - py) * by, l = (x - px) * ax + (y - py) * ay; // across and along the cut
      if (rest) {
        float s = l * .35f + e * .94f - sheen;
        if (fabsf(e) > 60 && (s < -80 || s > 80)) { memcpy(o, rest + (o - out), 4); continue; }
      }
      float C[3] = {0, 0, 0}, A = 0, closest = 1e9f, border = fminf(fminf(X, c.w - 1 - X), fminf(Y, c.h - 1 - (float)Y));
      for (int k = 0; k < 2; k++) {
        float way = k == LEFT ? 1 : -1, ox = way * (bx * shut + ax * slide), oy = way * (by * shut + ay * slide);
        float qx = x - ox, qy = y - oy, d = at(shape[k], qx, qy);
        if (d < closest) closest = d;
        if (d > 60) continue;
        float qe = (qx - px) * bx + (qy - py) * by, ql = (qx - px) * ax + (qy - py) * ay, deep = fabsf(qe);
        rgb base = tint(qe, ql);
        // The outline, drawn by two bright points that run around the shape.
        if (lines > .01f) {
          float u = at(path[k], qx, qy), done = traced - u, on = clampf(done * 60, 0, 1), fresh = done > 0 ? expf(-done * 14) : 0;
          float core = expf(-d * d / 2.2f), halo = expf(-fabsf(d) / 7);
          rgb line = mix(base, WHITE, .25f + .75f * fresh);
          add(C, line, clampf((core + halo * (.30f + .9f * fresh)) * on * lines, 0, 1));
          float body = clampf(.5f - d * c.scale, 0, 1) * .10f * ease(0, .14f, done) * lines;
          add(C, base, body);
        }
        // The color, poured in from the cut. It is white hot first and cools from the outside in.
        float cover[3], full = clampf(.5f - d * c.scale, 0, 1);
        if (fringe > .3f) {
          cover[0] = clampf(.5f - at(shape[k], qx - ax * fringe, qy - ay * fringe) * c.scale, 0, 1); cover[1] = full;
          cover[2] = clampf(.5f - at(shape[k], qx + ax * fringe, qy + ay * fringe) * c.scale, 0, 1);
        } else cover[0] = cover[1] = cover[2] = full;
        float wave = 14 * sinf(ql * .031f + t * 9) + 8 * sinf(ql * .083f - t * 13);
        float in = clampf((flood + wave - deep) / 10, 0, 1);
        if (in <= 0 || cover[0] + cover[1] + cover[2] <= 0) continue;
        float front = expf(-fmaxf(flood + wave - deep, 0) / 46), heat = hit > 0 ? expf(-hit * (1.9f + deep * .018f)) : 0;
        rgb col = mix(base, WHITE, clampf(.9f * front * (flood < 700) + 1.1f * heat, 0, 1));
        float near_cut = expf(-fmaxf(deep - 19, 0) / 16);
        col = mix(col, WHITE, .16f * near_cut + .30f * edge * near_cut * ease(60, 40, deep));
        float lit = at(shine[k], qx, qy), rim = expf(-d * d / 5.5f) * (d < 1);
        col = lit > 0 ? mix(col, WHITE, .60f * lit * rim) : mix(col, (rgb){.10, .08, .28}, -.42f * lit * rim);
        col = mix(col, (rgb){.16, .10, .38}, .20f * ease(0, 250, deep) * (1 - heat));        // deeper far from the cut
        if (k == LEFT) { // the quarter disc: dimmer glass with a grid of dots
          float dd = at(shape[DISC], qx, qy), in_disc = clampf(.5f - dd * c.scale, 0, 1);
          if (in_disc > 0) {
            float gx = fmodf(ql + 900, 11) - 5.5f, gy = fmodf(qe + 900, 11) - 5.5f, dot = ease(3.1f, 1.7f, sqrtf(gx * gx + gy * gy));
            rgb dark = mix((rgb){.13, .09, .30}, base, .22f + .50f * dot);
            dark = mix(dark, WHITE, .8f * disc_flash);
            float ring = expf(-(dd + 1.5f) * (dd + 1.5f) / 3) * .55f;
            col = mix(col, mix(dark, mix(base, WHITE, .4f), ring), in_disc * disc_on);
          }
        }
        float s = ql * .35f + qe * .94f - sheen, band = expf(-s * s / 900) * .55f + expf(-(s + 52) * (s + 52) / 60) * .30f;
        col = mix(col, WHITE, band);
        float v[3] = {col.r, col.g, col.b};
        for (int i = 0; i < 3; i++) C[i] += (v[i] - C[i]) * cover[i] * in;
        A += (1 - A) * full * in;
      }
      // Glow around everything, and the blade.
      if (hit > 0 && closest > -2) {
        float out_side = fmaxf(closest, 0);
        add(C, tint(e, l), (glow * expf(-out_side / 11) + glow * .40f * expf(-out_side / 30)) * (1 - A) * ease(0, 34, border));
      }
      if (blade > .01f && l < head) {
        float back = expf(-(head - l) / 420), ends = ease(-90, 40, l) * ease(640, 480, l) * ease(0, 45, head - l), n = blade * back * ends, dist = fabsf(e);
        add(C, WHITE, clampf(expf(-dist * dist / 5) * n * 1.3f, 0, 1));
        add(C, PINK, clampf((.75f * expf(-dist / 10) + .30f * expf(-dist / 40)) * n, 0, 1));
      }
      if (edge > 0 && fabsf(e) < 40) { // the glint also runs up the cut
        float r = (l - (-60 + 700 * glint * 1.25f)) / 60;
        add(C, WHITE, .5f * expf(-r * r) * expf(-e * e / 26) * (1 - A));
      }
      float *p = light + (Y * c.w + X) * 3;
      if (p[0] + p[2] > 0) add(C, (rgb){1, clampf(p[1] / (p[0] + .001f), 0, 1), clampf(p[2] / (p[0] + .001f), 0, 1)}, clampf(p[0], 0, 1));
      // Light needs no ink: the brightest color decides how solid a pixel is.
      float top = fmaxf(C[0], fmaxf(C[1], C[2]));
      if (top > A) A = top;
      float fade = ease(0, 16, border);
      for (int i = 0; i < 3; i++) o[i] = A > 0 ? (unsigned char)(clampf(C[i] / A, 0, 1) * 255 + .5f) : 0;
      o[3] = (unsigned char)(clampf(A * fade, 0, 1) * 255 + .5f);
    }
  });
  free(light);
}

// ---- The terminal ----
// Cells that show the image: a private character, with marks that number row and column.
static const int marks[] = {
    0x0305, 0x030d, 0x030e, 0x0310, 0x0312, 0x033d, 0x033e, 0x033f, 0x0346, 0x034a, 0x034b, 0x034c,
    0x0350, 0x0351, 0x0352, 0x0357, 0x035b, 0x0363, 0x0364, 0x0365, 0x0366, 0x0367, 0x0368, 0x0369,
    0x036a, 0x036b, 0x036c, 0x036d, 0x036e, 0x036f, 0x0483, 0x0484, 0x0485, 0x0486, 0x0487, 0x0592,
    0x0593, 0x0594, 0x0595, 0x0597, 0x0598, 0x0599, 0x059c, 0x059d, 0x059e, 0x059f, 0x05a0, 0x05a1,
    0x05a8, 0x05a9, 0x05ab, 0x05ac, 0x05af, 0x05c4, 0x0610, 0x0611, 0x0612, 0x0613, 0x0614, 0x0615,
    0x0616, 0x0617, 0x0657, 0x0658,
};
static void utf8(int c) {
  if (c < 0x800) printf("%c%c", 0xc0 | c >> 6, 0x80 | (c & 63));
  else if (c < 0x10000) printf("%c%c%c", 0xe0 | c >> 12, 0x80 | (c >> 6 & 63), 0x80 | (c & 63));
  else printf("%c%c%c%c", 0xf0 | c >> 18, 0x80 | (c >> 12 & 63), 0x80 | (c >> 6 & 63), 0x80 | (c & 63));
}
static void room(int id, int cols, int rows) {
  for (int y = 0; y < rows; y++) {
    printf("\033[38;2;%d;%d;%dm", id >> 16 & 255, id >> 8 & 255, id & 255); // the color is the number of the image
    for (int x = 0; x < cols; x++) { utf8(0x10eeee); utf8(marks[y]); utf8(marks[x]); }
    printf("\033[39m\n");
  }
}

static int ask_tmux(const char *what, char *out, int size) { // what tmux says about this pane
  char cmd[256];
  const char *pane = getenv("TMUX_PANE");
  snprintf(cmd, sizeof cmd, "PATH=/opt/homebrew/bin:$PATH tmux display-message -p -t '%s' '%s' 2>/dev/null", pane ? pane : "", what);
  FILE *p = popen(cmd, "r");
  out[0] = 0;
  if (p && !fgets(out, size, p)) out[0] = 0;
  return p ? pclose(p) : -1;
}
static int shows_images(void) {
  char name[128] = "";
  if (getenv("TMUX")) ask_tmux("#{client_termname}", name, sizeof name);
  else if (getenv("TERM")) snprintf(name, sizeof name, "%s", getenv("TERM"));
  if (strlen(name) < 2) return getenv("GHOSTTY_RESOURCES_DIR") != NULL; // nobody attached yet
  return strstr(name, "ghostty") != NULL;
}
static int easy(void) {
  char file[1024];
  snprintf(file, sizeof file, "%s/.local/state/rice/easy.conf", getenv("HOME"));
  return access(file, F_OK) == 0;
}
static int watched(void) {
  char yes[16];
  return !getenv("TMUX") || ask_tmux("#{&&:#{session_attached},#{window_active}}", yes, sizeof yes) != 0 || yes[0] != '0';
}

// ---- Playing ----
#define RING 8 // so many frames may wait for the terminal
static int tty, image, cols, rows, sent;
static canvas size;
static unsigned char *rest; // the picture when nothing moves
static volatile sig_atomic_t stop;
static void quit(int s) { (void)s; stop = 1; }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static void nap(double s) { if (s > 0) nanosleep(&(struct timespec){(time_t)s, (long)((s - (time_t)s) * 1e9)}, NULL); }

static void name_of(int n, char *out) { snprintf(out, 32, "/rice-%d-%d", getpid(), n % RING); }
// Ghostty removes a frame once it has read it. Where nobody reads (a hidden pane), we do.
static void sweep(void) { char name[32]; for (int i = 0; i < RING; i++) { name_of(i, name); shm_unlink(name); } }

// ---- A GIF instead of the neon sign ----
static unsigned char **gif; // its frames at the size of the logo, dark pixels see-through
static int gif_n;
static float gif_step = .08f; // seconds a frame

static float lerpf(float a, float b, float t) { return a + (b - a) * t; }
static float smooth01(float x, float from, float span) { return clampf((x - from) / span, 0, 1); }

// The picture in the theme's colours: its brightness lights a gradient from pink at the top left
// to blue at the bottom right, like the neon sign; specks on their own and the dark go, the edges fade.
static void style_frame(const unsigned char *px, int w, int h, unsigned char *out) {
  float *lum = malloc(sizeof(float) * w * h), *soft = malloc(sizeof(float) * w * h);
  if (!lum || !soft) { free(lum); free(soft); return; }
  for (int i = 0; i < w * h; i++) {
    int m = px[i * 4] > px[i * 4 + 1] ? px[i * 4] : px[i * 4 + 1];
    lum[i] = (m > px[i * 4 + 2] ? m : px[i * 4 + 2]) / 255.f;
  }
  for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { // the average around: a lone speck counts for little
    float sum = 0; int n = 0;
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++)
      if (y + dy >= 0 && y + dy < h && x + dx >= 0 && x + dx < w) { sum += lum[(y + dy) * w + x + dx]; n++; }
    soft[y * w + x] = sum / n;
  }
  int side = size.h < size.w ? size.h : size.w, left = (size.w - side) / 2, top = (size.h - side) / 2;
  for (int oy = 0; oy < side; oy++) for (int ox = 0; ox < side; ox++) {
    float fx = (ox + .5f) * w / side - .5f, fy = (oy + .5f) * h / side - .5f; // smooth between the pixels
    int x0 = (int)clampf(fx, 0, w - 1), y0 = (int)clampf(fy, 0, h - 1), x1 = x0 + 1 < w ? x0 + 1 : x0, y1 = y0 + 1 < h ? y0 + 1 : y0;
    float tx = clampf(fx - x0, 0, 1), ty = clampf(fy - y0, 0, 1);
#define AT(img) lerpf(lerpf(img[y0 * w + x0], img[y0 * w + x1], tx), lerpf(img[y1 * w + x0], img[y1 * w + x1], tx), ty)
    float l = AT(lum), k = AT(soft);
#undef AT
    float u = (float)ox / side, v = (float)oy / side, dx = (u - .5f) * 2, dy = (v - .5f) * 2;
    float a = smooth01(k, .12f, .25f) * smooth01(l, .08f, .2f) * smooth01(1 - sqrtf(dx * dx * 1.69f + dy * dy), 0, .3f);
    float g = clampf(u * .6f + v * .4f, 0, 1), light = fminf(.5f + l, 1), pale = fmaxf(l - .75f, 0) * 1.5f;
    rgb c = g < .5f ? (rgb){lerpf(PINK.r, VIOLET.r, g * 2), lerpf(PINK.g, VIOLET.g, g * 2), lerpf(PINK.b, VIOLET.b, g * 2)}
                    : (rgb){lerpf(VIOLET.r, BLUE.r, g * 2 - 1), lerpf(VIOLET.g, BLUE.g, g * 2 - 1), lerpf(VIOLET.b, BLUE.b, g * 2 - 1)};
    unsigned char *o = out + ((size_t)(top + oy) * size.w + left + ox) * 4;
    o[0] = (unsigned char)(255 * clampf(lerpf(c.r, WHITE.r, pale) * light, 0, 1));
    o[1] = (unsigned char)(255 * clampf(lerpf(c.g, WHITE.g, pale) * light, 0, 1));
    o[2] = (unsigned char)(255 * clampf(lerpf(c.b, WHITE.b, pale) * light, 0, 1));
    o[3] = (unsigned char)(255 * a);
  }
  free(lum); free(soft);
}

static int load_gif(const char *path) {
  CFURLRef url = CFURLCreateFromFileSystemRepresentation(NULL, (const UInt8 *)path, (CFIndex)strlen(path), false);
  CGImageSourceRef src = url ? CGImageSourceCreateWithURL(url, NULL) : NULL;
  if (url) CFRelease(url);
  if (!src || (gif_n = (int)CGImageSourceGetCount(src)) < 1) { if (src) CFRelease(src); return -1; }
  CFDictionaryRef props = CGImageSourceCopyPropertiesAtIndex(src, 0, NULL);
  if (props) {
    CFDictionaryRef g = CFDictionaryGetValue(props, kCGImagePropertyGIFDictionary);
    CFNumberRef d = g ? CFDictionaryGetValue(g, kCGImagePropertyGIFUnclampedDelayTime) : NULL;
    float v;
    if (d && CFNumberGetValue(d, kCFNumberFloatType, &v) && v > .01f) gif_step = v;
    CFRelease(props);
  }
  gif = calloc((size_t)gif_n, sizeof *gif);
  CGColorSpaceRef rgbspace = CGColorSpaceCreateDeviceRGB();
  for (int i = 0; i < gif_n; i++) {
    gif[i] = calloc((size_t)size.w * size.h, 4);
    CGImageRef img = CGImageSourceCreateImageAtIndex(src, (size_t)i, NULL);
    if (!gif[i] || !img) { if (img) CGImageRelease(img); continue; }
    int w = (int)CGImageGetWidth(img), h = (int)CGImageGetHeight(img);
    unsigned char *px = calloc((size_t)w * h, 4); // the frame at its own size
    CGContextRef cx = px ? CGBitmapContextCreate(px, (size_t)w, (size_t)h, 8, (size_t)w * 4, rgbspace, kCGImageAlphaPremultipliedLast) : NULL;
    if (cx) { CGContextDrawImage(cx, CGRectMake(0, 0, w, h), img); CGContextRelease(cx); style_frame(px, w, h, gif[i]); }
    free(px); CGImageRelease(img);
  }
  CGColorSpaceRelease(rgbspace); CFRelease(src);
  return 0;
}

static int show(float t, float glint) {
  char name[32], b64[64], seq[256], out[512];
  size_t bytes = (size_t)size.w * size.h * 4;
  name_of(sent++, name);
  shm_unlink(name);
  int fd = shm_open(name, O_CREAT | O_EXCL | O_RDWR, 0600);
  if (fd < 0) return -1;
  void *m = ftruncate(fd, bytes) ? MAP_FAILED : mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
  close(fd);
  if (m == MAP_FAILED) { shm_unlink(name); return -1; }
  if (gif) memcpy(m, t == END || t >= gif_n * gif_step ? rest : gif[(int)(t / gif_step) % gif_n], bytes);
  else if (glint >= 0) draw(m, size, t, glint, rest);
  else if (t >= END && rest) memcpy(m, rest, bytes);
  else draw(m, size, t, -1, NULL);
  munmap(m, bytes);

  static const char abc[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  int n = (int)strlen(name), j = 0;
  for (int i = 0; i < n; i += 3) {
    int v = name[i] << 16 | (i + 1 < n ? name[i + 1] : 0) << 8 | (i + 2 < n ? name[i + 2] : 0);
    b64[j++] = abc[v >> 18]; b64[j++] = abc[v >> 12 & 63];
    b64[j++] = i + 1 < n ? abc[v >> 6 & 63] : '='; b64[j++] = i + 2 < n ? abc[v & 63] : '=';
  }
  b64[j] = 0;
  snprintf(seq, sizeof seq, "\033_Ga=T,U=1,q=2,f=32,t=s,i=%d,p=1,s=%d,v=%d,c=%d,r=%d;%s\033\\", image, size.w, size.h, cols, rows, b64);
  if (getenv("TMUX")) { // tmux hands it on when wrapped, with every escape doubled
    j = snprintf(out, sizeof out, "\033Ptmux;");
    for (char *c = seq; *c; c++) { if (*c == '\033') out[j++] = '\033'; out[j++] = *c; }
    j += snprintf(out + j, sizeof out - j, "\033\\");
  } else j = snprintf(out, sizeof out, "%s", seq);
  return write(tty, out, j) == j ? 0 : -1; // in one piece, so it never mixes with what the shell writes
}

static int run(float length, int fps, int glint) { // time decides what is drawn, so a slow moment skips frames
  double begin = now();
  for (int i = 0; !stop; i++) {
    float t = (float)(now() - begin);
    if (t >= length) break;
    if (show(glint ? END : t, glint ? t / length : -1)) return -1;
    nap(begin + (i + 1.) / fps - now());
    while (now() - begin > (i + 2.) / fps) i++;
  }
  return stop ? -1 : show(END, -1);
}

static int play(const char *file, int stay, int cw, int ch) { // with a cell size: into the output
  signal(SIGTTOU, SIG_IGN); // may write while the shell is in front
  struct sigaction a = {.sa_handler = quit};
  sigaction(SIGTERM, &a, NULL); sigaction(SIGHUP, &a, NULL); sigaction(SIGINT, &a, NULL);
  signal(SIGPIPE, SIG_IGN);
  char moving[1024];
  snprintf(moving, sizeof moving, "%.*s.gif", (int)(strlen(file) - 4), file); // logo.png -> logo.gif
  int animated = access(moving, R_OK) == 0;
  if ((tty = cw ? 1 : open("/dev/tty", O_WRONLY)) < 0 || (!animated && measure(file))) return 1;
  struct winsize w = {0};
  if (!cw && !ioctl(tty, TIOCGWINSZ, &w) && w.ws_col && w.ws_row) cw = w.ws_xpixel / w.ws_col, ch = w.ws_ypixel / w.ws_row;
  if (cw < 4 || ch < 8 || cw > 60 || ch > 120) cw = 17, ch = 37;
  size.w = cols * cw; size.h = rows * ch;
  if (animated && !load_gif(moving)) rest = gif[0];
  else {
    if (animated && measure(file)) return 1; // the GIF could not be read: the neon sign after all
    size.scale = fminf((size.w - 60.f) / (mw - 2 * PAD), (size.h - 60.f) / (mh - 2 * PAD));
    scatter();
    if (!(rest = malloc((size_t)size.w * size.h * 4))) return 1;
    draw(rest, size, END, -1, NULL);
  }

  for (int i = 0; stay && i < 40 && !stop && !watched(); i++) nap(.25); // the dashboard is still opening
  float once = gif ? gif_n * gif_step : END;
  int bad = easy() ? show(END, -1) : run(once, gif ? 25 : FPS, 0);
  while (stay && !bad && !stop) {
    nap(.3); sweep();
    nap(GLINT_EVERY);
    int away = 0;
    while (!stop && !watched()) { away = 1; if (system("PATH=/opt/homebrew/bin:$PATH tmux wait-for dash-shown 2>/dev/null")) nap(5); else nap(.2); }
    if (stop) break;
    if (!easy()) bad = gif ? run(once, 25, 0) : run(GLINT, GLINT_FPS, 1);
    else if (away) bad = show(END, -1); // another window may not have the picture yet
  }
  nap(.3); sweep();
  return 0;
}

extern char **environ;
int main(int argc, char **argv) {
  char file[1024], art[1024];
  snprintf(file, sizeof file, "%s/dotfiles/fastfetch/logo.png", getenv("HOME"));
  snprintf(art, sizeof art, "%s/dotfiles/fastfetch/art/ghost.txt", getenv("HOME"));
  const char *mode = argc > 1 ? argv[1] : "";
  if (!strcmp(mode, "frame")) {
    size = (canvas){748, 555, 0};
    if (measure(file)) return 1;
    scatter();
    size.scale = fminf((size.w - 60.f) / (mw - 2 * PAD), (size.h - 60.f) / (mh - 2 * PAD));
    unsigned char *frame = malloc(size.w * size.h * 4);
    for (int i = 2; i + 1 < argc; i += 2) { // below 0: moments of the glint
      float t = atof(argv[i]);
      if (t < 0) { draw(frame, size, END, -1, NULL); rest = memcpy(malloc(size.w * size.h * 4), frame, size.w * size.h * 4); }
      draw(frame, size, t < 0 ? END : t, t < 0 ? -t : -1, t < 0 ? rest : NULL);
      FILE *f = fopen(argv[i + 1], "wb");
      if (!f) return 1;
      fwrite(frame, 4, size.w * size.h, f); fclose(f);
    }
    return 0;
  }
  if ((!strcmp(mode, "play") || !strcmp(mode, "stay") || (!strcmp(mode, "pipe") && argc > 6)) && argc > 4) {
    image = atoi(argv[2]); cols = atoi(argv[3]); rows = atoi(argv[4]);
    return cols < 8 || cols > 64 || rows < 4 || rows > 40 || play(file, mode[0] == 's', argc > 6 ? atoi(argv[5]) : 0, argc > 6 ? atoi(argv[6]) : 0);
  }

  cols = 44; rows = 15;
  if (!shows_images()) {
    FILE *f = fopen(art, "r");
    for (int c; f && (c = getc(f)) != EOF;) putchar(c);
    return 0;
  }
  if (!strcmp(mode, "hold") && argc > 2) { room(atoi(argv[2]), cols, rows); return 0; }
  int id = 0x593800 + getpid() % 16; // the last few logos keep their picture, older ones make room
  room(id, cols, rows);
  fflush(stdout);
  char number[16], c[8], r[8], self[1024];
  uint32_t len = sizeof self;
  snprintf(number, sizeof number, "%d", id); snprintf(c, sizeof c, "%d", cols); snprintf(r, sizeof r, "%d", rows);
  if (_NSGetExecutablePath(self, &len)) return 1;
  posix_spawnattr_t at; posix_spawn_file_actions_t fa;
  posix_spawnattr_init(&at); posix_spawn_file_actions_init(&fa);
  posix_spawnattr_setflags(&at, POSIX_SPAWN_SETPGROUP | POSIX_SPAWN_CLOEXEC_DEFAULT); // own group: ctrl+c is not for it
  for (int i = 0; i < 3; i++) posix_spawn_file_actions_addopen(&fa, i, "/dev/null", O_RDWR, 0);
  return posix_spawn(&(pid_t){0}, self, &fa, &at, (char *[]){self, "play", number, c, r, NULL}, environ);
}
