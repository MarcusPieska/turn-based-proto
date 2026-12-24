//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <vector>

#include "map_blend.h"

static const char *G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const char *G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_BLD = "/home/w/Projects/rts-proto/gen_hill/dia_blend";
static const char *G_POS = "/home/w/Projects/rts-proto/gen_hill/map_art_pos.txt";
static const char *g_pos = G_POS;
static const char *G_ST[MapBlend::N_ST] = {"ids", "junc", "corn", "tex", "rim", "out"};
static const int W_W = 1600;
static const int W_H = 900;
static const int SPD = 24;
static const int SPD_X = 4;
static const int N_REP = 3;

typedef std::chrono::steady_clock Clk;

struct Pos {
    int x, y, w, h;
};

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static double ms_of (Clk::time_point a, Clk::time_point b) {
    return std::chrono::duration<double, std::milli>(b - a).count();
}

static std::vector<Pos> rd_pos () {
    std::vector<Pos> v;
    std::FILE *f = std::fopen(g_pos, "r");
    Pos p;
    int r, c;
    while (f && std::fscanf(f, "%d %d %d %d %d %d", &p.x, &p.y, &p.w, &p.h, &r, &c) == 6) v.push_back(p);
    if (f) std::fclose(f);
    return v;
}

static void log_pos (int x, int y, int w, int h) {
    std::FILE *f = std::fopen(G_POS, "a");
    if (!f) return;
    const int u = (int)std::floor((x + w / 2) / (double)MapBlend::U_DX + 0.5);
    const int v = (int)std::floor((y + h / 2) / (double)MapBlend::U_DY + 0.5), k = (u + v) & 1;
    std::fprintf(f, "%d %d %d %d %d %d\n", x, y, w, h, (v + k - u) / 2, (v + k + u) / 2);
    std::fclose(f);
}

static void clamp (const MapBlend &m, int w, int h, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - w));
    y = std::max(m.wy0(), std::min(y, m.wy1() - h));
}

static void save (const char *path, const std::vector<uint8_t> &fr, int w, int h) {
    std::FILE *f = std::fopen(path, "wb");
    if (!f) return;
    std::fprintf(f, "P6\n%d %d\n255\n", w, h);
    for (int i = 0; i < w * h; i++) std::fwrite(&fr[(size_t)i * 4], 1, 3, f);
    std::fclose(f);
}

//================================================================================================================================
//=> - Bench -
//================================================================================================================================

