//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

#include "mk8_tw_blend.h"

static const char *G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const char *G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const char *G_TEX = "/home/w/Projects/img-content";
static const char *G_BLD = "/home/w/Projects/rts-proto/gen_hill/dia_blend";
static const char *G_POS = "/home/w/Projects/rts-proto/gen_hill/map_art_pos.txt";
static const char *g_pos = G_POS;
static const char *G_MD[3] = {"tex", "labels", "rims"};
static const int W_W = 1600;
static const int W_H = 900;
static const int SPD = 24;
static const int SPD_X = 4;
static const int N_REP = 5;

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
    const int u = (int)std::floor((x + w / 2) / (double)Mk8Tw::U_DX + 0.5);
    const int v = (int)std::floor((y + h / 2) / (double)Mk8Tw::U_DY + 0.5), k = (u + v) & 1;
    std::fprintf(f, "%d %d %d %d %d %d\n", x, y, w, h, (v + k - u) / 2, (v + k + u) / 2);
    std::fclose(f);
}

static void clamp (const Mk8Tw &m, int w, int h, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - w));
    y = std::max(m.wy0(), std::min(y, m.wy1() - h));
}

static int pnt (const Mk8Tw &m, uint8_t *fr, int fw, int fh, int x, int y) {
    for (int fy = 0; fy < fh; fy++)
        for (int fx = 0; fx < fw; fx++) {
            uint8_t *o = fr + ((size_t)fy * fw + fx) * 4;
            m.px(x + fx, y + fy, o);
            o[3] = 255;
        }
    return fw * fh;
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

static int bench (Mk8Tw &m, const char *out, int md) {
    std::vector<Pos> ps = rd_pos();
    if (ps.empty()) {
        Pos p = {0, 0, W_W, W_H};
        m.home(p.x, p.y);
        p.x -= W_W / 2;
        p.y -= W_H / 2;
        ps.push_back(p);
    }
    double at = 0.0, ap = 0.0;
    long aj = 0, ak = 0, an = 0;
    std::printf("%-14s %9s %7s %7s %9s %8s %9s %8s\n", "view", "size", "tiles", "blended", "ms", "us/tile", "px ms",
        "ns/px");
    for (size_t i = 0; i < ps.size(); i++) {
        const Pos &p = ps[i];
        std::vector<uint8_t> fr((size_t)p.w * p.h * 4);
        double bt = 1e30;
        for (int rep = 0; rep < N_REP; rep++) {
            const Clk::time_point a = Clk::now();
            m.draw(fr.data(), p.w, p.h, p.x, p.y, md);
            bt = std::min(bt, ms_of(a, Clk::now()));
        }
        std::vector<uint8_t> fp((size_t)p.w * p.h * 4);
        double pt = 1e30;
        for (int rep = 0; rep < N_REP; rep++) {
            const Clk::time_point a = Clk::now();
            pnt(m, fp.data(), p.w, p.h, p.x, p.y);
            pt = std::min(pt, ms_of(a, Clk::now()));
        }
        char vw[32], sz[32];
        std::snprintf(vw, sizeof(vw), "%d,%d", p.x, p.y);
        std::snprintf(sz, sizeof(sz), "%dx%d", p.w, p.h);
        std::printf("%-14s %9s %7d %7d %9.2f %8.2f %9.2f %8.2f\n", vw, sz, m.tiles(), m.progd(), bt,
            bt * 1000.0 / m.tiles(), pt, pt * 1e6 / ((double)p.w * p.h));
        at += bt;
        ap += pt;
        an += (long)p.w * p.h;
        aj += m.tiles();
        ak += m.progd();
        if (out) {
            char pa[512];
            std::snprintf(pa, sizeof(pa), "%s/mk8_tw_view_%zu.ppm", out, i);
            save(pa, fr, p.w, p.h);
            std::snprintf(pa, sizeof(pa), "%s/mk8_tw_pnt_%zu.ppm", out, i);
            save(pa, fp, p.w, p.h);
        }
    }
    std::printf("total: %ld tiles (%ld blended), %.2f ms, %.2f us/tile; per pixel lookups %.2f ms, %.2f ns/px\n", aj, ak,
        at, aj ? at * 1000.0 / aj : 0.0, ap, an ? ap * 1e6 / an : 0.0);
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    bool bm = false;
    const char *out = nullptr;
    int md = 0;
    for (int i = 1; i < argc; i++) {
        if (!std::strcmp(argv[i], "-b")) bm = true;
        if (!std::strcmp(argv[i], "-o") && i + 1 < argc) out = argv[++i];
        if (!std::strcmp(argv[i], "-p") && i + 1 < argc) g_pos = argv[++i];
        if (!std::strcmp(argv[i], "-m") && i + 1 < argc) md = std::atoi(argv[++i]) % 3;
    }
    Mk8Tw m;
    const Clk::time_point t0 = Clk::now();
    if (!m.load(G_TERR, G_CLIM, G_TEX, G_BLD)) {
        std::fprintf(stderr, "load failed: %s\n", m.err().c_str());
        return 1;
    }
    std::printf("map %dx%d loaded in %.0f ms; %d programs baked in %.0f ms, %.1f MB\n", m.cols(), m.rows(),
        ms_of(t0, Clk::now()), m.progs(), m.bake_ms(), m.bytes() / 1e6);
    if (bm) return bench(m, out, md);
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Window *wnd = SDL_CreateWindow("Mk8 tile view", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W_W, W_H, 0);
    SDL_Renderer *rd = wnd ? SDL_CreateRenderer(wnd, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC) : nullptr;
    if (!rd) {
        std::fprintf(stderr, "SDL window: %s\n", SDL_GetError());
        return 1;
    }
    int w = W_W, h = W_H, x = 0, y = 0, pi = -1;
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
    bool run = true, dirty = true, pk = false;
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
            if (k == SDLK_m) {
                md = (md + 1) % 3;
                dirty = true;
            }
            if (k == SDLK_k) {
                pk = !pk;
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
            const int n = pk ? pnt(m, fr.data(), w, h, x, y) : m.draw(fr.data(), w, h, x, y, md);
            const double ms = ms_of(a, Clk::now());
            SDL_UpdateTexture(tf, nullptr, fr.data(), w * 4);
            char t[256];
            if (pk)
                std::snprintf(t, sizeof(t), "Mk8 tile view  %d,%d  per pixel  draw %.2f ms  %.2f ns/px  (K tiles, N/P pos, L log,"
                    " F full)", x, y, ms, ms * 1e6 / n);
            else
                std::snprintf(t, sizeof(t), "Mk8 tile view  %d,%d  %s  draw %.2f ms  %d tiles (%d blended)  %.2f us/tile"
                    "  (M mode, K per pixel, N/P pos, L log, F full)", x, y, G_MD[md], ms, n, m.progd(), ms * 1000.0 / n);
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
