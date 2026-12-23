/* Simulated-annealing placer for the free parts of a shrunk board (tools/shrink_esc.py base writes the model). 23 Dec 2026.
     clang -O3 -march=native -ffast-math -o pa place_anneal.c -lm ;  pa model.txt extra.txt out.txt secs seed [T0] [start.txt]
   Hard (weight grows to 60+/mm): courtyards apart, pads off foreign and own vias / tracks, holes, edge, keepouts. Soft: net
   length (minimum spanning tree), named pad-to-pad ties (decoupling, buck, bulk), free via ring round the QFN MCUs.
   extra.txt: W net weight | FACE ref F/B | ROT ref deg | TIE ref pad ref2|@x,y pad2|- weight hinge | KEEP face x0 y0 x1 y1 | RING mm w | FREEZE ref x y rot face
              | GROW ref mm (extra courtyard margin) */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { double x0, y0, x1, y1; int net, num; } Pad;
typedef struct { int face, rot, hb; double c[4], bk[4]; int np; Pad p[40]; } Pose;
typedef struct { char ref[12], val[40]; double x, y; int cur; Pose q[8]; int nn, net[34], qfn, faces, rots, frozen, cx; double grow, box[4]; int hasbox, nt, tie[40]; } Part;
typedef struct { int face; double r[4]; } Rect;
typedef struct { double x, y, r; int net; } Via;
typedef struct { int face; double x1, y1, x2, y2, w; int net; } Trk;
typedef struct { int a, pa, b, pb; double x, y, w, h; } Tie;
typedef struct { double x, y; } Pt;
static Part P[300]; static int nP; static Rect FR[600]; static int nR; static Pt HC[16]; static double HR[16]; static int nH;
static Via V[4000]; static int nV; static Trk K[4000]; static int nK; static Tie TI[600]; static int nT;
static char NN[600][40]; static double NW[600]; static int NM; static Pt FP[600][80]; static int nFP[600], clus[600];
static int np_[600]; static struct { int p, k; } NP[600][40]; static double NC_[600];
static double RS = 0.4, S = 40, WH = 1, RING = 0.75, RW = 6;
#define BN 100
static double FX[2000][4]; static int nFX;
static int *bv[BN][BN], nbv[BN][BN], *bk[2][BN][BN], nbk[2][BN][BN];
#define VG 200
static unsigned short vb[VG][VG]; static float vw[VG][VG]; static double VW = 0, vroom;   /* blockers per cell, value per cell (mm2 x weight), free value now */
static void stampr(const double *r, double g, int s) { double q = S / VG; int x0 = (int)ceil((r[0] - g) / q - .5), x1 = (int)floor((r[2] + g) / q - .5), y0 = (int)ceil((r[1] - g) / q - .5), y1 = (int)floor((r[3] + g) / q - .5);
  x0 = x0 < 0 ? 0 : x0; y0 = y0 < 0 ? 0 : y0; x1 = x1 >= VG ? VG - 1 : x1; y1 = y1 >= VG ? VG - 1 : y1;
  for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { if (s > 0) { if (!vb[y][x]++) vroom -= vw[y][x]; } else if (!--vb[y][x]) vroom += vw[y][x]; } }
static double mx(double a, double b) { return a > b ? a : b; } static double mn(double a, double b) { return a < b ? a : b; }
static int num(const char *s) { return strcmp(s, "MP") ? atoi(s) : 99; }
static int find(const char *r) { for (int i = 0; i < nP; i++) if (!strcmp(P[i].ref, r)) return i; return -1; }
static double rpd(const double *r, double x, double y) { double dx = mx(0, mx(r[0] - x, x - r[2])), dy = mx(0, mx(r[1] - y, y - r[3])); return sqrt(dx * dx + dy * dy); }
static double psd(double px, double py, const Trk *t) { double dx = t->x2 - t->x1, dy = t->y2 - t->y1, L = dx * dx + dy * dy, u = L > 0 ? ((px - t->x1) * dx + (py - t->y1) * dy) / L : 0; u = u < 0 ? 0 : u > 1 ? 1 : u; return hypot(px - t->x1 - u * dx, py - t->y1 - u * dy); }
static double rsd(const double *r, const Trk *t) {
  double a = mn(rpd(r, t->x1, t->y1), rpd(r, t->x2, t->y2)); a = mn(a, mn(mn(psd(r[0], r[1], t), psd(r[2], r[1], t)), mn(psd(r[0], r[3], t), psd(r[2], r[3], t))));
  double t0 = 0, t1 = 1, d[2] = {t->x2 - t->x1, t->y2 - t->y1}, o[2] = {t->x1, t->y1}; for (int k = 0; k < 2; k++) { if (fabs(d[k]) < 1e-9) { if (o[k] < r[k] || o[k] > r[k + 2]) return a; continue; } double u = (r[k] - o[k]) / d[k], v = (r[k + 2] - o[k]) / d[k]; if (u > v) { double z = u; u = v; v = z; } t0 = mx(t0, u); t1 = mn(t1, v); }
  return t0 <= t1 ? 0 : a; }