static int bench (MapBlend &m, const char *out) {
    std::vector<Pos> ps = rd_pos();
    if (ps.empty()) {
        Pos p = {0, 0, W_W, W_H};
        m.home(p.x, p.y);
        p.x -= W_W / 2;
        p.y -= W_H / 2;
        ps.push_back(p);
    }
    const int tc = MapBlend::B_CH * MapBlend::B_CH;
    double at = 0.0, as[MapBlend::N_ST] = {};
    int an = 0, au = 0;
    std::printf("%-14s %9s %6s %9s %8s |", "view", "size", "chunks", "ms", "us/tile");
    for (int k = 0; k < MapBlend::N_ST; k++) std::printf(" %6s", G_ST[k]);
    std::printf("\n");
    for (size_t i = 0; i < ps.size(); i++) {
        const Pos &p = ps[i];
        std::vector<uint8_t> fr((size_t)p.w * p.h * 4);
        double bt = 1e30, bs[MapBlend::N_ST] = {};
        int bn = 0, bu = 0;
        for (int rep = 0; rep < N_REP; rep++) {
            m.clear();
            m.zero();
            const Clk::time_point a = Clk::now();
            const int n = m.draw(fr.data(), p.w, p.h, p.x, p.y);
            const double t = ms_of(a, Clk::now());
            if (t >= bt) continue;
            bt = t;
            bn = n;
            bu = m.uni();
            std::copy(m.st(), m.st() + MapBlend::N_ST, bs);
        }
        char vw[32], sz[32];
        std::snprintf(vw, sizeof(vw), "%d,%d", p.x, p.y);
        std::snprintf(sz, sizeof(sz), "%dx%d", p.w, p.h);
        std::printf("%-14s %9s %6d %9.1f %8.1f |", vw, sz, bn, bt, bn ? bt * 1000.0 / (bn * tc) : 0.0);
        for (int k = 0; k < MapBlend::N_ST; k++) std::printf(" %6.1f", bs[k]);
        std::printf("\n");
        at += bt;
        an += bn;
        au += bu;
        for (int k = 0; k < MapBlend::N_ST; k++) as[k] += bs[k];
        if (out) {
            char pa[512];
            std::snprintf(pa, sizeof(pa), "%s/blend_view_%zu.ppm", out, i);
            save(pa, fr, p.w, p.h);
        }
    }
    std::printf("total: %d chunks (%d one terrain), %.1f ms, %.2f ms/chunk, %.1f us/tile; per chunk ms:", an, au, at,
        an ? at / an : 0.0, an ? at * 1000.0 / (an * tc) : 0.0);
    for (int k = 0; k < MapBlend::N_ST; k++) std::printf(" %s %.2f", G_ST[k], an ? as[k] / an : 0.0);
    std::printf("\n");
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    bool bm = false;
    const char *out = nullptr;
    for (int i = 1; i < argc; i++) {
        if (!std::strcmp(argv[i], "-b")) bm = true;
        if (!std::strcmp(argv[i], "-o") && i + 1 < argc) out = argv[++i];
        if (!std::strcmp(argv[i], "-p") && i + 1 < argc) g_pos = argv[++i];
    }
    MapBlend m;
    const Clk::time_point t0 = Clk::now();
    if (!m.load(G_TERR, G_CLIM, G_DAT, G_BLD)) {
        std::fprintf(stderr, "load failed: %s\n", m.err().c_str());
        return 1;
    }
    std::printf("map %dx%d loaded in %.0f ms\n", m.cols(), m.rows(), ms_of(t0, Clk::now()));
    if (bm) return bench(m, out);
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Window *wnd = SDL_CreateWindow("Blend view", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W_W, W_H, 0);
    SDL_Renderer *rd = wnd ? SDL_CreateRenderer(wnd, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC) : nullptr;
    if (!rd) {
        std::fprintf(stderr, "SDL window: %s\n", SDL_GetError());
        return 1;
    }
    int w = W_W, h = W_H, x = 0, y = 0, pi = -1, nb = 0;
    SDL_Texture *tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, w, h);
    std::vector<uint8_t> fr((size_t)w * h * 4);
    std::vector<Pos> ps = rd_pos();
    if (ps.empty()) {
        m.home(x, y);
        x -= w / 2;
        y -= h / 2;
    } else {
        pi = (int)ps.size() - 1;
        x = ps[pi].x + ps[pi].w / 2 - w / 2;
        y = ps[pi].y + ps[pi].h / 2 - h / 2;
    }
    clamp(m, w, h, x, y);
    bool run = true, dirty = true;
    double ms = 0.0;
    while (run) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT || (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) run = false;
            if (e.type != SDL_KEYDOWN || e.key.repeat) {
                if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) {
                    int nw = w, nh = h;
                    SDL_GetRendererOutputSize(rd, &nw, &nh);
                    if (nw == w && nh == h) continue;
                    x += (w - nw) / 2;
                    y += (h - nh) / 2;
                    w = nw;
                    h = nh;
                    SDL_DestroyTexture(tf);
                    tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, w, h);
                    fr.assign((size_t)w * h * 4, 0);
                    clamp(m, w, h, x, y);
                    dirty = true;
                }
                continue;
            }
            const SDL_Keycode k = e.key.keysym.sym;
            if (k == SDLK_c) {
                m.clear();
                m.zero();
                dirty = true;
            }
            if (k == SDLK_f) {
                const bool fs = (SDL_GetWindowFlags(wnd) & SDL_WINDOW_FULLSCREEN_DESKTOP) != 0;
                SDL_SetWindowFullscreen(wnd, fs ? 0 : SDL_WINDOW_FULLSCREEN_DESKTOP);
            }
            if (k == SDLK_l) {
                log_pos(x, y, w, h);
                ps = rd_pos();
            }
            if ((k == SDLK_n || k == SDLK_p) && !ps.empty()) {
                pi = (pi + (k == SDLK_n ? 1 : (int)ps.size() - 1)) % (int)ps.size();
                x = ps[pi].x + ps[pi].w / 2 - w / 2;
                y = ps[pi].y + ps[pi].h / 2 - h / 2;
                clamp(m, w, h, x, y);
                dirty = true;
            }
        }
        const Uint8 *ks = SDL_GetKeyboardState(nullptr);
        const int sp = SPD * ((ks[SDL_SCANCODE_LSHIFT] || ks[SDL_SCANCODE_RSHIFT]) ? SPD_X : 1);
        const int dx = (ks[SDL_SCANCODE_RIGHT] ? sp : 0) - (ks[SDL_SCANCODE_LEFT] ? sp : 0);
        const int dy = (ks[SDL_SCANCODE_DOWN] ? sp : 0) - (ks[SDL_SCANCODE_UP] ? sp : 0);
        if (dx || dy) {
            const int ox = x, oy = y;
            x += dx;
            y += dy;
            clamp(m, w, h, x, y);
            dirty = dirty || x != ox || y != oy;
        }
        if (dirty) {
            const Clk::time_point a = Clk::now();
            nb = m.draw(fr.data(), w, h, x, y);
            ms = ms_of(a, Clk::now());
            SDL_UpdateTexture(tf, nullptr, fr.data(), w * 4);
            const int n = std::max(1, m.built());
            const double *st = m.st();
            char t[256];
            std::snprintf(t, sizeof(t), "Blend view  %d,%d  draw %.1f ms  new %d  kept %zu  per chunk %.1f ms: junc %.2f"
                " corn %.2f tex %.2f rim %.2f  (C clear, N/P pos, L log, F full)", x, y, ms, nb, m.chunks(),
                (st[0] + st[1] + st[2] + st[3] + st[4] + st[5]) / n, st[1] / n, st[2] / n, st[3] / n, st[4] / n);
            SDL_SetWindowTitle(wnd, t);
            dirty = false;
        }
        SDL_RenderCopy(rd, tf, nullptr, nullptr);
        SDL_RenderPresent(rd);
    }
    SDL_DestroyTexture(tf);
    SDL_DestroyRenderer(rd);
    SDL_DestroyWindow(wnd);
    SDL_Quit();
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
