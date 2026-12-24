/* Negotiated-congestion router (PathFinder, McMurchie & Ebeling 1995) for the last opens of a BC46 board.
     clang -O3 -o nego nego.c -lm ;  nego in.txt out.txt [seconds] [seed] [present-price cap] [history step]
   Input: tools/nego_extract.py. 0.05 mm grid, NL signal layers, 45-degree A*. Starts from the existing board: only the
   open nets and the nets they collide with are routed again. Nets may overlap while routing; each round the price
   of a shared cell rises (present price and history), so nets move apart until none share. Conflicts are decided by
   exact geometry between copper items, not by the grid. Fixed copper is never crossed at any price.
   Rules (mm): track 0.10 outer / 0.15 inner, clearance 0.10 outer / 0.15 inner, 0.15 for power nets, hole to copper
   0.25, hole to hole 0.25, via 0.35 / 0.20, copper to edge 0.30, component PTH hole to copper 0.30; no via in a pad. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifndef G
#define G 0.05
#endif
#ifndef BW
#define BW 46                    /* board side, mm (tools/nego.py sets BW and NL from the board) */
#endif
#define NX ((int)(BW / G + 0.5) + 1)
#define NY NX
#define NC (NX * NY)
#ifndef NL
#define NL 4                     /* signal layers, outer ones first and last */
#endif
#define NK 3
#define NV 3                     /* HDI 1+N+1: via kind 0 = laser F to layer 1, 1 = buried layer 1 to NL-2, 2 = laser layer NL-2 to B */
#define NM (NL + NV)
static const int VLO[NV] = {0, 1, NL - 2}, VHI[NV] = {1, NL - 2, NL - 1};
static const double VD[NV] = {0.25, 0.35, 0.25}, VH[NV] = {0.10, 0.20, 0.10}, VC[NV] = {0.4, 1.0, 0.4};
#define INSP(v, l) ((l) >= VLO[v] && (l) <= VHI[v])
#define EPS 1e-4
#define OFFM 0.003
#define MULTI 65535
typedef struct { int type, net, lay, fixed, term, np; double w, x1, y1, x2, y2, drill, *px, *py, bx0, by0, bx1, by1; } Item;
typedef struct { char name[48]; int id, mov, kind, plane, todo, nterm, open, dirty; int *st; int nst, cst; Item *it; int nit, cit; int fails; } Net;
static Item *F; static int nF, cF;
static Net N[2000]; static int nN; static int byid[70000], nolay[70000];
static uint16_t *own[NK][NM]; static uint8_t *occ[NK][NM]; static uint32_t *ep[NK][NM]; static uint32_t epoch;
static float *hist[NM], *soft; static double pres; static int hard, diag;
static const double TW[NK][2] = {{0.10, 0.15}, {0.10, 0.15}, {0.30, 0.30}}, CL[NK][2] = {{0.10, 0.15}, {0.15, 0.15}, {0.15, 0.15}};
#define OUTER(l) ((l) == 0 || (l) == NL - 1)
#define TWD(k, l) TW[k][!OUTER(l)]
#define CLR(k, l) CL[k][!OUTER(l)]
static double VIAD = 0.35, VIAH = 0.20;
static double mx(double a, double b) { return a > b ? a : b; }
static double mn(double a, double b) { return a < b ? a : b; }
static double psd(double px, double py, double x1, double y1, double x2, double y2) {
  double dx = x2 - x1, dy = y2 - y1, L = dx * dx + dy * dy, t = L > 0 ? ((px - x1) * dx + (py - y1) * dy) / L : 0;
  t = t < 0 ? 0 : t > 1 ? 1 : t; return hypot(px - x1 - t * dx, py - y1 - t * dy); }
static double ssd(const Item *a, const Item *b) {
  double d1x = a->x2 - a->x1, d1y = a->y2 - a->y1, d2x = b->x2 - b->x1, d2y = b->y2 - b->y1, den = d1x * d2y - d1y * d2x;
  if (fabs(den) > 1e-12) { double s = ((b->x1 - a->x1) * d2y - (b->y1 - a->y1) * d2x) / den, t = ((b->x1 - a->x1) * d1y - (b->y1 - a->y1) * d1x) / den;
    if (s >= 0 && s <= 1 && t >= 0 && t <= 1) return 0; }
  return mn(mn(psd(a->x1, a->y1, b->x1, b->y1, b->x2, b->y2), psd(a->x2, a->y2, b->x1, b->y1, b->x2, b->y2)),
            mn(psd(b->x1, b->y1, a->x1, a->y1, a->x2, a->y2), psd(b->x2, b->y2, a->x1, a->y1, a->x2, a->y2))); }
