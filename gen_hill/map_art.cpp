//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>

#include "map_art.h"

static const char *G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const char *G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_MATE = "/home/w/Projects/rts-proto/gen_hill/mates/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";
static const int W_W = 1600;
static const int W_H = 900;
static const int M_W = 400;
static const int M_H = 200;
static const int M_PAD = 10;
static const int SPD = 24;
static const int SPD_X = 4;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void clamp (const MapArt &m, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - W_W));
    y = std::max(m.wy0(), std::min(y, m.wy1() - W_H));
}

static bool on_mini (int mx, int my, const SDL_Rect &mr) {
    return mx >= mr.x && my >= mr.y && mx < mr.x + mr.w && my < mr.y + mr.h;
}

static void go_mini (const MapArt &m, int mx, int my, const SDL_Rect &mr, int &x, int &y) {
    x = m.wx0() + (int)((long)(mx - mr.x) * (m.wx1() - m.wx0()) / mr.w) - W_W / 2;
    y = m.wy0() + (int)((long)(my - mr.y) * (m.wy1() - m.wy0()) / mr.h) - W_H / 2;
    clamp(m, x, y);
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    const char *art = argc > 1 ? argv[1] : G_ART;
    const char *terr = argc > 2 ? argv[2] : G_TERR;
    const char *clim = argc > 3 ? argv[3] : G_CLIM;
    MapArt m;
    auto t0 = std::chrono::steady_clock::now();
    if (!m.load(terr, clim, G_DAT, art, G_MATE, G_TEX)) {
        std::fprintf(stderr, "load failed: %s\n", m.err().c_str());
        return 1;
    }
    auto t1 = std::chrono::steady_clock::now();
    std::printf("map %dx%d loaded in %.0f ms\n", m.cols(), m.rows(), std::chrono::duration<double, std::milli>(t1 - t0).count());
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Window *wnd = SDL_CreateWindow("Map art", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W_W, W_H, 0);
    SDL_Renderer *rd = wnd ? SDL_CreateRenderer(wnd, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC) : nullptr;
    if (!rd) {
        std::fprintf(stderr, "SDL window: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Texture *tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, W_W, W_H);
    SDL_Texture *tm = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STATIC, M_W, M_H);
    std::vector<uint8_t> fr((size_t)W_W * W_H * 4), mp((size_t)M_W * M_H * 4);
    m.mini(mp.data(), M_W, M_H);
    SDL_UpdateTexture(tm, nullptr, mp.data(), M_W * 4);
    const SDL_Rect mr = {W_W - M_W - M_PAD, M_PAD, M_W, M_H};
    int x = 0, y = 0, n = 0;
    m.home(x, y);
    x -= W_W / 2;
    y -= W_H / 2;
    clamp(m, x, y);
    bool run = true, dirty = true, drag = false;
    double ms = 0.0;
    while (run) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT || (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) run = false;
            if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_r && !e.key.repeat) {
                m.rc(!m.rc());
                dirty = true;
            }
            if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && on_mini(e.button.x, e.button.y, mr)) {
                drag = true;
                go_mini(m, e.button.x, e.button.y, mr, x, y);
                dirty = true;
            }
            if (e.type == SDL_MOUSEBUTTONUP && e.button.button == SDL_BUTTON_LEFT) drag = false;
            if (e.type == SDL_MOUSEMOTION && drag && on_mini(e.motion.x, e.motion.y, mr)) {
                go_mini(m, e.motion.x, e.motion.y, mr, x, y);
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
            clamp(m, x, y);
            dirty = dirty || x != ox || y != oy;
        }
        if (dirty) {
            auto a = std::chrono::steady_clock::now();
            n = m.draw(fr.data(), W_W, W_H, x, y);
            auto b = std::chrono::steady_clock::now();
            ms = std::chrono::duration<double, std::milli>(b - a).count();
            SDL_UpdateTexture(tf, nullptr, fr.data(), W_W * 4);
            char t[160];
            std::snprintf(t, sizeof(t), "Map art   view %d,%d   draw %.1f ms   sprite px %d   fused pairs %zu   recur %s (R)", x,
                y, ms, n, m.art().pairs(), m.rc() ? "on" : "off");
            SDL_SetWindowTitle(wnd, t);
            dirty = false;
        }
        SDL_RenderCopy(rd, tf, nullptr, nullptr);
        SDL_RenderCopy(rd, tm, nullptr, &mr);
        const double fx = (double)mr.w / (m.wx1() - m.wx0()), fy = (double)mr.h / (m.wy1() - m.wy0());
        const SDL_Rect vr = {mr.x + (int)((x - m.wx0()) * fx), mr.y + (int)((y - m.wy0()) * fy), std::max(2, (int)(W_W * fx)),
            std::max(2, (int)(W_H * fy))};
        SDL_SetRenderDrawColor(rd, 255, 255, 255, 255);
        SDL_RenderDrawRect(rd, &vr);
        SDL_SetRenderDrawColor(rd, 90, 90, 90, 255);
        SDL_RenderDrawRect(rd, &mr);
        SDL_RenderPresent(rd);
    }
    SDL_DestroyTexture(tm);
    SDL_DestroyTexture(tf);
    SDL_DestroyRenderer(rd);
    SDL_DestroyWindow(wnd);
    SDL_Quit();
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
