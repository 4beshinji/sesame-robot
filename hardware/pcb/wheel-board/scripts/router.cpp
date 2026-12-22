// Two-layer grid router with negotiated congestion (PathFinder) for the wheel board.
// Inner layers are planes: a pad of a plane net is done when it reaches a via over its plane.
//   g++ -O2 -o router router.cpp && ./router route.txt tracks.txt
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <map>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
typedef pair<double, double> Pt;
const double G = 0.1, CLR = 0.152, VIA_R = 0.25, VIA_H = 0.15, HOLE_CLR = 0.256, EDGE = 0.22;
double W, H;
int NX, NY, N;
struct Pad { int net, layer; string name; bool tht; Pt c; vector<Pt> q; };
struct Net { string name; double hw; };
struct Seg { int layer; vector<int> cells; };
struct Route { vector<pair<int, int>> nodes; vector<Seg> segs; vector<int> vias; };
map<int, Net> nets;
vector<Pad> pads;
vector<array<double, 3>> holes, heads;
vector<vector<Pt>> keeps;
vector<pair<int, vector<Pt>>> planes, pours;
vector<array<double, 4>> edges;
map<int, vector<Pt>> fixedVias;
struct Tap { int net; string pad; Pt p; };
vector<Tap> taps;
Pt pos(int c) { return {(c % NX) * G, (c / NX) * G}; }
int cell(Pt p) { return (int)lround(p.second / G) * NX + (int)lround(p.first / G); }
double segd(Pt p, Pt a, Pt b) {
  double dx = b.first - a.first, dy = b.second - a.second, l = dx * dx + dy * dy;
  double t = l ? max(0.0, min(1.0, ((p.first - a.first) * dx + (p.second - a.second) * dy) / l)) : 0;
  return hypot(p.first - a.first - t * dx, p.second - a.second - t * dy);
}
bool inside(Pt p, const vector<Pt>& q) {
  bool in = false;
  for (size_t i = 0, j = q.size() - 1; i < q.size(); j = i++)
    if ((q[i].second > p.second) != (q[j].second > p.second) &&
        p.first < (q[j].first - q[i].first) * (p.second - q[i].second) / (q[j].second - q[i].second) + q[i].first)
      in = !in;
  return in;
}
double pd(Pt p, const vector<Pt>& q) {  // signed: negative inside
  double d = 1e9;
  for (size_t i = 0, j = q.size() - 1; i < q.size(); j = i++) d = min(d, segd(p, q[i], q[j]));
  return inside(p, q) ? -d : d;
}
struct Near { float d1 = 9, d2 = 9; int n1 = -1; };  // nearest copper, and nearest of another net
vector<Near> nearc[2];
vector<float> edged, holed, npthd;
vector<char> keep, headz;
void addCopper(int l, int net, const vector<Pt>& q, double extra) {
  double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, R = 1.2;
  for (auto& p : q) x0 = min(x0, p.first), x1 = max(x1, p.first), y0 = min(y0, p.second), y1 = max(y1, p.second);
  for (int y = max(0, (int)((y0 - R) / G)); y <= min(NY - 1, (int)((y1 + R) / G)); y++)
    for (int x = max(0, (int)((x0 - R) / G)); x <= min(NX - 1, (int)((x1 + R) / G)); x++) {
      int c = y * NX + x;
      float d = pd(pos(c), q) - extra;
      Near& n = nearc[l][c];
      int id = net ? net : 100000;
      if (id == n.n1) n.d1 = min(n.d1, d);
      else if (d < n.d1) n.d2 = n.d1, n.d1 = d, n.n1 = id;
      else n.d2 = min(n.d2, d);
    }
}
double other(int l, int c, int net) { const Near& n = nearc[l][c]; return n.n1 == net ? n.d2 : n.d1; }
vector<float> present[2], viaP, hist[2];
void stamp(vector<float>& m, int c, double r, float v) {
  int k = (int)ceil(r / G), cx = c % NX, cy = c / NX;
  for (int y = max(0, cy - k); y <= min(NY - 1, cy + k); y++)
    for (int x = max(0, cx - k); x <= min(NX - 1, cx + k); x++)
      if (hypot(x - cx, y - cy) * G < r - 1e-6) m[y * NX + x] += v;
}
map<int, Route> routes;
void dedupStamp(vector<float>& m, const vector<pair<int, double>>& pts) {
  static vector<int> mark; static int tick = 0;
  if (mark.empty()) mark.assign(N, 0);
  tick++;
  for (auto& q : pts) {
    int k = (int)ceil(q.second / G), cx = q.first % NX, cy = q.first / NX;
    for (int y = max(0, cy - k); y <= min(NY - 1, cy + k); y++)
      for (int x = max(0, cx - k); x <= min(NX - 1, cx + k); x++) {
        int c = y * NX + x;
        if (mark[c] != tick && hypot(x - cx, y - cy) * G < q.second - 1e-6) mark[c] = tick, m[c] += 1;
      }
  }
}
void presence(int net, double hw) {
  for (int l = 0; l < 2; l++) fill(present[l].begin(), present[l].end(), 0);
  fill(viaP.begin(), viaP.end(), 0);
  for (auto& r : routes) {
    if (r.first == net) continue;
    double w = nets[r.first].hw;
    vector<pair<int, double>> t[2], v;
    for (auto& s : r.second.segs)
      for (int c : s.cells) t[s.layer].push_back({c, w + hw + CLR}), v.push_back({c, max(w + VIA_R + CLR, w + VIA_H + HOLE_CLR)});
    for (int c : r.second.vias) {
      for (int l = 0; l < 2; l++) t[l].push_back({c, max(VIA_R + hw + CLR, VIA_H + hw + HOLE_CLR)});
      v.push_back({c, max(2 * VIA_R + CLR, 2 * VIA_H + 0.51)});
    }
    for (int l = 0; l < 2; l++) dedupStamp(present[l], t[l]);
    dedupStamp(viaP, v);
  }
}
int failures;
void routeNet(int net, double pf) {
  double hw = nets[net].hw;
  routes.erase(net);
  presence(net, hw);
  Route R;
  vector<char> ok[2], viaok(N, 0);
  for (int l = 0; l < 2; l++) {
    ok[l].assign(N, 0);
    for (int c = 0; c < N; c++)
      ok[l][c] = !keep[c] && !headz[c] && edged[c] >= EDGE + hw && npthd[c] >= hw + HOLE_CLR && other(l, c, net) >= hw + CLR - 1e-4;
  }
  vector<float> ownpad(N, 9);
  for (auto& p : pads)
    if (p.net == net && !p.tht) {
      double sz = 0; for (auto& a : p.q) sz = max(sz, hypot(a.first - p.c.first, a.second - p.c.second));
      if (sz > 2.2) continue;  // vias are fine in thermal pads
      for (int c = 0; c < N; c++) if (hypot(pos(c).first - p.c.first, pos(c).second - p.c.second) < sz + 0.4) ownpad[c] = min(ownpad[c], (float)pd(pos(c), p.q));
    }
  for (int c = 0; c < N; c++)
    viaok[c] = !keep[c] && !headz[c] && edged[c] >= EDGE + VIA_R && holed[c] >= VIA_H + 0.51 && ownpad[c] > VIA_H + 0.03 &&
               other(0, c, net) >= VIA_H + HOLE_CLR && other(1, c, net) >= VIA_H + HOLE_CLR;
  vector<char> plane(N, 0); bool hasPlane = false;
  for (auto& p : planes) if (p.first == net) { hasPlane = true; for (int c = 0; c < N; c++) if (pd(pos(c), p.second) < -0.3) plane[c] = 1; }
  // terminals: groups of cells per layer
  struct Group { vector<int> cells; bool done = false; string name; };  // cell + layer*N
  vector<Group> g; vector<int> tree;
  map<string, int> tapcell;
  for (auto& t : taps) if (t.net == net) tapcell[t.pad] = cell(t.p), ok[0][cell(t.p)] = 1;
  map<string, int> tht;
  for (auto& p : pads) {
    if (p.net != net) continue;
    bool pour = false;
    for (auto& q : pours) if (q.first == net && inside(p.c, q.second)) pour = true;
    if (pour) continue;
    vector<int> cs;
    int R0 = 45, cx = cell(p.c) % NX, cy = cell(p.c) / NX;
    for (int y = max(0, cy - R0); y <= min(NY - 1, cy + R0); y++) for (int x = max(0, cx - R0); x <= min(NX - 1, cx + R0); x++) {
      int c = y * NX + x;
      if (pd(pos(c), p.q) < -0.04) cs.push_back(c + p.layer * N);
    }
    bool inpl = false; for (int c : cs) if (plane[c % N]) inpl = true;
    if (p.tht && hasPlane && inpl) { tree.insert(tree.end(), cs.begin(), cs.end()); continue; }
    string key = p.name + (p.tht ? "@" + to_string(cell(p.c)) : "#" + to_string(g.size()));
    if (tht.count(key)) { auto& gg = g[tht[key]]; gg.cells.insert(gg.cells.end(), cs.begin(), cs.end()); }
    else { tht[key] = g.size(); Group x; x.cells = cs; x.name = p.name; g.push_back(x); }
  }
  for (auto& v : fixedVias[net]) { R.vias.push_back(cell(v)); }
  // pads of the same net that overlap (thermal pad pieces) are one
  if (!hasPlane && tapcell.empty() && !g.empty()) { g[0].done = true; tree = g[0].cells; }
  for (;;) {
    bool left = false; for (auto& x : g) if (!x.done) left = true;
    if (!left) break;
    // search from the tree (or, for plane nets, from one open pad outwards)
    vector<float> dist(2 * N, 1e18f); vector<int> from(2 * N, -1);
    typedef pair<float, int> Q; priority_queue<Q, vector<Q>, greater<Q>> pq;
    vector<char> goal(2 * N, 0); int gi = -1;
    bool tapped = false;
    if (hasPlane || !tapcell.empty()) {
      for (size_t i = 0; i < g.size(); i++) if (!g[i].done) { gi = i; break; }
      for (int c : g[gi].cells) if (ok[c / N][c % N]) dist[c] = 0, pq.push({0, c});
      tapped = tapcell.count(g[gi].name);
      if (tapped) goal[tapcell[g[gi].name]] = 1;
      else for (int c : tree) goal[c] = 1;
    } else {
      for (int c : tree) if (ok[c / N][c % N]) dist[c] = 0, pq.push({0, c});
      for (auto& x : g) if (!x.done) for (int c : x.cells) goal[c] = 1;
    }
    int end = -1; bool endvia = false;
    auto cc = [&](int l, int c) { return 1.0 + hist[l][c] + pf * present[l][c]; };
    vector<float> planeVia(hasPlane ? N : 0, 1e18f); float bestPV = 1e18f; int pvc = -1;
    while (!pq.empty()) {
      auto [d, s] = pq.top(); pq.pop();
      if (d > dist[s]) continue;
      if (d >= bestPV) { end = pvc; endvia = true; break; }
      if (goal[s]) { end = s; break; }
      int l = s / N, c = s % N, x = c % NX, y = c / NX;
      if (viaok[c]) {
        float vc = 8 * (1 + pf * viaP[c]) + hist[0][c] + hist[1][c];
        if (hasPlane && !tapped && plane[c] && d + vc < bestPV) bestPV = d + vc, pvc = s;
        int o = c + (1 - l) * N;
        if (ok[1 - l][c] && d + vc + 4 < dist[o]) dist[o] = d + vc + 4, from[o] = s, pq.push({dist[o], o});
      }
      for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        int nx = x + dx, ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= NX || ny >= NY) continue;
        int k = ny * NX + nx;
        if (!ok[l][k]) continue;
        float nd = d + (dx && dy ? 1.4142f : 1.0f) * cc(l, k);
        if (nd < dist[k + l * N]) dist[k + l * N] = nd, from[k + l * N] = s, pq.push({nd, k + l * N});
      }
    }
    if (end < 0 && pvc >= 0) end = pvc, endvia = true;
    if (end < 0) {
      failures++; string n = gi >= 0 ? g[gi].name : ""; if (gi < 0) for (auto& x : g) if (!x.done) n += x.name + " ";
      fprintf(stderr, "no path: %s %s\n", nets[net].name.c_str(), n.c_str());
      if (gi >= 0) { g[gi].done = true; continue; } else break;
    }
    if (gi < 0) { for (auto& x : g) if (!x.done && find(x.cells.begin(), x.cells.end(), end) != x.cells.end()) gi = &x - &g[0]; }
    if (endvia) R.vias.push_back(end % N);
    Seg sg; sg.layer = end / N;
    int s = end;
    for (; s >= 0; s = from[s]) {
      if (s / N != sg.layer) { R.vias.push_back(s % N); if (sg.cells.size() > 1) R.segs.push_back(sg); sg = Seg(); sg.layer = s / N; }
      sg.cells.push_back(s % N); tree.push_back(s);
      if (from[s] < 0) break;
    }
    if (sg.cells.size() > 1) R.segs.push_back(sg);
    for (int v : R.vias) for (int l = 0; l < 2; l++) if (ok[l][v]) tree.push_back(v + l * N);
    g[gi].done = true; tree.insert(tree.end(), g[gi].cells.begin(), g[gi].cells.end());
  }
  routes[net] = R;
}
int conflicts(bool addHist, vector<string>* names) {
  int total = 0;
  for (auto& r : routes) {
    double hw = nets[r.first].hw; presence(r.first, hw); int k = 0; Pt where;
    for (auto& s : r.second.segs) for (int c : s.cells) if (present[s.layer][c] > 0) { k++; where = pos(c); if (addHist) hist[s.layer][c] += 0.6; }
    for (int v : r.second.vias) if (viaP[v] > 0) { k++; where = pos(v); if (addHist) stamp(hist[0], v, 0.3, 0.6), stamp(hist[1], v, 0.3, 0.6); }
    if (k && names) { char b[99]; snprintf(b, 99, "%s(%d @%.1f,%.1f)", nets[r.first].name.c_str(), k, where.first, where.second); names->push_back(b); }
    total += k;
  }
  return total;
}
int main(int argc, char** argv) {
  ifstream f(argv[1]); string line;
  while (getline(f, line)) {
    istringstream s(line); string k; s >> k;
    auto poly = [&](vector<Pt>& q) { int n; s >> n; q.resize(n); for (auto& p : q) s >> p.first >> p.second; };
    if (k == "board") { s >> W >> H; }
    else if (k == "net") { int i; Net n; double w; s >> i >> n.name >> w; n.hw = w / 2; nets[i] = n; }
    else if (k == "pad") { Pad p; s >> p.net >> p.layer >> p.name >> p.tht >> p.c.first >> p.c.second; poly(p.q); pads.push_back(p); }
    else if (k == "hole") { array<double, 3> a; s >> a[0] >> a[1] >> a[2]; holes.push_back(a); }
    else if (k == "head") { array<double, 3> a; s >> a[0] >> a[1] >> a[2]; heads.push_back(a); }
    else if (k == "keep") { vector<Pt> q; poly(q); keeps.push_back(q); }
    else if (k == "edge") { array<double, 4> a; s >> a[0] >> a[1] >> a[2] >> a[3]; edges.push_back(a); }
    else if (k == "plane" || k == "pour") { int n; s >> n; vector<Pt> q; poly(q); (k == "plane" ? planes : pours).push_back({n, q}); }
    else if (k == "via") { int n; Pt p; s >> n >> p.first >> p.second; fixedVias[n].push_back(p); }
    else if (k == "tap") { Tap t; s >> t.net >> t.pad >> t.p.first >> t.p.second; taps.push_back(t); }
  }
  NX = (int)lround(W / G) + 1; NY = (int)lround(H / G) + 1; N = NX * NY;
  for (int l = 0; l < 2; l++) nearc[l].resize(N), present[l].assign(N, 0), hist[l].assign(N, 0);
  viaP.assign(N, 0); edged.assign(N, 9); holed.assign(N, 9); npthd.assign(N, 9); keep.assign(N, 0); headz.assign(N, 0);
  for (auto& p : pads) addCopper(p.layer, p.net, p.q, 0);
  for (auto& p : pours) addCopper(0, p.first, p.second, 0.05);
  vector<Pt> outline; for (auto& e : edges) outline.push_back({e[0], e[1]});
  for (int c = 0; c < N; c++) {
    Pt p = pos(c);
    edged[c] = -pd(p, outline);
    for (auto& h : holes) holed[c] = min(holed[c], (float)(hypot(p.first - h[0], p.second - h[1]) - h[2]));
    for (auto& h : heads) if (hypot(p.first - h[0], p.second - h[1]) < h[2] + 0.2) headz[c] = 1;
    for (auto& q : keeps) if (inside(p, q)) keep[c] = 1;
  }
  for (auto& h : holes) {  // holes without copper need their own clearance
    bool pad = false; for (auto& p : pads) if (p.net && p.tht && hypot(p.c.first - h[0], p.c.second - h[1]) < 0.01) pad = true;
    if (!pad) for (int c = 0; c < N; c++) npthd[c] = min(npthd[c], (float)(hypot(pos(c).first - h[0], pos(c).second - h[1]) - h[2]));
  }
  for (auto& v : fixedVias) for (auto& p : v.second) for (int c = 0; c < N; c++)
    holed[c] = min(holed[c], (float)(hypot(pos(c).first - p.first, pos(c).second - p.second) - VIA_H));
  vector<pair<double, int>> order;
  for (auto& n : nets) {
    double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; int k = 0;
    for (auto& p : pads) if (p.net == n.first) x0 = min(x0, p.c.first), x1 = max(x1, p.c.first), y0 = min(y0, p.c.second), y1 = max(y1, p.c.second), k++;
    if (k) order.push_back({x1 - x0 + y1 - y0, n.first});
  }
  sort(order.begin(), order.end());
  double pf = 0.5; int c = 1, it = 0, best = 1 << 30, since = 0;
  for (; it < 40; it++) {
    failures = 0;
    for (auto& o : order) routeNet(o.second, pf);
    vector<string> bad; c = conflicts(true, &bad);
    fprintf(stderr, "iteration %d: %d conflicts in %zu nets, %d open\n", it, c, bad.size(), failures);
    if (!c) break;
    if (c < best) best = c, since = it;
    if (it - since > 10) break;  // stuck: the placement has to change
    if (it % 10 == 9) { for (auto& b : bad) fprintf(stderr, "%s ", b.c_str()); fprintf(stderr, "\n"); }
    pf = min(pf * 1.35, 60.0);
  }
  ofstream o(argv[2]);
  for (auto& r : routes) {
    set<int> vs(r.second.vias.begin(), r.second.vias.end());
    for (int v : vs) o << "via " << nets[r.first].name << " " << pos(v).first << " " << pos(v).second << "\n";
    for (auto& s : r.second.segs) {
      size_t i = 0; auto& q = s.cells;
      while (i + 1 < q.size()) {
        size_t j = i + 1; int d = q[j] - q[i];
        while (j + 1 < q.size() && q[j + 1] - q[j] == d) j++;
        o << "seg " << nets[r.first].name << " " << s.layer << " " << 2 * nets[r.first].hw << " " << pos(q[i]).first << " " << pos(q[i]).second << " " << pos(q[j]).first << " " << pos(q[j]).second << "\n";
        i = j;
      }
    }
  }
  return c || failures;
}