/* distance from a point to an item's centre line (S, V) or polygon (P: 0 inside) */
static double idist(const Item *a, double x, double y) {
  if (a->type != 'P') return psd(x, y, a->x1, a->y1, a->x2, a->y2);
  int in = 0; double d = 1e9;
  for (int i = 0, j = a->np - 1; i < a->np; j = i++) {
    if ((a->py[i] > y) != (a->py[j] > y) && x < (a->px[j] - a->px[i]) * (y - a->py[i]) / (a->py[j] - a->py[i]) + a->px[i]) in = !in;
    d = mn(d, psd(x, y, a->px[j], a->py[j], a->px[i], a->py[i])); }
  return in ? -d : d; }
static void bbox(Item *a) {
  if (a->type == 'P') { a->bx0 = a->by0 = 1e9; a->bx1 = a->by1 = -1e9;
    for (int i = 0; i < a->np; i++) { a->bx0 = mn(a->bx0, a->px[i]); a->bx1 = mx(a->bx1, a->px[i]); a->by0 = mn(a->by0, a->py[i]); a->by1 = mx(a->by1, a->py[i]); } }
  else { a->bx0 = mn(a->x1, a->x2); a->bx1 = mx(a->x1, a->x2); a->by0 = mn(a->y1, a->y2); a->by1 = mx(a->y1, a->y2); } }
#define SCAN(a, r) int gx0 = (int)mx(0, ceil(((a)->bx0 - (r)) / G)), gx1 = (int)mn(NX - 1, floor(((a)->bx1 + (r)) / G)); \
  int gy0 = (int)mx(0, ceil(((a)->by0 - (r)) / G)), gy1 = (int)mn(NY - 1, floor(((a)->by1 + (r)) / G)); \
  for (int gy = gy0; gy <= gy1; gy++) for (int gx = gx0; gx <= gx1; gx++)
static void fixmark(uint16_t *m, const Item *a, double thr, int net) {
  if (thr <= 0) return;
  SCAN(a, thr) if (idist(a, gx * G, gy * G) < thr - EPS) { uint16_t *c = m + gy * NX + gx; *c = *c == 0 || *c == net ? net : MULTI; } }
/* needed distance from an item's centre line / polygon edge to a track centre (map 0..3) or via centre (map 4) of kind k */
static double need(const Item *a, int k, int map, int kn) {
  double half = a->type == 'P' ? 0 : a->w / 2, off = a->fixed ? OFFM : 0;
  if (map < NL) {
    double c = mx(CLR(k, map), CLR(kn, map)), r = half + c + TWD(k, map) / 2;
    if (a->type == 'V' && a->lay >= 0 && !INSP(a->lay, map)) return 0;
    if (a->type == 'V' && a->lay != 0 && a->lay != 2) r = mx(r, a->drill / 2 + 0.25 + TWD(k, map) / 2);
    return r + off; }
  double r; int v = map - NL;
  if (a->type == 'V' && a->lay < 0) r = mx(mx(half + VH[v] / 2 + 0.25, a->drill / 2 + VD[v] / 2 + 0.25), half + VD[v] / 2 + 0.15);
  else if (a->type == 'V') { int w = a->lay; if (VHI[v] < VLO[w] || VHI[w] < VLO[v]) return 0; r = v == w && v == 1 ? mx(half + VH[v] / 2 + 0.25, half + VD[v] / 2 + 0.15) : half + VD[v] / 2 + 0.15; }
  else { if (!INSP(v, a->lay)) return 0; double c = mx(CLR(k, a->lay), CLR(kn, a->lay)); r = half + VD[v] / 2 + c; if (v == 1) r = mx(r, half + VH[v] / 2 + 0.25); }
  return r + off; }
static void addst(Net *n, int m, int c) { if (n->nst == n->cst) n->st = realloc(n->st, (n->cst = n->cst * 2 + 4096) * 4); n->st[n->nst++] = m * NC + c; }
static void stamp(Net *n) {
  epoch++; n->nst = 0;
  for (int i = 0; i < n->nit; i++) for (int k = 0; k < NK; k++) for (int m = 0; m < NM; m++) {
    Item *a = &n->it[i];
    if (m < NL && a->type == 'S' && a->lay != m) continue;
    double r = need(a, k, m, n->kind); if (r <= 0) continue; uint32_t *e = ep[k][m]; uint8_t *o = occ[k][m];
    SCAN(a, r) { int c = gy * NX + gx; if (e[c] == epoch) continue;
      if (idist(a, gx * G, gy * G) < r - EPS) { e[c] = epoch; o[c]++; addst(n, k * NM + m, c); } } } }