static double ov(const double *a, const double *b, double m) { double w = mn(a[2], b[2]) - mx(a[0], b[0]) + m, h = mn(a[3], b[3]) - mx(a[1], b[1]) + m; if (w <= 0 || h <= 0) return 0; return w * h * 0.6 + mn(w, h); }
static void cr(const Part *p, double *r) { const Pose *q = &p->q[p->cur]; r[0] = p->x + q->c[0]; r[1] = p->y + q->c[1]; r[2] = p->x + q->c[2]; r[3] = p->y + q->c[3]; }
static double hardc, ringc;
static double pairc(const Part *a, const double *ra, const Part *b) {
  double rb[4]; cr(b, rb); int fa = a->q[a->cur].face, fb = b->q[b->cur].face; double c = 0;
  if (fa == fb) { double o = ov(ra, rb, 0.02 + a->grow + b->grow); c += WH * o; hardc += o; }
  if (fa != fb) for (int s = 0; s < 2; s++) { const Part *u = s ? b : a; const double *ro = s ? ra : rb; const Pose *z = &u->q[u->cur]; if (z->hb) { double r[4] = {u->x + z->bk[0], u->y + z->bk[1], u->x + z->bk[2], u->y + z->bk[3]}; double o = ov(ro, r, 0); c += WH * o; hardc += o; } }
  if (a->qfn != b->qfn) { const Part *q = a->qfn ? a : b, *o = a->qfn ? b : a; const double *rq = a->qfn ? ra : rb, *ro = a->qfn ? rb : ra; double f = fa == fb ? RW : RW * 0.25;
    if (ro[0] < rq[2] + RING && ro[2] > rq[0] - RING && ro[1] < rq[3] + RING && ro[3] > rq[1] - RING) { const Pose *z = &o->q[o->cur]; double s = 0;
      for (int k = 0; k < z->np; k++) { double r[4] = {o->x + z->p[k].x0, o->y + z->p[k].y0, o->x + z->p[k].x1, o->y + z->p[k].y1};
        double dx = mx(0, mx(r[0] - rq[2], rq[0] - r[2])), dy = mx(0, mx(r[1] - rq[3], rq[1] - r[3])), d = sqrt(dx * dx + dy * dy); if (d < RING && (d > 0 || fa == fb)) s += RING - d; }
      c += f * s; ringc += f * s; } }
  return c; }
