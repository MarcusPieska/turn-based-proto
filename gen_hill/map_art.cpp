//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>
#include <SDL2/SDL_image.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

#include "map_art.h"

static const char *G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const char *G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_BLD = "/home/w/Projects/rts-proto/gen_hill/dia_blend";
static const char *G_MATE = "/home/w/Projects/rts-proto/gen_hill/mates/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";
static const char *G_POS = "/home/w/Projects/rts-proto/gen_hill/map_art_pos.txt";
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

static void clamp (const MapArt &m, int w, int h, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - w));
    y = std::max(m.wy0(), std::min(y, m.wy1() - h));
}

static bool on_mini (int mx, int my, const SDL_Rect &mr) {
    return mx >= mr.x && my >= mr.y && mx < mr.x + mr.w && my < mr.y + mr.h;
}

static void go_mini (const MapArt &m, int w, int h, int mx, int my, const SDL_Rect &mr, int &x, int &y) {
    x = m.wx0() + (int)((long)(mx - mr.x) * (m.wx1() - m.wx0()) / mr.w) - w / 2;
    y = m.wy0() + (int)((long)(my - mr.y) * (m.wy1() - m.wy0()) / mr.h) - h / 2;
    clamp(m, w, h, x, y);
}

static int last_pos (int &x, int &y, int &w, int &h) {
    FILE *f = std::fopen(G_POS, "r");
    int a = 0, b = 0, c = 0, d = 0, n = 0;
    if (!f) return 0;
    while (std::fscanf(f, "%d %d %d %d %*d %*d", &a, &b, &c, &d) == 4) n++;
    std::fclose(f);
    if (!n || c < 1 || d < 1) return 0;
    x = a;
    y = b;
    w = c;
    h = d;
    return 1;
}