static void unstamp(Net *n) { for (int i = 0; i < n->nst; i++) { int m = n->st[i] / NC, c = n->st[i] % NC; occ[m / NM][m % NM][c]--; } n->nst = 0; }
static void additem(Net *n, Item a) { if (n->nit == n->cit) n->it = realloc(n->it, (n->cit = n->cit * 2 + 32) * sizeof(Item)); bbox(&a); n->it[n->nit++] = a; }
/* A* */
typedef struct { float g; uint32_t e; int32_t f; uint32_t ge; } St; static St *Z; static uint32_t run;
static uint8_t *ownv; typedef struct { float f; int s; } H; static H *hp; static int nh, ch;
static void push(float f, int s) { if (nh == ch) hp = realloc(hp, (ch = ch * 2 + 65536) * sizeof(H)); int i = nh++; while (i) { int p = (i - 1) / 2; if (hp[p].f <= f) break; hp[i] = hp[p]; i = p; } hp[i].f = f; hp[i].s = s; }
static H pop(void) { H r = hp[0], l = hp[--nh]; int i = 0; for (;;) { int c = 2 * i + 1; if (c >= nh) break; if (c + 1 < nh && hp[c + 1].f < hp[c].f) c++; if (hp[c].f >= l.f) break; hp[i] = hp[c]; i = c; } hp[i] = l; return r; }
static double VIACOST = 22, LAYC0[2] = {1.0, 1.1};
static int64_t expanded;
static inline int blocked(const uint16_t *m, int c, int id) { return m[c] && m[c] != id; }
static float tcost(int k, int l, int c) { float o = occ[k][l][c]; float v = (1 + hist[l][c]) * (1 + pres * o) * LAYC0[!OUTER(l)]; if (l == 0) v *= soft[c]; return v; }
static double hx0, hy0, hx1, hy1; static int anyvia;
static double HW = 1;   /* heuristic weight: > 1 trades a little length for speed (NEGO_HW) */
static float heur(int x, int y) { if (anyvia) return 0; double dx = x < hx0 ? hx0 - x : x > hx1 ? x - hx1 : 0, dy = y < hy0 ? hy0 - y : y > hy1 ? y - hy1 : 0; double a = mx(dx, dy), b = mn(dx, dy); return HW * ((a - b) + 1.41421356 * b); }
static int rev, giveup;
static int astar(Net *n, int *src, int ns, int64_t maxexp) {
  int k = n->kind, id = n->id; run++; nh = 0;
  for (int i = 0; i < ns; i++) { int s = src[i]; if (Z[s].e == run) continue; Z[s].e = run; Z[s].g = 0; Z[s].f = -1; push(heur(s % NC % NX, s % NC / NX), s); }
  int64_t ex = 0;
  static const int DX[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
  while (nh) {
    H h = pop(); int s = h.s, c = s % NC, l = s / NC, x = c % NX, y = c / NX;
    if (Z[s].g < 0) continue;
    float g = Z[s].g; if (l == NL) { if (Z[s].ge == run) return s; continue; }
    if (h.f > g + heur(x, y) + 1e-3) continue;
    if (Z[s].ge == run) return s;
    if (++ex > maxexp) return -1;
    expanded++;
    for (int d = 0; d < 8; d++) { int xx = x + DX[d], yy = y + DY[d]; if (xx < 0 || yy < 0 || xx >= NX || yy >= NY) continue;
      int cc = yy * NX + xx, t = l * NC + cc; int wl = blocked(own[k][l], cc, id); if ((wl && !(diag && ((cc % NX) > 8 && (cc % NX) < NX - 9))) || (hard && occ[k][l][cc])) continue;
      float gg = g + (wl ? 300 : 0) + tcost(k, l, cc) * (d < 4 ? 1.0f : 1.41421356f);
      if (Z[s].f >= 0 && Z[s].f / NC == l) { int pc = Z[s].f % NC; if (x - pc % NX != DX[d] || y - pc / NX != DY[d]) gg += 0.15f; }
      if (Z[t].e == run && Z[t].g <= gg) continue; Z[t].e = run; Z[t].g = gg; Z[t].f = s; push(gg + heur(xx, yy), t); }
    if (anyvia && INSP(1, l) && !blocked(own[k][NL + 1], c, id) && !ownv[c] && !(hard && occ[k][NL + 1][c])) { int t = NL * NC + c; float vc = VIACOST * (1 + hist[NL + 1][c]) * (1 + pres * occ[k][NL + 1][c]);
      if (!(Z[t].e == run && Z[t].g <= g + vc)) { Z[t].e = run; Z[t].g = g + vc; Z[t].f = s; Z[t].ge = run; push(g + vc, t); } }
    for (int v = 0; v < NV; v++) { if (!INSP(v, l) || blocked(own[k][NL + v], c, id) || (v == 1 && ownv[c]) || (hard && occ[k][NL + v][c])) continue;
      float vc = VC[v] * VIACOST * (1 + hist[NL + v][c]) * (1 + pres * occ[k][NL + v][c]);
      for (int m = VLO[v]; m <= VHI[v]; m++) if (m != l && !(nolay[id] >> m & 1)) { int t = m * NC + c; if (blocked(own[k][m], c, id) || (hard && occ[k][m][c])) continue;
        float gg = g + vc; if (Z[t].e == run && Z[t].g <= gg) continue; Z[t].e = run; Z[t].g = gg; Z[t].f = s; push(gg + heur(x, y), t); } } }
  if (!nh) giveup = 1;
  return -1; }
static int **tc[2000]; static int *tn[2000];   /* terminal cells per net and island */
static void termcells(Net *n) {
  int q = n - N; tc[q] = calloc(n->nterm + 1, sizeof(int *)); tn[q] = calloc(n->nterm + 1, sizeof(int)); int *cap = calloc(n->nterm + 1, sizeof(int));
  for (int i = 0; i < nF; i++) { Item *a = &F[i]; if (a->net != n->id || a->term < 0) continue;
    double in = a->type == 'P' ? (a->np && a->drill > 0.5 ? -0.30 : -0.012) : a->w / 2 - 0.012; int l0 = a->type == 'V' ? (a->lay < 0 ? 0 : VLO[a->lay]) : a->lay, l1 = a->type == 'V' ? (a->lay < 0 ? NL - 1 : VHI[a->lay]) : a->lay, t = a->term, got = 0;
    for (int pass = 0; pass < 2 && !got; pass++) { if (pass) in = a->type == 'P' ? -0.001 : a->w / 2 - 0.001;
      SCAN(a, mx(0, in)) if (idist(a, gx * G, gy * G) <= in) for (int l = l0; l <= l1; l++) { int c = gy * NX + gx; if (blocked(own[n->kind][l], c, n->id) || (nolay[n->id] >> l & 1)) continue;
        if (tn[q][t] == cap[t]) tc[q][t] = realloc(tc[q][t], (cap[t] = cap[t] * 2 + 64) * 4); tc[q][t][tn[q][t]++] = l * NC + c; got = 1; } } }
  free(cap); }
static int *tree; static int nt_, ct_;
static void addtree(int s) { if (nt_ == ct_) tree = realloc(tree, (ct_ = ct_ * 2 + 65536) * 4); tree[nt_++] = s; }
static void ownvia(double x, double y, int v) { int cx = (int)lround(x / G), cy = (int)lround(y / G); for (int j = -9; j <= 9; j++) for (int i = -9; i <= 9; i++) { int xx = cx + i, yy = cy + j; if (xx < 0 || yy < 0 || xx >= NX || yy >= NY) continue; if (hypot(xx * G - x, yy * G - y) < VIAH + 0.25 - EPS) ownv[yy * NX + xx] = v; } }
static int route(Net *n) {   /* drop the movable copper and join all islands; returns islands left apart */
  int q = n - N; if (!tc[q]) termcells(n);
  n->nit = 0; int left = 0; if (n->nterm < 2 && !n->plane) return 0;
  uint8_t *done = calloc(n->nterm, 1); nt_ = 0;
  int s0 = 0; if (!n->plane && n->nterm) { for (int t = 0; t < n->nterm; t++) if (tn[q][t] > tn[q][s0]) s0 = t; }
  done[s0] = 1; for (int i = 0; i < tn[q][s0]; i++) addtree(tc[q][s0][i]);
  for (int rem = n->nterm - 1; rem > 0; rem--) {
    int end = -1, ti = -1;
    if (n->plane) { for (int t = 1; t < n->nterm; t++) if (!done[t]) { ti = t; break; }   /* from the island to the plane island or any via */
      anyvia = 1; run++; for (int i = 0; i < nt_; i++) { Z[tree[i]].ge = run; } run--;
      if (tn[q][ti]) end = astar(n, tc[q][ti], tn[q][ti], 3000000); anyvia = 0; }
    else {   /* alternate the search direction with a growing budget: a boxed-in end gets out cheaply, the open end floods */
      static int *und; static int cu; int nu = 0;
      for (int t = 0; t < n->nterm; t++) if (!done[t]) for (int i = 0; i < tn[q][t]; i++) { if (nu == cu) und = realloc(und, (cu = cu * 2 + 4096) * 4); und[nu++] = tc[q][t][i]; }
      int64_t bud = 60000; giveup = 0;
      for (int dir = 0; end < 0 && !giveup && bud < 40000000; dir++) { rev = dir & 1; int *gl = rev ? tree : und, ng = rev ? nt_ : nu, *so = rev ? und : tree, ns = rev ? nu : nt_;
        hx0 = hy0 = 1e9; hx1 = hy1 = -1e9; run++; for (int i = 0; i < ng; i++) { int s = gl[i], x = s % NC % NX, y = s % NC / NX; Z[s].ge = run; hx0 = mn(hx0, x); hx1 = mx(hx1, x); hy0 = mn(hy0, y); hy1 = mx(hy1, y); }
        run--; end = astar(n, so, ns, bud); if (rev) bud *= 4; } }
    if (end < 0) { left += n->plane ? 1 : rem; if (n->plane) { done[ti] = 1; continue; } break; }
    int isv = end / NC == NL; int s = end;
    if (!n->plane) { int look = end; if (rev) while (Z[look].f >= 0) look = Z[look].f;
      for (int t = 0; t < n->nterm && ti < 0; t++) if (!done[t]) for (int i = 0; i < tn[q][t]; i++) if (tc[q][t][i] == look) { ti = t; break; } }
    done[ti] = 1; for (int i = 0; i < tn[q][ti]; i++) addtree(tc[q][ti][i]);
    if (isv) { int c = s % NC; Item a = {'V', n->id, 1, 0, -1, 0, VD[1], (c % NX) * G, (c / NX) * G, (c % NX) * G, (c / NX) * G, VH[1]}; additem(n, a); ownvia(a.x1, a.y1, 1); s = Z[s].f; }
    int a0 = s, pd = 99;   /* walk back, merging collinear steps */
    while (s >= 0) { addtree(s); int p = Z[s].f; int d = 99;
      if (p >= 0 && p / NC == s / NC) d = (p % NC % NX - s % NC % NX) * 3 + (p % NC / NX - s % NC / NX);
      if (d != pd || p < 0) { if (pd != 99 && a0 != s) { int c1 = a0 % NC, c2 = s % NC; Item a = {'S', n->id, s / NC, 0, -1, 0, TWD(n->kind, s / NC), (c1 % NX) * G, (c1 / NX) * G, (c2 % NX) * G, (c2 / NX) * G, 0}; additem(n, a); } a0 = s; pd = d; }
      if (p >= 0 && p / NC != s / NC) { int c = s % NC; int la = p / NC, lb = s / NC, v = 0; while (!(INSP(v, la) && INSP(v, lb))) v++; Item a = {'V', n->id, v, 0, -1, 0, VD[v], (c % NX) * G, (c / NX) * G, (c % NX) * G, (c / NX) * G, VH[v]}; additem(n, a); if (v == 1) ownvia(a.x1, a.y1, 1); for (int l = VLO[v]; l <= VHI[v]; l++) addtree(l * NC + c); a0 = p; pd = 99; }
      s = p; } }
  for (int i = 0; i < n->nit; i++) if (n->it[i].type == 'V' && n->it[i].lay == 1) ownvia(n->it[i].x1, n->it[i].y1, 0);
  free(done); return left; }
static int clash(const Net *A, const Item *a, const Net *B, const Item *b) {
  if (a->type == 'S' && b->type == 'S') { if (a->lay != b->lay) return 0; return ssd(a, b) < a->w / 2 + b->w / 2 + mx(CLR(A->kind, a->lay), CLR(B->kind, a->lay)) - EPS; }
  if (a->type == 'V' && b->type == 'V') { if (VHI[a->lay] < VLO[b->lay] || VHI[b->lay] < VLO[a->lay]) return 0; double h = hypot(a->x1 - b->x1, a->y1 - b->y1), q = a->w / 2 + b->w / 2 + 0.15; if (a->lay == 1 && b->lay == 1) q = mx(q, mx(a->w / 2 + b->drill / 2, b->w / 2 + a->drill / 2) + 0.25); return h < q - EPS; }
  const Item *s = a->type == 'S' ? a : b, *v = a->type == 'S' ? b : a; if (!INSP(v->lay, s->lay)) return 0;
  return psd(v->x1, v->y1, s->x1, s->y1, s->x2, s->y2) < mx(v->w / 2 + s->w / 2 + mx(CLR(A->kind, s->lay), CLR(B->kind, s->lay)), v->lay == 1 ? v->drill / 2 + 0.25 + s->w / 2 : 0) - EPS; }
static FILE *cmap;   /* NEGO_MAP: every clash of the last negotiation round, and the nets that found no way at all */
static int conflicts(int addh, double hstep) {
  int nc = 0; for (int i = 0; i < nN; i++) N[i].dirty = 0;
  for (int i = 0; i < nN; i++) for (int j = i + 1; j < nN; j++) { if (!N[i].nit || !N[j].nit) continue;
    for (int a = 0; a < N[i].nit; a++) for (int b = 0; b < N[j].nit; b++) { Item *p = &N[i].it[a], *r = &N[j].it[b];
      if (p->bx0 > r->bx1 + 0.8 || r->bx0 > p->bx1 + 0.8 || p->by0 > r->by1 + 0.8 || r->by0 > p->by1 + 0.8) continue;
      if (clash(&N[i], p, &N[j], r)) { nc++; N[i].dirty++; N[j].dirty++; if (cmap) fprintf(cmap, "C %s %s %d %.2f %.2f\n", N[i].name, N[j].name, p->type == 'S' ? p->lay : r->type == 'S' ? r->lay : -1, (mx(p->bx0, r->bx0) + mn(p->bx1, r->bx1)) / 2, (mx(p->by0, r->by0) + mn(p->by1, r->by1)) / 2); } } }
  if (addh) for (int i = 0; i < nN; i++) if (N[i].dirty) for (int a = 0; a < N[i].nit; a++) { Item *p = &N[i].it[a]; int k = N[i].kind;
    int c1 = (int)lround(p->y1 / G) * NX + (int)lround(p->x1 / G);
    if (p->type == 'V') { if (occ[k][NL + p->lay][c1] > 1) hist[NL + p->lay][c1] += hstep; continue; }
    int st = (int)mx(fabs(p->x2 - p->x1), fabs(p->y2 - p->y1)) == 0 && 0 ? 0 : (int)lround(mx(fabs(p->x2 - p->x1), fabs(p->y2 - p->y1)) / G);
    for (int s = 0; s <= st; s++) { double t = st ? (double)s / st : 0; int c = (int)lround((p->y1 + t * (p->y2 - p->y1)) / G) * NX + (int)lround((p->x1 + t * (p->x2 - p->x1)) / G); if (occ[k][p->lay][c] > 1) hist[p->lay][c] += hstep; } }
  return nc; }
static void save(const char *fn, const char *note) { FILE *f = fopen(fn, "w"); fprintf(f, "# %s\n", note);
  for (int i = 0; i < nN; i++) if (N[i].open >= 0) { if (N[i].cst >= 0 && N[i].fails == 7) fprintf(f, "R %s %d %d\n", N[i].name, N[i].mov, N[i].open);
      if (N[i].fails == 7) for (int a = 0; a < N[i].nit; a++) { Item *p = &N[i].it[a]; if (p->type == 'S') fprintf(f, "S %s %d %.3f %.4f %.4f %.4f %.4f\n", N[i].name, p->lay, p->w, p->x1, p->y1, p->x2, p->y2); else fprintf(f, "V %s %.4f %.4f %.3f %.3f %d\n", N[i].name, p->x1, p->y1, p->w, p->drill, p->lay); } }
  fclose(f); }
int main(int ac, char **av) {
  double tlim = ac > 3 ? atof(av[3]) : 50; int maxit = 100000; srand(ac > 4 ? atoi(av[4]) : 1); double pcap = ac > 5 ? atof(av[5]) : 40, hstep = ac > 6 ? atof(av[6]) : 0.6; if (getenv("NEGO_HW")) HW = atof(getenv("NEGO_HW")); int every = getenv("NEGO_LOG") ? atoi(getenv("NEGO_LOG")) : 20; double t0 = time(0); FILE *f = fopen(av[1], "r"); static char ln[4000000];
  for (int m = 0; m < NM; m++) hist[m] = calloc(NC, 4); soft = malloc(NC * 4); for (int i = 0; i < NC; i++) soft[i] = 1;
  for (int k = 0; k < NK; k++) for (int m = 0; m < NM; m++) { own[k][m] = calloc(NC, 2); occ[k][m] = calloc(NC, 1); ep[k][m] = calloc(NC, 4); }
  Z = calloc((size_t)NC * (NL + 1), sizeof(St)); ownv = calloc(NC, 1);
  while (fgets(ln, sizeof ln, f)) { Item a; memset(&a, 0, sizeof a);
    if (ln[0] == 'N') { Net *n = &N[nN]; sscanf(ln, "N %d %47s %d %d %d %d %d", &n->id, n->name, &n->mov, &n->kind, &n->plane, &n->todo, &n->nterm); byid[n->id] = nN++; continue; }
    if (ln[0] == 'M') { int i, m; sscanf(ln, "M %d %d", &i, &m); nolay[i] = m; continue; }
    if (ln[0] == 'S') { a.type = 'S'; sscanf(ln, "S %d %d %lf %lf %lf %lf %lf %d %d", &a.net, &a.lay, &a.w, &a.x1, &a.y1, &a.x2, &a.y2, &a.fixed, &a.term); }
    else if (ln[0] == 'V') { a.type = 'V'; a.lay = -1; sscanf(ln, "V %d %lf %lf %lf %lf %d %d %d", &a.net, &a.x1, &a.y1, &a.w, &a.drill, &a.fixed, &a.term, &a.lay); a.x2 = a.x1; a.y2 = a.y1; if (!a.fixed && a.lay < 0) { fprintf(stderr, "movable through via\n"); return 2; } }
    else if (ln[0] == 'P') { int ty, off; sscanf(ln, "P %d %d %d %d %d%n", &a.net, &a.lay, &ty, &a.term, &a.np, &off); a.type = 'P'; a.fixed = 1; a.drill = ty; a.px = malloc(a.np * 8); a.py = malloc(a.np * 8); char *p = ln + off; for (int i = 0; i < a.np; i++) { a.px[i] = strtod(p, &p); a.py[i] = strtod(p, &p); } }
    else if (ln[0] == 'H') { a.type = 'H'; sscanf(ln, "H %d %lf %lf %lf", &a.net, &a.x1, &a.y1, &a.drill); a.x2 = a.x1; a.y2 = a.y1; a.fixed = 1; a.term = -1; }
    else if (ln[0] == 'R') { a.type = 'R'; double c; sscanf(ln, "R %lf %lf %lf %lf %lf", &a.x1, &a.y1, &a.x2, &a.y2, &c); bbox(&a); SCAN(&a, 0.7) if (idist(&a, gx * G, gy * G) < 0.7) soft[gy * NX + gx] = c; continue; }
    else continue;
    bbox(&a);
    if (!a.fixed) { Net *n = &N[byid[a.net]]; additem(n, a); continue; }
    if (nF == cF) F = realloc(F, (cF = cF * 2 + 4096) * sizeof(Item)); F[nF++] = a; }
  fclose(f);
  for (int k = 0; k < NK; k++) for (int m = 0; m < NM; m++) for (int c = 0; c < NC; c++) { double x = (c % NX) * G, y = (c / NX) * G, e = mn(mn(x, y), mn(BW - x, BW - y)); if (e < 0.30 + (m < NL ? TWD(k, m) : VD[m - NL]) / 2 - EPS) own[k][m][c] = MULTI; }
  for (int i = 0; i < nF; i++) { Item *a = &F[i]; int kn = a->net < 65000 ? N[byid[a->net]].kind : 0;
    for (int k = 0; k < NK; k++) for (int m = 0; m < NM; m++) { int v = m - NL;
      if (a->type == 'H') { double c = a->drill >= 0.5 ? 0.30 : 0.25; if (m < NL) fixmark(own[k][m], a, a->drill / 2 + c + TWD(k, m) / 2, a->net); else fixmark(own[k][m], a, mx(a->drill / 2 + VH[v] / 2 + 0.25, a->drill / 2 + c + VD[v] / 2), MULTI); continue; }
      if (a->net == 65001) { if (m < NL && a->drill == 2 && a->lay == m) fixmark(own[k][m], a, TWD(k, m) / 2, MULTI); if (m >= NL && a->drill == 3) fixmark(own[k][m], a, VD[v] / 2, MULTI); continue; }
      if (m < NL && a->type != 'V' && a->lay != m) continue;
      fixmark(own[k][m], a, need(a, k, m, kn), a->net);
      if (m >= NL && a->type == 'V') fixmark(own[k][m], a, a->drill / 2 + VH[v] / 2 + 0.25, MULTI); } }
  if (getenv("NEGO_VIAROOM")) { int ok = 0, all = 0; FILE *g = fopen(getenv("NEGO_VIAROOM"), "w");   /* where a signal via is legal next to fixed copper, holes, pads: the share of the board */
    for (int c = 0; c < NC; c++) { double x = (c % NX) * G, y = (c / NX) * G; if (mn(mn(x, y), mn(BW - x, BW - y)) < 0.5) continue; all++; if (!own[0][NL][c] || !own[0][NL + 2][c]) { ok++; fprintf(g, "%.2f %.2f\n", x, y); } }
    int fr[NL]; for (int l = 0; l < NL; l++) { fr[l] = 0; for (int c = 0; c < NC; c++) fr[l] += !own[0][l][c]; }
    fclose(g); printf("via room %.1f %% of the board, %.0f mm2; free for a track:", 100.0 * ok / all, ok * G * G); for (int l = 0; l < NL; l++) printf(" L%d %.0f%%", l, 100.0 * fr[l] / NC); printf("\n"); return 0; }
  int tot = 0; for (int i = 0; i < nN; i++) { stamp(&N[i]); if (N[i].todo) { N[i].open = N[i].nterm - 1; tot += 1; } }
  int c0 = conflicts(0, 0); printf("start: %d nets to route, %d conflicts among existing copper (off-grid tolerance)\n", tot, c0);
  for (int i = 0; i < nN; i++) N[i].dirty = 0;
  if (getenv("NEGO_DIAG")) { diag = 1; pres = 0.2; static const char *LN[] = {"L0", "L1", "L2", "L3", "L4", "L5"};   /* cheapest path that may cut fixed copper: names the wall */
    for (int i = 0; i < nN; i++) if (N[i].todo) { Net *n = &N[i]; unstamp(n); route(n); printf("%s:", n->name);
      for (int a = 0; a < n->nit; a++) { Item *p = &n->it[a]; int c = (int)lround(p->y1 / G) * NX + (int)lround(p->x1 / G), k = n->kind;
        if (p->type == 'V') { if (blocked(own[k][NL], c, n->id)) printf(" VIA(%.2f,%.2f)", p->x1, p->y1); continue; }
        int st = (int)lround(mx(fabs(p->x2 - p->x1), fabs(p->y2 - p->y1)) / G), last = -1;
        for (int s = 0; s <= st; s++) { double x = p->x1 + (st ? (p->x2 - p->x1) * s / st : 0), y = p->y1 + (st ? (p->y2 - p->y1) * s / st : 0); int cc = (int)lround(y / G) * NX + (int)lround(x / G), o = own[k][p->lay][cc]; if (o && o != n->id && o != last) printf(" %s(%.2f,%.2f)%s", LN[p->lay], x, y, o == MULTI ? "multi" : o < 65000 ? N[byid[o]].name : "area"); last = o; } }
      printf("\n"); n->nit = 0; } return 0; }
  pres = 2; int best = 1 << 30; char outb[600]; snprintf(outb, sizeof outb, "%s", av[2]);
  for (int it = 1; it <= maxit; it++) { int order[2000], no = 0;
    for (int i = 0; i < nN; i++) if ((it == 1 && N[i].todo) || (it > 1 && (N[i].dirty || N[i].open > 0))) order[no++] = i;
    for (int i = no - 1; i > 0; i--) { int j = rand() % (i + 1), t = order[i]; order[i] = order[j]; order[j] = t; }
    expanded = 0;
    for (int i = 0; i < no; i++) { Net *n = &N[order[i]]; unstamp(n); n->open = route(n); n->fails = 7; stamp(n); }
    int nc = conflicts(1, hstep), nd = 0, op = 0; for (int i = 0; i < nN; i++) { nd += N[i].dirty > 0; op += N[i].open; }
    if (it == 1 || it % every == 0 || !nc) { printf("it %3d routed %3d conflicts %4d nets in conflict %3d unroutable islands %d pres %.1f exp %.1fM t %.0f\n", it, no, nc, nd, op, pres, expanded / 1e6, time(0) - t0); fflush(stdout); }
    if (nc + 3 * op < best) { best = nc + 3 * op; }
    if (!nc) break;
    pres *= 1.25; if (pres > pcap) pres = pcap; if (time(0) - t0 > tlim) { for (int i = 0; i < nN; i++) if (N[i].dirty) printf("%s ", N[i].name); printf("<- in conflict at the time limit, round %d\n", it); break; } }
  /* legal finish: soft state saved, then several orders of giving way (clash count, random); fewest opens wins. A net
     that gives way is routed again with every other net as a wall; if it cannot, its neighbours may still make room later. */
  if (getenv("NEGO_MAP")) { cmap = fopen(getenv("NEGO_MAP"), "w"); conflicts(0, 0); for (int i = 0; i < nN; i++) if (N[i].open > 0) fprintf(cmap, "W %s %d\n", N[i].name, N[i].open); fclose(cmap); return 0; }
  hard = 1; pres = 0; int bestop = 1 << 30; Net *B0 = malloc(sizeof(Net) * nN), *B1 = malloc(sizeof(Net) * nN);
#define CP(D, S) for (int i = 0; i < nN; i++) { D[i].nit = S[i].nit; D[i].open = S[i].open; D[i].fails = S[i].fails; D[i].it = realloc(D[i].it, (S[i].nit + 1) * sizeof(Item)); memcpy(D[i].it, S[i].it, S[i].nit * sizeof(Item)); }
  for (int i = 0; i < nN; i++) { B0[i].it = B1[i].it = 0; } CP(B0, N);
  for (int tr = 0; tr < 40 && bestop && (tr < 2 || time(0) - t0 < tlim * 1.4); tr++) {
    if (tr) for (int i = 0; i < nN; i++) { unstamp(&N[i]); N[i].nit = 0; for (int a = 0; a < B0[i].nit; a++) additem(&N[i], B0[i].it[a]); N[i].open = B0[i].open; N[i].fails = B0[i].fails; stamp(&N[i]); }
    for (int g = 0; g < 400; g++) { if (!conflicts(0, 0)) break; int w = -1; double wv = -1; for (int i = 0; i < nN; i++) if (N[i].dirty && N[i].fails == 7) { double v = N[i].dirty * (tr ? 0.2 + rand() / (double)RAND_MAX : 1); if (v > wv) { wv = v; w = i; } }
      if (w < 0) break; Net *n = &N[w]; unstamp(n); n->open = route(n); stamp(n); }
    for (int r = 0; r < 2; r++) for (int i = 0; i < nN; i++) if (N[i].open > 0) { unstamp(&N[i]); N[i].open = route(&N[i]); N[i].fails = 7; stamp(&N[i]); }
    int o = 0; for (int i = 0; i < nN; i++) if (N[i].open > 0) o += N[i].open; if (conflicts(0, 0)) o += 1000;
    if (o < bestop) { bestop = o; CP(B1, N); } }
  for (int i = 0; i < nN; i++) { unstamp(&N[i]); N[i].nit = 0; for (int a = 0; a < B1[i].nit; a++) additem(&N[i], B1[i].it[a]); N[i].open = B1[i].open; N[i].fails = B1[i].fails; stamp(&N[i]); }
  printf("legal finish best %d\n", bestop); int op = 0, ch2 = 0; for (int i = 0; i < nN; i++) { if (N[i].open > 0) { printf("still open: %s %d\n", N[i].name, N[i].open); op += N[i].open; } ch2 += N[i].fails == 7; }
  int fc = conflicts(0, 0); char note[100]; snprintf(note, sizeof note, "open %d conflicts %d changed %d", op, fc, ch2); printf("RESULT %s\n", note); save(outb, note); return 0; }
