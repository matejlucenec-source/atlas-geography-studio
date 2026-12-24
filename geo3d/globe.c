// Globe + terrain ray caster. gcc -O3 -march=native -ffast-math -shared -fPIC globe.c -o globe.so -lm
#include <math.h>
#include <stdint.h>
#include <string.h>
typedef struct { int z, x0, y0, w, h; const uint8_t *rgb; const float *dem; } Tex;          // origin and size in pixels of level z (256 px tiles)
static inline float cl(float a, float b, float x) { return x < a ? a : x > b ? b : x; }
static inline float ss(float a, float b, float x) { x = cl(0, 1, (x - a) / (b - a)); return x * x * (3 - 2 * x); }
static inline float edge(const Tex *t, float px, float py) {                                 // 0 outside .. 1 well inside
    float world = 256.f * (1 << t->z); float m = 1e9f; if (t->w < world) { float a = px < t->w - 1 - px ? px : t->w - 1 - px; if (a < m) m = a; } if (t->h < world) { float a = py < t->h - 1 - py ? py : t->h - 1 - py; if (a < m) m = a; } return m;
}
static inline int loc(const Tex *t, double u, double v, float *px, float *py) {
    double n = 256.0 * (1 << t->z); double x = u * n - t->x0; if (x < 0 && t->w < n) x += n; if (x >= n) x -= n; double y = v * n - t->y0; *px = x - .5; *py = y - .5; if (t->w >= n) { if (*px < 0) *px = 0; if (*px > t->w - 1.001f) *px = t->w - 1.001f; } if (t->h >= n) { if (*py < 0) *py = 0; if (*py > t->h - 1.001f) *py = t->h - 1.001f; } return *px >= 0 && *py >= 0 && *px < t->w - 1 && *py < t->h - 1;
}
static void color(const Tex *T, int n, double u, double v, float L, float *c) {              // smooth between the levels: no jumps while zooming
    int first = 1; if (v < .03) { c[0] = 226; c[1] = 236; c[2] = 244; } else { c[0] = 20; c[1] = 50; c[2] = 90; }
    for (int i = 0; i < n; i++) { const Tex *t = T + i; if (!t->rgb) continue; float w = cl(0, 1, L - t->z + 1); if (w <= 0 || (t->z < L - 2.2f && !first)) continue; float px, py; if (!loc(t, u, v, &px, &py)) continue;
        float e = edge(t, px, py); w *= cl(0, 1, e / 160.f); if (first) { w = 1; first = 0; } if (w <= 0) continue; int x = px, y = py; float fx = px - x, fy = py - y; const uint8_t *a = t->rgb + 3 * ((size_t)y * t->w + x), *b = a + 3 * t->w;
        for (int k = 0; k < 3; k++) { float q = (a[k] * (1 - fx) + a[k + 3] * fx) * (1 - fy) + (b[k] * (1 - fx) + b[k + 3] * fx) * fy; c[k] += (q - c[k]) * w; } }
}
static float HM = 1e9f;
static float height(const Tex *T, int n, double u, double v, float L) {
    float h = 0; int first = 1;
    for (int i = 0; i < n; i++) { const Tex *t = T + i; if (!t->dem) continue; float w = cl(0, 1, L - t->z + 1); if (w <= 0 || (t->z < L - 2.2f && !first)) continue; float px, py; if (!loc(t, u, v, &px, &py)) continue; w *= cl(0, 1, edge(t, px, py) / 100.f); if (first) { w = 1; first = 0; } if (w <= 0) continue; int x = px, y = py; float fx = px - x, fy = py - y; fx = fx * fx * (3 - 2 * fx) * .5f + fx * .5f; fy = fy * fy * (3 - 2 * fy) * .5f + fy * .5f; const float *a = t->dem + (size_t)y * t->w + x, *b = a + t->w; float q = (a[0] * (1 - fx) + a[1] * fx) * (1 - fy) + (b[0] * (1 - fx) + b[1] * fx) * fy; h += (q - h) * w; }
    return h > 0 ? (h < HM ? h : HM) : 0;
}
static inline void uv(const double *p, double r, double *u, double *v) { double s = p[2] / r; if (s > .9962) s = .9962; if (s < -.9962) s = -.9962; *u = .5 + atan2(p[1], p[0]) / (2 * M_PI); *v = .5 - log((1 + s) / (1 - s)) / (4 * M_PI); }
// cam = position (earth radii), F R U = forward/right/up; foc = focal length in pixels; ex = exaggeration / earth radius in metres; hmax in metres
void render(uint8_t *out, int W, int H, const double *cam, const double *F, const double *R, const double *U, double foc, const Tex *T, int n, double ex, double hmax, const double *sun, int x0, int x1) {
    HM = hmax * .999f; double c2 = cam[0] * cam[0] + cam[1] * cam[1] + cam[2] * cam[2], cr = sqrt(c2), alt = cr - 1, shell = 1 + hmax * ex, down = -(F[0] * cam[0] + F[1] * cam[1] + F[2] * cam[2]) / cr, pa = 1 / foc; int coh = down < .93 && alt < .1; float space = ss(.004f, .12f, alt);
    for (int x = x0; x < x1; x++) { double prev = 0; int sky_ = 0;
        for (int y = H - 1; y >= 0; y--) { double a = (x + .5 - W * .5) * pa, b = -(y + .5 - H * .46) * pa, d[3], l = 0; for (int k = 0; k < 3; k++) { d[k] = F[k] + R[k] * a + U[k] * b; l += d[k] * d[k]; } l = 1 / sqrt(l); for (int k = 0; k < 3; k++) d[k] *= l;
            double B = cam[0] * d[0] + cam[1] * d[1] + cam[2] * d[2], D = B * B - (c2 - shell * shell), near = sqrt(fmax(0, c2 - B * B)); int hit = 0; double t = 0; float col[3];
            if (B < 0 && D > 0 && !(coh && sky_)) { double sd = sqrt(D), ta = -B - sd, tb = -B + sd; if (ta < 0) ta = 0; double D2 = B * B - (c2 - 1); if (D2 > 0) tb = -B - sqrt(D2) + 1e-9; t = ta; if (coh && prev > 0 && prev * .97 > t) t = prev * .97;
                if (hmax < 1) { if (D2 > 0) { hit = 1; t = tb; } } else { double lo = t; int it = 0; for (; it < 900; it++) { if (t >= tb) { if (D2 > 0) { t = tb; hit = 1; } break; } double p[3] = {cam[0] + d[0] * t, cam[1] + d[1] * t, cam[2] + d[2] * t}, r = sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]), u, v; uv(p, r, &u, &v); float L = log2(1 / (t * pa * 256 / (2 * M_PI) / sqrt(fmax(.02, 1 - p[2] * p[2] / r / r)))) - .3; double h = r - 1 - height(T, n, u, v, L) * ex; if (h <= 0) { hit = 1; double hi = t; for (int q = 0; q < 5; q++) { double m = .5 * (lo + hi); for (int k = 0; k < 3; k++) p[k] = cam[k] + d[k] * m; r = sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]); uv(p, r, &u, &v); if (r - 1 - height(T, n, u, v, L) * ex <= 0) hi = m; else lo = m; } t = hi; break; } lo = t; double st = h * .6, m1 = t * pa * 1.2, m2 = (tb - ta) / 260; if (m2 < m1) m1 = m2 > m1 * .5 ? m2 : m1; if (st < m1) st = m1; if (st < m2 && r - 1 > 0) st = st > m2 * .5 ? st : m2 * .5; t += st; } } }
            if (!hit && coh && prev > 0) sky_ = 1;
            if (hit) { prev = t; double p[3] = {cam[0] + d[0] * t, cam[1] + d[1] * t, cam[2] + d[2] * t}, r = sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]), u, v; uv(p, r, &u, &v); double cosl = sqrt(fmax(.0075, 1 - p[2] * p[2] / r / r)), g = t * pa / (2 * M_PI) / cosl; float L = log2(1 / (g * 256)); color(T, n, u, v, L + .35f, col);
                double N[3] = {p[0] / r, p[1] / r, p[2] / r}, E[3] = {-N[1] / cosl, N[0] / cosl, 0}, No[3] = {-N[2] * E[1], N[2] * E[0], N[0] * E[1] - N[1] * E[0]}; float sh = 1;
                if (hmax >= 1) { float Ld = L < 11 ? L : 11; double e = fmax(1.2 / (256 * pow(2, Ld)), g); float hx = height(T, n, u + e, v, Ld) - height(T, n, u - e, v, Ld), hy = height(T, n, u, v - e, Ld) - height(T, n, u, v + e, Ld); double q = ex * 1.25 / (2 * e * 2 * M_PI * cosl), sx = -hx * q, sy = -hy * q, ln = 1 / sqrt(1 + sx * sx + sy * sy); double li = (-.55 * sx + .5 * sy + .67) * ln; sh = 1 + 1.05f * (cl(0, 1.3f, li) - .67f) * (1 - .6f * space); }
                double day = N[0] * sun[0] + N[1] * sun[1] + N[2] * sun[2]; float dl = (1 - space) + space * (.24f + .98f * ss(-.3f, .7f, day)), rim = space * pow(1 - fabs(N[0] * d[0] + N[1] * d[1] + N[2] * d[2]), 3.2); float hz = (1 - space) * (1 - exp(-(t / (alt * 5.5 + .004)) * .62)); hz = hz * hz * .95f; float gr = .3f * col[0] + .59f * col[1] + .11f * col[2];
                for (int k = 0; k < 3; k++) { float q = gr + (col[k] - gr) * 1.18f; q = q / 255.f * sh * dl; q = q * 1.16f; q = q < 0 ? 0 : q; q = q / (1 + .16f * q); q = q + (q - .4f) * .12f; static const float H0[3] = {.77f, .86f, .95f}, A0[3] = {.36f, .62f, 1.f}; q += (H0[k] - q) * hz; q += A0[k] * rim * .85f * (.25f + .75f * ss(-.2f, .5f, day)); col[k] = cl(0, 1, q) * 255; } }
            else { double k0 = near - 1; float s = 1 - space; double el = (d[0] * cam[0] + d[1] * cam[1] + d[2] * cam[2]) / cr, hor = -sqrt(fmax(0, 1 - 1 / c2)); float up = cl(0, 1, (el - hor) * 2.4f); float sky[3] = {.77f - .52f * powf(up, .55f), .86f - .4f * powf(up, .6f), .95f - .15f * up}; double day = 0; { double t0 = -B, q[3] = {cam[0] + d[0] * t0, cam[1] + d[1] * t0, cam[2] + d[2] * t0}, m = 1 / near; day = (q[0] * sun[0] + q[1] * sun[1] + q[2] * sun[2]) * m; } float gl = B < 0 ? (exp(-k0 / .010) * .85 + exp(-k0 / .045) * .28) * (.12f + .88f * ss(-.35f, .45f, day)) : 0; static const float A1[3] = {.34f, .62f, 1.f}, S0[3] = {.008f, .012f, .028f};
                for (int k = 0; k < 3; k++) col[k] = cl(0, 1, s * sky[k] + space * (S0[k] + A1[k] * gl)) * 255;
                if (space > .5f && gl < .06f) { uint32_t hsh = (uint32_t)(floor((atan2(d[1], d[0]) + 4) * 420)) * 73856093u ^ (uint32_t)(floor((asin(d[2]) + 2) * 420)) * 19349663u; hsh ^= hsh >> 13; hsh *= 0x5bd1e995; hsh ^= hsh >> 15; if (hsh % 260 == 0) { double fx = (atan2(d[1], d[0]) + 4) * 420, fy = (asin(d[2]) + 2) * 420; fx -= floor(fx) + .5; fy -= floor(fy) + .5; float m = ((hsh >> 9) % 100) / 100.f, q = exp(-(fx * fx + fy * fy) * (26 + 40 * m)) * (.25f + .75f * m) * 255 * space; for (int k = 0; k < 3; k++) col[k] = cl(0, 255, col[k] + q); } } }
            uint8_t *o = out + 3 * ((size_t)y * W + x); for (int k = 0; k < 3; k++) o[k] = col[k]; } }
}