static double fixc(const Part *a, const double *ra) {
  double c = 0; const Pose *q = &a->q[a->cur]; int f = q->face; double g = a->grow * 0.5;
  for (int i = 0; i < nR; i++) if (FR[i].face == f) c += ov(ra, FR[i].r, 0.02 + g);
  if (q->hb) { double r[4] = {a->x + q->bk[0], a->y + q->bk[1], a->x + q->bk[2], a->y + q->bk[3]}; for (int i = 0; i < nR; i++) if (FR[i].face != f) c += ov(r, FR[i].r, 0); for (int i = 0; i < nK; i++) if (K[i].face != f) { double d = rsd(r, &K[i]) - K[i].w / 2; if (d < 0.05) c += .1 - d; } }
  for (int i = 0; i < nH; i++) { double d = rpd(ra, HC[i].x, HC[i].y); if (d < HR[i]) c += 2 * (HR[i] - d); }
  c += 3 * (mx(0, 0.52 - ra[0]) + mx(0, 0.52 - ra[1]) + mx(0, ra[2] - S + 0.52) + mx(0, ra[3] - S + 0.52));
  int bx0 = (int)(ra[0] / S * BN), bx1 = (int)(ra[2] / S * BN), by0 = (int)(ra[1] / S * BN), by1 = (int)(ra[3] / S * BN); bx0 = bx0 < 0 ? 0 : bx0; by0 = by0 < 0 ? 0 : by0; bx1 = bx1 > BN - 1 ? BN - 1 : bx1; by1 = by1 > BN - 1 ? BN - 1 : by1;
  static int sv[4000], sk[4000], st; st++;
  for (int by = by0; by <= by1; by++) for (int bx = bx0; bx <= bx1; bx++) {
    for (int i = 0; i < nbv[by][bx]; i++) { int v = bv[by][bx][i]; if (sv[v] == st) continue; sv[v] = st; for (int k = 0; k < q->np; k++) { const Pad *p = &q->p[k]; double r[4] = {a->x + p->x0, a->y + p->y0, a->x + p->x1, a->y + p->y1}; int same = p->net == V[v].net && p->net; if (same && (p->x1 - p->x0) * (p->y1 - p->y0) > 2.2) continue; double nd = same ? 0.04 : 0.20, d = rpd(r, V[v].x, V[v].y) - V[v].r; if (d < nd) c += (same ? 1.5 : 4) * (nd - d) + (same ? 0.1 : 0.4); } }
    for (int i = 0; i < nbk[f][by][bx]; i++) { int v = bk[f][by][bx][i]; if (sk[v] == st) continue; sk[v] = st; for (int k = 0; k < q->np; k++) { const Pad *p = &q->p[k]; if (p->net == K[v].net && p->net) continue; double r[4] = {a->x + p->x0, a->y + p->y0, a->x + p->x1, a->y + p->y1}; double d = rsd(r, &K[v]) - K[v].w / 2; if (d < 0.17) c += 4 * (0.17 - d) + 0.4; } } }
  hardc += c; return c * WH; }
static double netc(int n) {
  if (NW[n] == 0 || !np_[n]) return 0; Pt q[140]; int m = 0; double D[140]; int in[140];
  for (int i = 0; i < np_[n]; i++) { Part *p = &P[NP[n][i].p]; const Pad *d = &p->q[p->cur].p[NP[n][i].k]; q[m].x = p->x + (d->x0 + d->x1) / 2; q[m++].y = p->y + (d->y0 + d->y1) / 2; }
  int free_ = m; double tot = 0; for (int i = 0; i < m; i++) { in[i] = 0; D[i] = 1e9; }
  if (!nFP[n] || !clus[n]) for (int i = 0; i < nFP[n]; i++) { in[m] = 0; D[m] = 1e9; q[m++] = FP[n][i]; }
  int s = 0; if (nFP[n] && clus[n]) { for (int i = 0; i < free_; i++) for (int j = 0; j < nFP[n]; j++) D[i] = mn(D[i], fabs(q[i].x - FP[n][j].x) + fabs(q[i].y - FP[n][j].y)); s = -1; }
  else { in[0] = 1; for (int i = 1; i < m; i++) D[i] = fabs(q[i].x - q[0].x) + fabs(q[i].y - q[0].y); }
  for (int r = s < 0 ? 0 : 1; r < m; r++) { int b = -1; for (int i = 0; i < m; i++) if (!in[i] && (b < 0 || D[i] < D[b])) b = i; tot += D[b]; in[b] = 1; for (int i = 0; i < m; i++) if (!in[i]) D[i] = mn(D[i], fabs(q[i].x - q[b].x) + fabs(q[i].y - q[b].y)); }
  return tot * NW[n]; }
