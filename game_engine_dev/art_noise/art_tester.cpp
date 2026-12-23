//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "art_noise.h"

static const char *G_DIR = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const int G_PASSES = 20;
static const int G_VIEW_W = 1920;
static const int G_VIEW_H = 1080;
static const int G_DX = 50;
static const int G_DY = 25;
static const int G_SPAN = 64;
static const uint8_t G_BG[4] = {42, 42, 42, 255};

typedef std::chrono::steady_clock Clk;

struct Item {
    int kind, si, lay, row, col, hs, hrow, hcol, r, c, x, y;
};

struct Tile {
    int si, lay, row, col, dx, dy, hs, hrow, hcol, on;
};

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static double secs (Clk::time_point a, Clk::time_point b) {
    return std::chrono::duration<double>(b - a).count();
}

static void clear (std::vector<uint8_t> &fr) {
    for (size_t i = 0; i < fr.size(); i += 4) memcpy(&fr[i], G_BG, 4);
}

static bool put_ppm (const std::string &path, const std::vector<uint8_t> &fr, int w, int h) {
    FILE *f = fopen(path.c_str(), "wb");
    if (!f) return false;
    fprintf(f, "P6\n%d %d\n255\n", w, h);
    for (size_t i = 0; i < (size_t)w * (size_t)h; i++) fwrite(&fr[i * 4], 1, 3, f);
    fclose(f);
    return true;
}

static long draw (const ArtSet &set, const std::vector<Item> &v, std::vector<uint8_t> &fr, int w, int h) {
    long px = 0;
    for (const Item &q : v) {
        if (q.kind == 1)
            px += set.add(q.si, q.row, q.col, q.hs, q.hrow, q.hcol, fr.data(), w, h, q.x, q.y, q.r, q.c);
        else if (q.kind == 2)
            px += set.fuse(q.si, q.row, q.col, q.hs, q.hrow, q.hcol, fr.data(), w, h, q.x, q.y, q.r, q.c);
        else
            px += set.put(set.sheet(q.si, q.lay), q.row, q.col, fr.data(), w, h, q.x, q.y, q.r, q.c);
    }
    return px;
}

static double bench (const ArtSet &set, const std::vector<Item> &v, std::vector<uint8_t> &fr, int w, int h, long &px) {
    double best = 1e30;
    for (int p = 0; p < G_PASSES; p++) {
        clear(fr);
        auto t0 = Clk::now();
        px = draw(set, v, fr, w, h);
        best = std::min(best, secs(t0, Clk::now()));
    }
    return best;
}

static void order (std::vector<Item> &v) {
    std::stable_sort(v.begin(), v.end(), [](const Item &a, const Item &b) {
        return a.r + a.c != b.r + b.c ? a.r + a.c < b.r + b.c : a.c > b.c;
    });
}

//================================================================================================================================
//=> - Sheets -
//================================================================================================================================

static void run_sheets (const ArtSet &set) {
    std::cout << "sheet   layer  cells   us/cell   ns/px      KB" << std::endl;
    for (int si = 0; si < set.count(); si++) {
        for (int lay = 0; lay < ArtSet::N_LAY; lay++) {
            const ArtSheet &s = set.sheet(si, lay);
            std::vector<Item> v;
            for (int row = 0; row < s.rows(); row++)
                for (int col = 0; col < s.cols(); col++)
                    if (s.npx(row, col) > 0) v.push_back({0, si, lay, row, col, -1, 0, 0, row, col, 0, 0});
            std::vector<uint8_t> fr ((size_t)s.cw() * (size_t)s.oh() * 4);
            long px = 0;
            double t = bench(set, v, fr, s.cw(), s.oh(), px);
            printf("%-7s %-5s %6zu %9.2f %7.2f %7zu\n", set.name(si).c_str(), lay ? "hill" : "mtn", v.size(),
                1e6 * t / std::max<size_t>(v.size(), 1), 1e9 * t / std::max(px, 1L), s.bytes() / 1024);
        }
    }
}

//================================================================================================================================
//=> - Board -
//================================================================================================================================

static bool load_board (const ArtSet &set, const std::string &path, int &n, std::vector<Tile> &grid) {
    std::ifstream f (path);
    std::string tag, line;
    if (!(f >> tag >> n) || tag != "art_board" || n < 1) return false;
    grid.assign((size_t)n * (size_t)n, Tile{0, 0, 0, 0, 0, 0, -1, 0, 0, 0});
    std::getline(f, line);
    while (std::getline(f, line)) {
        std::istringstream ss (line);
        std::string name, hname;
        int lay, row, col, r, c, dx, dy, hrow = 0, hcol = 0;
        if (!(ss >> name >> lay >> row >> col >> r >> c >> dx >> dy)) continue;
        if (!(ss >> hname >> hrow >> hcol)) hname = name;
        int si = set.find(name);
        if (si < 0 || r < 0 || c < 0 || r >= n || c >= n) return false;
        grid[(size_t)r * n + c] = Tile{si, lay, row, col, dx, dy, set.find(hname), hrow, hcol, 1};
    }
    return true;
}

