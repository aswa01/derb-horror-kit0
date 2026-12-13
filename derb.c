/* Per-pixel compositing kernels for the "Derb Al Modlim" horror kit. */
#include <stdint.h>
#include <math.h>

static inline float clampf(float v, float a, float b) { return v < a ? a : (v > b ? b : v); }
static inline int wrapi(int v, int n) { v %= n; return v < 0 ? v + n : v; }

/* Linear-light scene composite + fog + bloom + tone map + grade -> uint8 RGB.
   P: 0 k, 1 arch, 2 win, 3 vf, 4 vn, 5 gain, 6 expo, 7 s1, 8 s2,
      9-11 far fig col, 12-14 far rim col, 15-17 near fig col, 18-20 near rim col,
      21-23 warm, 24-26 fog col, 27-29 lantern body col, 30-32 shadow grade,
      33 lantern emissive gain, 34 fog scatter gain, 35 bloom gain, 36 dust gain */
void scene_pass(int W, int H,
                const float *B1, const float *B2, const float *BEa, const float *BEw,
                const float *LA, const float *LG,
                const float *AF, const float *RF, const float *AN, const float *RN, const float *EN,
                const float *WF, const float *N1, const float *N2, const float *GS, const float *GB,
                const uint8_t *DU, const float *P, uint8_t *out)
{
    const float k = P[0], arch = P[1], win = P[2], vf = P[3], vn = P[4], gain = P[5], expo = P[6];
    const int s1 = (int)P[7], s2 = (int)P[8];
    const float *fcF = P + 9, *rmF = P + 12, *fcN = P + 15, *rmN = P + 18;
    const float *warm = P + 21, *fogc = P + 24, *lb = P + 27, *gr = P + 30;
    const float le = P[33] * k, fs = P[34] * k, bl = P[35] * k, dg = P[36] / 255.f;
    const int st1 = wrapi(-s1, W), st2 = wrapi(-s2, W);
    for (int y = 0; y < H; y++) {
        const int row = y * W;
        int x1 = st1, x2 = st2;
        for (int x = 0; x < W; x++) {
            const int p = row + x;
            float n = 0.55f + 0.30f * N1[row + x1] + 0.15f * N2[row + x2];
            if (++x1 >= W) x1 = 0;
            if (++x2 >= W) x2 = 0;
            n = clampf(n, 0.f, 1.f);
            const float al = WF[p] * n;
            const float la = LA[p], lg = LG[p] * le;
            const float af = AF[p] * vf, rf = RF[p] * vf, an = AN[p] * vn, rn = RN[p] * vn;
            const float gs = GS[p] * fs, add = GB[p] * bl + (DU ? DU[p] * dg : 0.f);
            float d[3];
            for (int c = 0; c < 3; c++) {
                const int q = 3 * p + c;
                float v = B1[q] + k * B2[q] + arch * BEa[q] + win * BEw[q];
                v = v * (1.f - la) + la * lb[c] + lg * warm[c];
                v = v * (1.f - af) + af * fcF[c] + rf * rmF[c];
                v = v * (1.f - an) + an * fcN[c] + rn * rmN[c] + vn * EN[q];
                const float fc = fogc[c] + gs * warm[c];
                v += al * (fc - v);
                v += add * warm[c];
                v *= gain;
                d[c] = 1.f - expf(-v * expo);
            }
            float l = (d[0] + d[1] + d[2]) * (1.f / 3.f);
            float t = 1.f - l;
            t = t * t * t;
            for (int c = 0; c < 3; c++)
                out[3 * p + c] = (uint8_t)clampf((d[c] + t * gr[c]) * 255.f + 0.5f, 0.f, 255.f);
        }
    }
}

/* Vignette (multiply) + film grain (add) on a uint8 RGB frame, in place. */
void post_pass(int W, int H, uint8_t *img, const uint8_t *vig, const int8_t *grain,
               int GW, int GH, int ox, int oy, float gamt)
{
    for (int y = 0; y < H; y++) {
        const int8_t *grw = grain + ((y + oy) % GH) * GW;
        int gx = ox % GW;
        for (int x = 0; x < W; x++) {
            const int p = y * W + x;
            const float vg = vig[p] * (1.f / 255.f);
            const float g = grw[gx] * gamt;
            if (++gx >= GW) gx = 0;
            for (int c = 0; c < 3; c++) {
                const float o = img[3 * p + c] * vg + g + 0.5f;
                img[3 * p + c] = (uint8_t)clampf(o, 0.f, 255.f);
            }
        }
    }
}

/* Seamless drifting fog layer on black (for Screen blend). */
void fog_pass(int W, int H, const float *A, const float *B, const float *A2, const float *B2,
              const float *prof, float c1, float sn1, float c2, float sn2, int sh1, int sh2,
              float r, float g, float b, float amp, uint8_t *out)
{
    const int st1 = wrapi(-sh1, W), st2 = wrapi(-sh2, W);
    for (int y = 0; y < H; y++) {
        const int row = y * W;
        const float pr = prof[y] * amp * 255.f;
        int x1 = st1, x2 = st2;
        for (int x = 0; x < W; x++) {
            const float n1 = A[row + x1] * c1 + B[row + x1] * sn1;
            const float n2 = A2[row + x2] * c2 + B2[row + x2] * sn2;
            if (++x1 >= W) x1 = 0;
            if (++x2 >= W) x2 = 0;
            float u = 0.5f + 0.24f * n1 + 0.12f * n2 - 0.12f;   /* soft mapping: few hard edges */
            u = clampf(u, 0.f, 1.f);
            u = u * u * (3.f - 2.f * u);
            const float a = u * pr;
            uint8_t *o = out + 3 * (row + x);
            o[0] = (uint8_t)clampf(a * r + 0.5f, 0.f, 255.f);
            o[1] = (uint8_t)clampf(a * g + 0.5f, 0.f, 255.f);
            o[2] = (uint8_t)clampf(a * b + 0.5f, 0.f, 255.f);
        }
    }
}
