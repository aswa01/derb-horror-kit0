/* Per-pixel kernels for the style versions of «عيشة قنديشة» (paper, ink, comic, pixel, silent film).
   Build: gcc -O3 -march=native -ffast-math -shared -fPIC -o styles/libstyles.so styles/styles.c -lm */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

static inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
static inline uint8_t u8(float x) { return (uint8_t)clampf(x + 0.5f, 0.f, 255.f); }

/* Bilinear sample of a wrapping 8-bit texture. */
static inline float tex_bl(const uint8_t *tex, int TW, int TH, float u, float v)
{
    float fu = floorf(u), fv = floorf(v);
    float au = u - fu, av = v - fv;
    int x0 = ((int)fu) % TW, y0 = ((int)fv) % TH;
    if (x0 < 0) x0 += TW;
    if (y0 < 0) y0 += TH;
    int x1 = x0 + 1 == TW ? 0 : x0 + 1, y1 = y0 + 1 == TH ? 0 : y0 + 1;
    const uint8_t *r0 = tex + (size_t)y0 * TW, *r1 = tex + (size_t)y1 * TW;
    float a = r0[x0] + (r0[x1] - r0[x0]) * au;
    float b = r1[x0] + (r1[x1] - r1[x0]) * au;
    return a + (b - a) * av;
}

/* Composite one cut-paper layer onto an RGB canvas.
   layer: cairo ARGB32 (premultiplied, bytes B,G,R,A). shadow: blurred, shifted alpha of this layer (or NULL),
   darkens the canvas by sk before the layer goes on. The paper texture (128 = neutral) is mapped with
   u = ta*x + tbx, v = ta*y + tby and scales the layer colour by 1 + tk*(tex-128)/128.
   ek: light catching the cut edge, found where the layer is opaque but its neighbour at (x-ex, y-ey) is not. */
void paper_layer(int W, int H, uint8_t *canvas, const uint8_t *layer, const uint8_t *shadow, float sk,
                 const uint8_t *tex, int TW, int TH, float ta, float tbx, float tby, float tk,
                 float ek, int ex, int ey)
{
    for (int y = 0; y < H; y++) {
        float v = ta * y + tby;
        for (int x = 0; x < W; x++) {
            size_t i = (size_t)y * W + x;
            uint8_t *c = canvas + i * 3;
            float r = c[0], g = c[1], b = c[2];
            if (shadow) {
                float s = 1.f - sk * shadow[i] * (1.f / 255.f);
                r *= s; g *= s; b *= s;
            }
            const uint8_t *L = layer + i * 4;
            float a = L[3] * (1.f / 255.f);
            if (a > 0.f) {
                float tx = 1.f + tk * (tex_bl(tex, TW, TH, ta * x + tbx, v) - 128.f) * (1.f / 128.f);
                float lr = L[2] * tx, lg = L[1] * tx, lb = L[0] * tx;
                if (ek > 0.f) {
                    int xx = x - ex, yy = y - ey;
                    float an = 0.f;
                    if (xx >= 0 && yy >= 0 && xx < W && yy < H) an = layer[((size_t)yy * W + xx) * 4 + 3] * (1.f / 255.f);
                    float e = a - an;
                    if (e > 0.f) {
                        float h = ek * e * 255.f;
                        lr += h; lg += h; lb += h;
                    }
                }
                r = r * (1.f - a) + lr;
                g = g * (1.f - a) + lg;
                b = b * (1.f - a) + lb;
            }
            c[0] = u8(r); c[1] = u8(g); c[2] = u8(b);
        }
    }
}

/* Ink and wash drawing.
   V: ink density 0..255 (0 = bare paper). Vb, Vbb: V blurred a little and a lot (pigment pools at wash edges).
   red: 0..255 how much of the wash is red ink. line: outline strength. h1..h3: hatching textures (TW wide) read at
   offsets (ox, oy) and switched on where V passes t1..t3. paper: RGB. ks = {wash, hatch, line} strengths. */
void ink_compose(int W, int H, const uint8_t *V, const uint8_t *Vb, const uint8_t *Vbb, const uint8_t *red, const uint8_t *line,
                 const uint8_t *h1, const uint8_t *h2, const uint8_t *h3, int TW, const int *ox, const int *oy,
                 const uint8_t *paper, uint8_t *out, const float *ks, const float *th,
                 const float *wash_col, const float *red_col, const float *ink_col)
{
    const float k255 = 1.f / 255.f;
    for (int y = 0; y < H; y++) {
        const uint8_t *r1 = h1 + (size_t)(y + oy[0]) * TW + ox[0];
        const uint8_t *r2 = h2 + (size_t)(y + oy[1]) * TW + ox[1];
        const uint8_t *r3 = h3 + (size_t)(y + oy[2]) * TW + ox[2];
        for (int x = 0; x < W; x++) {
            size_t i = (size_t)y * W + x;
            float v = V[i] * k255, vb = Vb[i] * k255, vbb = Vbb[i] * k255;
            float pool = vb - vbb;
            if (pool < 0.f) pool = 0.f;
            float dw = ks[0] * clampf(vb * 0.85f + pool * 0.9f, 0.f, 1.f);
            float s1 = clampf((v - th[0]) * 20.f, 0.f, 1.f), s2 = clampf((v - th[1]) * 20.f, 0.f, 1.f), s3 = clampf((v - th[2]) * 20.f, 0.f, 1.f);
            float dh = 1.f - (1.f - r1[x] * k255 * s1) * (1.f - r2[x] * k255 * s2) * (1.f - r3[x] * k255 * s3);
            dh *= ks[1];
            float dl = line[i] * k255 * ks[2];
            float dk = 1.f - (1.f - dh) * (1.f - dl);
            float rr = red[i] * k255;
            const uint8_t *p = paper + i * 3;
            uint8_t *o = out + i * 3;
            for (int c = 0; c < 3; c++) {
                float wc = wash_col[c] + (red_col[c] - wash_col[c]) * rr;
                float pc = p[c] * (1.f - dw + dw * wc);
                o[c] = u8(pc * (1.f - dk) + ink_col[c] * 255.f * dk);
            }
        }
    }
}