static Item item_of (const ArtSet &set, const Tile &t, int r, int c, int cx, int cy, int add) {
    if (add && t.lay == 0 && set.feet()) {
        const ArtSheet &f = set.foot(t.si, 0);
        return Item{add, t.si, 0, t.row, t.col, t.hs, t.hrow, t.hcol, r, c, cx - f.cw() / 2, cy - f.oh() / 2};
    }
    return Item{0, t.si, t.lay, t.row, t.col, -1, 0, 0, r, c, cx + t.dx, cy + t.dy};
}

static std::vector<Item> board_items (const ArtSet &set, const std::vector<Tile> &grid, int n, int add, int &w, int &h) {
    std::vector<Item> v;
    int x0 = 1 << 30, y0 = 1 << 30, x1 = -(1 << 30), y1 = -(1 << 30);
    for (int r = 0; r < n; r++)
        for (int c = 0; c < n; c++) {
            const Tile &t = grid[(size_t)r * n + c];
            if (!t.on) continue;
            const ArtSheet &s = set.sheet(t.si, t.lay);
            int cx = (c - r) * G_DX, cy = (c + r) * G_DY;
            v.push_back(item_of(set, t, r, c, cx, cy, add));
            x0 = std::min(x0, cx + t.dx);
            y0 = std::min(y0, cy + t.dy);
            x1 = std::max(x1, cx + t.dx + s.cw());
            y1 = std::max(y1, cy + t.dy + s.oh());
        }
    for (Item &q : v) {
        q.x -= x0;
        q.y -= y0;
    }
    w = x1 - x0;
    h = y1 - y0;
    order(v);
    return v;
}

static std::vector<Item> view_items (const ArtSet &set, const std::vector<Tile> &grid, int n, int add) {
    std::vector<Item> v;
    for (int r = -G_SPAN; r < G_SPAN; r++)
        for (int c = -G_SPAN; c < G_SPAN; c++) {
            const Tile &t = grid[(size_t)(((r % n) + n) % n) * n + ((c % n) + n) % n];
            if (!t.on) continue;
            const ArtSheet &s = set.sheet(t.si, t.lay);
            int cx = (c - r) * G_DX + G_VIEW_W / 2, cy = (c + r) * G_DY;
            int x = cx + t.dx, y = cy + t.dy;
            if (x >= G_VIEW_W || y >= G_VIEW_H || x + s.cw() <= 0 || y + s.oh() <= 0) continue;
            v.push_back(item_of(set, t, r, c, cx, cy, add));
        }
    order(v);
    return v;
}

static void run_frame (const ArtSet &set, const std::vector<Item> &v, int w, int h, const char *tag, const std::string &out) {
    std::vector<uint8_t> fr ((size_t)w * (size_t)h * 4);
    long px = 0;
    set.drop();
    clear(fr);
    auto tf = Clk::now();
    draw(set, v, fr, w, h);
    double cold = secs(tf, Clk::now());
    double t = bench(set, v, fr, w, h, px);
    auto t0 = Clk::now();
    clear(fr);
    double tc = secs(t0, Clk::now());
    draw(set, v, fr, w, h);
    int na = 0;
    for (const Item &q : v) na += q.kind != 0;
    printf("%-10s %dx%d  sprites %zu (add %d)  px %ld  draw %.3f ms  %.2f ns/px  clear %.3f ms  first %.3f ms\n", tag, w,
        h, v.size(), na, px, 1e3 * t, 1e9 * t / std::max(px, 1L), 1e3 * tc, 1e3 * cold);
    if (set.pairs()) printf("           fused pairs %zu  %zu KB\n", set.pairs(), set.pair_bytes() / 1024);
    if (!out.empty() && put_ppm(out, fr, w, h)) std::cout << "           wrote " << out << std::endl;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    std::string dir = argc > 1 ? argv[1] : G_DIR;
    std::string brd = argc > 2 ? argv[2] : "";
    ArtSet set;
    if (!set.load(dir)) {
        std::cerr << "load failed: " << set.err() << std::endl;
        return 1;
    }
    std::cout << "art set " << dir << "  passes " << G_PASSES << " (best)  feet " << (set.feet() ? "yes" : "no") << std::endl;
    run_sheets(set);
    if (brd.empty()) return 0;
    int n = 0;
    std::vector<Tile> grid;
    if (!load_board(set, brd, n, grid)) {
        std::cerr << "bad board " << brd << std::endl;
        return 1;
    }
    std::string stem = brd.substr(0, brd.rfind('.'));
    const char *tags[3] = {"pair", "add", "fuse"};
    for (int add = 0; add < 3; add++) {
        if (add && !set.feet()) break;
        int w = 0, h = 0;
        std::vector<Item> v = board_items(set, grid, n, add, w, h);
        std::string sfx = std::string("_") + tags[add];
        run_frame(set, v, w, h, ("board " + std::string(tags[add])).c_str(), stem + "_board" + sfx + ".ppm");
        run_frame(set, view_items(set, grid, n, add), G_VIEW_W, G_VIEW_H, ("view " + std::string(tags[add])).c_str(),
            stem + "_view" + sfx + ".ppm");
    }
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