static void padpos(int p, int nm, double *x, double *y) { const Pose *q = &P[p].q[P[p].cur]; for (int k = 0; k < q->np; k++) if (q->p[k].num == nm) { *x = P[p].x + (q->p[k].x0 + q->p[k].x1) / 2; *y = P[p].y + (q->p[k].y0 + q->p[k].y1) / 2; return; } *x = P[p].x; *y = P[p].y; }
static double tiec(int t) { double x, y, u = TI[t].x, v = TI[t].y; padpos(TI[t].a, TI[t].pa, &x, &y); if (TI[t].b >= 0) padpos(TI[t].b, TI[t].pb, &u, &v); double d = hypot(x - u, y - v); return TI[t].w * d + (d > TI[t].h ? 8 * (d - TI[t].h) : 0); }
static double local(int i) { double r[4], c = 0; cr(&P[i], r); c += fixc(&P[i], r); for (int j = 0; j < nP; j++) if (j != i) c += pairc(&P[i], r, &P[j]); for (int t = 0; t < P[i].nt; t++) c += tiec(P[i].tie[t]); for (int k = 0; k < P[i].nn; k++) c += netc(P[i].net[k]); return c; }
static void stampp(const Part *p, int s) { if (!VW) return; const Pose *q = &p->q[p->cur]; for (int k = 0; k < q->np; k++) { double r[4] = {p->x + q->p[k].x0, p->y + q->p[k].y0, p->x + q->p[k].x1, p->y + q->p[k].y1}; stampr(r, 0.26, s); } }
static double rnd(void) { return rand() / (RAND_MAX + 1.0); }
static int ptok(const char *s) { return s[0] == 'F' ? 0 : 1; }
static double quarter(double v) { return round(v * 40) / 40; }
int main(int ac, char **av) {
  char ln[400], a[60], b[60], c2[60], d2[60]; FILE *f = fopen(av[1], "r"); double T0 = ac > 6 ? atof(av[6]) : 8, secs = atof(av[4]); srand(atoi(av[5])); for (int i = 0; i < 600; i++) NW[i] = 1;
  while (fgets(ln, 400, f)) { double r[6]; int n, m; char fc[4];
    if (sscanf(ln, "BOARD %lf", &S) == 1) continue;
    if (sscanf(ln, "CIRC %lf %lf %lf", r, r + 1, r + 2) == 3) { HC[nH].x = r[0]; HC[nH].y = r[1]; HR[nH++] = r[2]; }
    else if (sscanf(ln, "FIXC %3s %lf %lf %lf %lf", fc, r, r + 1, r + 2, r + 3) == 5) { FR[nR].face = ptok(fc); memcpy(FR[nR++].r, r, 32); }
    else if (sscanf(ln, "FPAD %lf %lf %lf %lf", r, r + 1, r + 2, r + 3) == 4) memcpy(FX[nFX++], r, 32);
    else if (sscanf(ln, "PIN %d %lf %lf", &n, r, r + 1) == 3) { if (nFP[n] < 80) { FP[n][nFP[n]].x = r[0]; FP[n][nFP[n]++].y = r[1]; } }
    else if (sscanf(ln, "OBV %lf %lf %lf %d", r, r + 1, r + 2, &n) == 4) { V[nV].x = r[0]; V[nV].y = r[1]; V[nV].r = r[2]; V[nV++].net = n; }
    else if (sscanf(ln, "OBT %3s %lf %lf %lf %lf %lf %d", fc, r, r + 1, r + 2, r + 3, r + 4, &n) == 7) { Trk t = {ptok(fc), r[0], r[1], r[2], r[3], r[4], n}; K[nK++] = t; }
    else if (sscanf(ln, "PART %11s %39s %lf %lf %lf %3s", a, b, r, r + 1, r + 2, fc) == 6) { Part *p = &P[nP++]; memset(p, 0, sizeof *p); strcpy(p->ref, a); strcpy(p->val, b); p->x = r[0]; p->y = r[1]; p->cur = ptok(fc) * 4 + ((int)(r[2] / 90 + 0.5)) % 4; p->qfn = !strncmp(b, "AT32", 4); p->faces = 3; p->rots = 15; for (int k = 0; k < 8; k++) p->q[k].face = k / 4, p->q[k].rot = k % 4 * 90; }
    else if (sscanf(ln, "POSE %3s %d %lf %lf %lf %lf", fc, &m, r, r + 1, r + 2, r + 3) == 6) { Part *p = &P[nP - 1]; p->cx = ptok(fc) * 4 + m / 90; memcpy(p->q[p->cx].c, r, 32); }
    else if (sscanf(ln, "BACK %lf %lf %lf %lf", r, r + 1, r + 2, r + 3) == 4) { Pose *q = &P[nP - 1].q[P[nP - 1].cx]; q->hb = 1; memcpy(q->bk, r, 32); }
    else if (sscanf(ln, "PAD %s %d %lf %lf %lf %lf", a, &n, r, r + 1, r + 2, r + 3) == 6) { Pose *q = &P[nP - 1].q[P[nP - 1].cx]; if (q->np < 40) { Pad d = {r[0], r[1], r[2], r[3], n, num(a)}; q->p[q->np++] = d; } }
    else if (sscanf(ln, "NET %d %39s", &n, a) == 2) { strcpy(NN[n], a); if (n > NM) NM = n; } }
  fclose(f); for (int n = 1; n <= NM; n++) if (!strcmp(NN[n], "GND") || !strcmp(NN[n], "VBAT") || !strcmp(NN[n], "3V3_ESC")) NW[n] = 0; else if (strstr(NN[n], "_PH_") || strstr(NN[n], "VDRV")) clus[n] = 1;
  if (getenv("PA_R")) RS = atof(getenv("PA_R"));
  if (strcmp(av[2], "-")) { f = fopen(av[2], "r"); while (fgets(ln, 400, f)) { double w, h, r[4]; int p; char fc[4]; if (ln[0] == '#') continue;
    if (sscanf(ln, "W %s %lf", a, &w) == 2) { for (int n = 1; n <= NM; n++) if (!strcmp(NN[n], a) || (a[0] == '*' && strstr(NN[n], a + 1))) NW[n] = w; }
    else if (sscanf(ln, "FACE %s %s", a, fc) == 2) { p = find(a); if (p >= 0) { P[p].faces = fc[0] == 'F' ? 1 : 2; if (P[p].cur / 4 != ptok(fc)) P[p].cur = P[p].cur % 4 + 4 * ptok(fc); } }
    else if (sscanf(ln, "ROT %s %lf", a, &w) == 2) { p = find(a); P[p].rots = 1 << ((int)w / 90); P[p].cur = P[p].cur / 4 * 4 + (int)w / 90; }
    else if (sscanf(ln, "GROW %s %lf", a, &w) == 2) { p = find(a); if (p >= 0) P[p].grow = w; }
    else if (sscanf(ln, "VIAROOM %lf", &VW) == 1) ;
    else if (sscanf(ln, "RING %lf %lf", &RING, &RW) == 2) ;
    else if (sscanf(ln, "KEEP %3s %lf %lf %lf %lf", fc, r, r + 1, r + 2, r + 3) == 5) { FR[nR].face = ptok(fc); memcpy(FR[nR++].r, r, 32); }
    else if (sscanf(ln, "BOX %s %lf %lf %lf %lf %3s", a, r, r + 1, r + 2, r + 3, fc) == 6) { p = find(a); memcpy(P[p].box, r, 32); P[p].hasbox = 1; P[p].x = (r[0] + r[2]) / 2; P[p].y = (r[1] + r[3]) / 2; P[p].faces = fc[0] == 'F' ? 1 : 2; P[p].cur = P[p].cur % 4 + 4 * ptok(fc); }
    else if (sscanf(ln, "FREEZE %s %lf %lf %lf %3s", a, r, r + 1, r + 2, fc) == 5) { p = find(a); P[p].x = r[0]; P[p].y = r[1]; P[p].cur = ptok(fc) * 4 + (int)r[2] / 90; P[p].frozen = 1; }
    else if (sscanf(ln, "TIE %s %s %s %s %lf %lf", a, b, c2, d2, &w, &h) == 6) { Tie t = {find(a), num(b), -1, 0, 0, 0, w, h}; if (c2[0] == '@') sscanf(c2 + 1, "%lf,%lf", &t.x, &t.y); else { t.b = find(c2); t.pb = num(d2); if (t.b < 0) { fprintf(stderr, "tie to unknown %s\n", ln); continue; } } if (t.a < 0) { fprintf(stderr, "tie from unknown %s\n", ln); continue; } P[t.a].tie[P[t.a].nt++] = nT; if (t.b >= 0) P[t.b].tie[P[t.b].nt++] = nT; TI[nT++] = t; } } fclose(f); }
  if (ac > 7) { f = fopen(av[7], "r"); while (fgets(ln, 400, f)) { double x, y, r; char fc[4]; if (sscanf(ln, "PLACE %s %lf %lf %lf %3s", a, &x, &y, &r, fc) == 5) { int p = find(a); if (p >= 0 && !P[p].frozen) { P[p].x = x; P[p].y = y; P[p].cur = ptok(fc) * 4 + (int)(r / 90 + .5) % 4; } } } fclose(f); }
  for (int i = 0; i < nP; i++) { Pose *q = &P[i].q[0]; for (int k = 0; k < q->np; k++) { int n = q->p[k].net, s = 0; if (!n) continue; for (int j = 0; j < P[i].nn; j++) s |= P[i].net[j] == n; if (!s && NW[n] > 0) P[i].net[P[i].nn++] = n; if (np_[n] < 40) { NP[n][np_[n]].p = i; NP[n][np_[n]++].k = k; } } }
  for (int pass = 0; pass < 2; pass++) { for (int y = 0; y < BN; y++) for (int x = 0; x < BN; x++) { if (pass) { bv[y][x] = malloc(4 * nbv[y][x] + 4); for (int k = 0; k < 2; k++) bk[k][y][x] = malloc(4 * nbk[k][y][x] + 4), nbk[k][y][x] = 0; nbv[y][x] = 0; }
      double r[4] = {x * S / BN - 0.3, y * S / BN - 0.3, (x + 1) * S / BN + 0.3, (y + 1) * S / BN + 0.3};
      for (int i = 0; i < nV; i++) if (rpd(r, V[i].x, V[i].y) < V[i].r) { if (pass) bv[y][x][nbv[y][x]] = i; nbv[y][x]++; }
      for (int i = 0; i < nK; i++) if (rsd(r, &K[i]) < K[i].w / 2) { int k = K[i].face; if (pass) bk[k][y][x][nbk[k][y][x]] = i; nbk[k][y][x]++; } } }
  if (VW) { double q = S / VG; for (int y = 0; y < VG; y++) for (int x = 0; x < VG; x++) { double px = (x + .5) * q, py = (y + .5) * q, w = 1; int bl = 0; for (int i = 0; i < nH; i++) { double d = hypot(px - HC[i].x, py - HC[i].y); if (d < 1.6 + .5) bl = 1; else if (d < 4.2) w = mn(w, .15); }
      double e = mn(mn(px, py), mn(S - px, S - py)); if (e < .5) bl = 1; else if (e < 1.2) w *= .3;
      for (int i = 0; i < nV && !bl; i++) bl = hypot(px - V[i].x, py - V[i].y) < V[i].r + .175 + .2; for (int i = 0; i < nK && !bl; i++) bl = psd(px, py, &K[i]) < K[i].w / 2 + .175 + .12; vw[y][x] = w * q * q; vb[y][x] = bl; if (!bl) vroom += vw[y][x]; }
    for (int i = 0; i < nFX; i++) stampr(FX[i], .26, 1); double v0 = vroom; for (int i = 0; i < nP; i++) stampp(&P[i], 1); printf("via room: fixed %.0f, start %.0f mm2 (weighted)\n", v0, vroom); }
  int mv[300], nm = 0; for (int i = 0; i < nP; i++) if (!P[i].frozen) mv[nm++] = i;
  struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0); double fr = 0, T = T0; long it = 0, acc = 0; static Part *B; (void)B;
  for (;; it++) {
    if (it % 2000 == 0) { clock_gettime(CLOCK_MONOTONIC, &t1); fr = (t1.tv_sec - t0.tv_sec + (t1.tv_nsec - t0.tv_nsec) * 1e-9) / secs; if (fr >= 1) break; T = T0 * pow(0.012 / T0, fr); WH = getenv("PA_W") ? 90 : 2 * pow(45, mn(1, fr * 1.25)); }
    int i = mv[(int)(rnd() * nm)], j = -1; Part *p = &P[i]; double x = p->x, y = p->y, x2 = 0, y2 = 0; int cu = p->cur, cu2 = 0; double u = rnd(), R = 0.05 + (S * RS) * pow(1 - fr, 2.5);
    double c0 = local(i), c1, vr0 = vroom; 
    if (u < 0.12) { do j = mv[(int)(rnd() * nm)]; while (j == i); Part *q = &P[j]; if ((hypot(q->x - x, q->y - y) > R * 2 + 3) || !(p->faces >> (q->cur / 4) & 1) || !(q->faces >> (cu / 4) & 1) || p->hasbox || q->hasbox) continue; }
    stampp(p, -1);
    if (j >= 0) { Part *q = &P[j]; stampp(q, -1); x2 = q->x; y2 = q->y; cu2 = q->cur; int k1 = rnd() < 0.5 && (p->rots >> (cu2 % 4) & 1) ? cu2 % 4 : cu % 4, k2 = rnd() < 0.5 && (q->rots >> (cu % 4) & 1) ? cu % 4 : cu2 % 4;
      p->x = x2; p->y = y2; p->cur = cu2 / 4 * 4 + k1; c1 = local(i); double c3 = local(j); q->x = x; q->y = y; q->cur = cu / 4 * 4 + k2; double c4 = local(j); c1 += c4 - c3; stampp(q, 1); }
    else { if (u < 0.27) { int k; do k = rand() % 8; while (!(p->faces >> (k / 4) & 1) || !(p->rots >> (k % 4) & 1)); p->cur = k; if (rnd() < 0.5) { p->x = quarter(x + (rnd() - .5) * R); p->y = quarter(y + (rnd() - .5) * R); } }
      else if (u < 0.6 && nT && p->nt && fr < .8) { Tie *t = &TI[p->tie[(int)(rnd() * p->nt)]]; double ux = t->x, uy = t->y; int o = t->a == i ? t->b : t->a; if (o >= 0) padpos(o, t->a == i ? t->pb : t->pa, &ux, &uy); p->x = quarter(ux + (rnd() - .5) * 5); p->y = quarter(uy + (rnd() - .5) * 5); }
      else { double g = rnd(); if (g < 0.7) p->x = quarter(x + (rnd() - .5) * 2 * R); if (g > 0.3) p->y = quarter(y + (rnd() - .5) * 2 * R); }
      p->x = mx(0.5, mn(S - 0.5, p->x)); p->y = mx(0.5, mn(S - 0.5, p->y)); if (p->hasbox) { p->x = mx(p->box[0], mn(p->box[2], p->x)); p->y = mx(p->box[1], mn(p->box[3], p->y)); } c1 = local(i); }
    stampp(p, 1); c1 += VW * (vr0 - vroom);
    if (c1 <= c0 || rnd() < exp((c0 - c1) / T)) acc++; else { stampp(p, -1); if (j >= 0) stampp(&P[j], -1); p->x = x; p->y = y; p->cur = cu; stampp(p, 1); if (j >= 0) { P[j].x = x2; P[j].y = y2; P[j].cur = cu2; stampp(&P[j], 1); } } }
  double wl = 0, tie = 0, ho = 0; ringc = 0; for (int n = 1; n <= NM; n++) wl += netc(n); for (int t = 0; t < nT; t++) tie += tiec(t);
  f = fopen(av[3], "w"); for (int i = 0; i < nP; i++) { double r[4]; hardc = 0; cr(&P[i], r); fixc(&P[i], r); double h1 = hardc; for (int j = 0; j < nP; j++) if (j != i) pairc(&P[i], r, &P[j]); ho += h1 + (hardc - h1) / 2; fprintf(f, "PLACE %s %.4f %.4f %d %s\n", P[i].ref, P[i].x, P[i].y, P[i].q[P[i].cur].rot, P[i].cur / 4 ? "B" : "F"); if (hardc > 0.05) printf("  bad %s %s %.2f (fixed %.2f)\n", P[i].ref, P[i].val, hardc, h1); }
  double sc = wl + tie + ringc / 2 + 60 * ho - VW * vroom; fprintf(f, "SCORE %.1f wl %.1f tie %.1f ring %.1f hard %.3f\n", sc, wl, tie, ringc / 2, ho); fclose(f); printf("seed %s its %.1fM acc %.1fM SCORE %.1f wl %.1f tie %.1f ring %.1f hard %.3f viaroom %.0f\n", av[5], it / 1e6, acc / 1e6, sc, wl, tie, ringc / 2, ho, vroom); return 0; }