static int save_png (const char *path, const uint8_t *fr, int w, int h) {
    SDL_Surface *s = SDL_CreateRGBSurfaceWithFormat(0, w, h, 32, SDL_PIXELFORMAT_RGBA32);
    if (!s) return 0;
    for (int y = 0; y < h; y++) memcpy((uint8_t *)s->pixels + (size_t)y * s->pitch, fr + (size_t)y * w * 4, (size_t)w * 4);
    const int ok = IMG_SavePNG(s, path) == 0;
    SDL_FreeSurface(s);
    return ok;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    int bm = MapArt::B_TW, bk = 0, sn = 0;
    std::vector<const char *> ar;
    for (int i = 1; i < argc; i++) {
        if (!std::strcmp(argv[i], "tw") || !std::strcmp(argv[i], "jw")) bm = argv[i][0] == 'j' ? MapArt::B_JW : MapArt::B_TW;
        else if (!std::strcmp(argv[i], "bench")) bk = 1;
        else if (!std::strcmp(argv[i], "snap")) sn = 1;
        else ar.push_back(argv[i]);
    }
    const char *art = ar.size() > 0 ? ar[0] : G_ART;
    const char *terr = ar.size() > 1 ? ar[1] : G_TERR;
    const char *clim = ar.size() > 2 ? ar[2] : G_CLIM;
    MapArt m;
    auto t0 = std::chrono::steady_clock::now();
    if (!m.load(terr, clim, G_DAT, art, G_MATE, G_TEX, G_BLD, bm)) {
        std::fprintf(stderr, "load failed: %s\n", m.err().c_str());
        return 1;
    }
    auto t1 = std::chrono::steady_clock::now();
    const char *bn = m.bm() == MapArt::B_JW ? "mk8 jw" : "mk8 tw";
    const double lm = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::printf("map %dx%d loaded in %.0f ms, blend %s, trees %s\n", m.cols(), m.rows(), lm, bn, m.trees() ? "on" : "off");
    if (bk) {
        m.bench();
        return 0;
    }
    if (sn) {
        int x = 0, y = 0, w = W_W, h = W_H;
        if (!last_pos(x, y, w, h)) {
            std::fprintf(stderr, "snap: no position in %s\n", G_POS);
            return 1;
        }
        clamp(m, w, h, x, y);
        std::vector<uint8_t> fr((size_t)w * h * 4);
        m.draw(fr.data(), w, h, x, y);
        const char *out = "/home/w/Projects/map_art_snap.png";
        if (!save_png(out, fr.data(), w, h)) {
            std::fprintf(stderr, "snap failed: %s\n", IMG_GetError());
            return 1;
        }
        std::printf("snap %d,%d %dx%d -> %s\n", x, y, w, h, out);
        return 0;
    }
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
    int w = W_W, h = W_H;
    SDL_Texture *tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, w, h);
    SDL_Texture *tm = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STATIC, M_W, M_H);
    std::vector<uint8_t> fr((size_t)w * h * 4), mp((size_t)M_W * M_H * 4);
    m.mini(mp.data(), M_W, M_H);
    SDL_UpdateTexture(tm, nullptr, mp.data(), M_W * 4);
    SDL_Rect mr = {w - M_W - M_PAD, M_PAD, M_W, M_H};
    int x = 0, y = 0, n = 0;
    m.home(x, y);
    x -= w / 2;
    y -= h / 2;
    clamp(m, w, h, x, y);
    bool run = true, dirty = true, drag = false;
    double ms = 0.0;
    while (run) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT || (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) run = false;
            if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_r && !e.key.repeat && !(e.key.keysym.mod & KMOD_CTRL)) {
                m.rc(!m.rc());
                dirty = true;
            }
            if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_l && !e.key.repeat) {
                FILE *f = std::fopen(G_POS, "a");
                const int u = (int)std::floor((x + w / 2) / (double)MapArt::U_DX + 0.5);
                const int v = (int)std::floor((y + h / 2) / (double)MapArt::U_DY + 0.5), k = (u + v) & 1;
                if (f) std::fprintf(f, "%d %d %d %d %d %d\n", x, y, w, h, (v + k - u) / 2, (v + k + u) / 2);
                if (f) std::fclose(f);
            }
            if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_b && !e.key.repeat) {
                m.bl(!m.bl());
                dirty = true;
            }
            if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_f && !e.key.repeat && !(e.key.keysym.mod & KMOD_CTRL)) {
                const bool fs = (SDL_GetWindowFlags(wnd) & SDL_WINDOW_FULLSCREEN_DESKTOP) != 0;
                SDL_SetWindowFullscreen(wnd, fs ? 0 : SDL_WINDOW_FULLSCREEN_DESKTOP);
            }
            if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) {
                int nw = w, nh = h;
                SDL_GetRendererOutputSize(rd, &nw, &nh);
                if (nw != w || nh != h) {
                    x += (w - nw) / 2;
                    y += (h - nh) / 2;
                    w = nw;
                    h = nh;
                    SDL_DestroyTexture(tf);
                    tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, w, h);
                    fr.assign((size_t)w * h * 4, 0);
                    mr.x = w - M_W - M_PAD;
                    clamp(m, w, h, x, y);
                    dirty = true;
                }
            }
            if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && on_mini(e.button.x, e.button.y, mr)) {
                drag = true;
                go_mini(m, w, h, e.button.x, e.button.y, mr, x, y);
                dirty = true;
            }
            if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && !on_mini(e.button.x, e.button.y, mr)) {
                const Uint8 *ks = SDL_GetKeyboardState(nullptr);
                const int ct = (ks[SDL_SCANCODE_LCTRL] || ks[SDL_SCANCODE_RCTRL]) ? 1 : 0;
                const int rk = ks[SDL_SCANCODE_R] ? 1 : 0, fk = ks[SDL_SCANCODE_F] ? 1 : 0;
                if (ct && (rk || fk)) {
                    int tr = 0, tc = 0;
                    if (!m.hit(e.button.x + x, e.button.y + y, tr, tc)) std::printf("no tile\n");
                    else if (rk) m.tell(tr, tc);
                    else if (m.wood(tr, tc) < 0) std::printf("forest %d,%d unchanged\n", tr, tc);
                    else dirty = true;
                    std::fflush(stdout);
                }
            }
            if (e.type == SDL_MOUSEBUTTONUP && e.button.button == SDL_BUTTON_LEFT) drag = false;
            if (e.type == SDL_MOUSEMOTION && drag && on_mini(e.motion.x, e.motion.y, mr)) {
                go_mini(m, w, h, e.motion.x, e.motion.y, mr, x, y);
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
            auto a = std::chrono::steady_clock::now();
            n = m.draw(fr.data(), w, h, x, y);
            auto b = std::chrono::steady_clock::now();
            ms = std::chrono::duration<double, std::milli>(b - a).count();
            SDL_UpdateTexture(tf, nullptr, fr.data(), w * 4);
            char t[256];
            const char *rs = m.rc() ? "on" : "off", *bs = m.bl() ? "on" : "off";
            std::snprintf(t, sizeof(t), "Map art  view %d,%d  draw %.1f ms  panes %zu (+%d)  sprite px %d  pairs %zu"
                "  recur %s (R)  blend %s %s (B)  full (F)", x, y, ms, m.panes(), m.made(), n, m.art().pairs(), rs, bn, bs);
            SDL_SetWindowTitle(wnd, t);
            dirty = false;
        }
        SDL_RenderCopy(rd, tf, nullptr, nullptr);
        SDL_RenderCopy(rd, tm, nullptr, &mr);
        const double fx = (double)mr.w / (m.wx1() - m.wx0()), fy = (double)mr.h / (m.wy1() - m.wy0());
        const SDL_Rect vr = {mr.x + (int)((x - m.wx0()) * fx), mr.y + (int)((y - m.wy0()) * fy), std::max(2, (int)(w * fx)),
            std::max(2, (int)(h * fy))};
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
