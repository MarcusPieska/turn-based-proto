//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "mk8_jw_blend.h"

static const char *G_TEX = "/home/w/Projects/img-content";
static const char *G_BLD = "/home/w/Projects/rts-proto/gen_hill/dia_blend";
static const char *G_MD[3] = {"tex", "labels", "rims"};
static const int G_LD[4] = {TER_GRASSLANDS, TER_PLAINS, TER_BLACKSOIL, TER_DESERT};
static const int G_WT[4] = {TER_OCEAN, TER_COAST, TER_SEA, TER_INLAND_LAKE};
static const int W_W = 1600;
static const int W_H = 900;
static const int S_K = 3;
static const int N_PR = 4;
static const int GAP = 24;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void ter (int k, int o, int *t) {
    const int cl[4] = {0, k >> 8 & 3, k >> 6 & 3, k >> 4 & 3};
    for (int q = 0; q < 4; q++) t[q] = (k >> cl[q] & 1) ? G_WT[(cl[q] + o) % 4] : G_LD[(cl[q] + o) % 4];
}

static std::string dsc (int k) {
    const int cl[4] = {0, k >> 8 & 3, k >> 6 & 3, k >> 4 & 3};
    std::string s = "nw ne sw se ";
    for (int q = 0; q < 4; q++) s += (char)('A' + cl[q]);
    s += "  water ";
    for (int j = 0; j < 4; j++)
        if (k >> j & 1) s += (char)('A' + j);
    return s;
}

static void draw (const Mk8Jw &m, std::vector<uint8_t> &fr, int w, int h, int k, int o, int md) {
    std::fill((uint32_t *)fr.data(), (uint32_t *)fr.data() + (size_t)w * h, 0xff2a2a2au);
    const int tw = Mk8Jw::T_W, th = Mk8Jw::T_H, cw = tw * S_K + GAP, chh = th * S_K + GAP;
    std::vector<uint8_t> js((size_t)tw * th * 4);
    int t[4];
    ter(k, o, t);
    for (int i = 0; i < m.picks(k); i++) {
        std::fill((uint32_t *)js.data(), (uint32_t *)js.data() + (size_t)tw * th, 0xff2a2a2au);
        m.put(js.data(), tw, th, 0, 0, i * 37 % Mk8Jw::X_W, i * 23 % Mk8Jw::X_H, t, m.prog(k, i), md);
        const int x0 = GAP + i % N_PR * cw, y0 = GAP + i / N_PR * chh;
        for (int y = 0; y < th * S_K && y0 + y < h; y++)
            for (int x = 0; x < tw * S_K && x0 + x < w; x++)
                memcpy(&fr[((size_t)(y0 + y) * w + x0 + x) * 4], &js[((size_t)(y / S_K) * tw + x / S_K) * 4], 4);
    }
}

static void save (const char *path, const std::vector<uint8_t> &fr, int w, int h) {
    std::FILE *f = std::fopen(path, "wb");
    if (!f) return;
    std::fprintf(f, "P6\n%d %d\n255\n", w, h);
    for (int i = 0; i < w * h; i++) std::fwrite(&fr[(size_t)i * 4], 1, 3, f);
    std::fclose(f);
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    Mk8Jw m;
    if (!m.ld_tex(G_TEX) || !m.bake(G_BLD)) {
        std::fprintf(stderr, "load failed: %s\n", m.err().c_str());
        return 1;
    }
    const std::vector<int> &ks = m.keys();
    std::printf("%zu keys, %d programs baked in %.0f ms, %.1f MB\n", ks.size(), m.progs(), m.bake_ms(), m.bytes() / 1e6);
    std::vector<uint8_t> fr((size_t)W_W * W_H * 4);
    if (argc > 2 && !std::strcmp(argv[1], "-o")) {
        for (size_t i = 0; i < ks.size(); i++)
            for (int md = 0; md < 3; md++) {
                draw(m, fr, W_W, W_H, ks[i], 0, md);
                char pa[512];
                std::snprintf(pa, sizeof(pa), "%s/mk8_jw_prev_%03zu_%d.ppm", argv[2], i, md);
                save(pa, fr, W_W, W_H);
            }
        return 0;
    }
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Window *wnd = SDL_CreateWindow("Mk8 programs", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W_W, W_H, 0);
    SDL_Renderer *rd = wnd ? SDL_CreateRenderer(wnd, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC) : nullptr;
    if (!rd) {
        std::fprintf(stderr, "SDL window: %s\n", SDL_GetError());
        return 1;
    }
    SDL_Texture *tf = SDL_CreateTexture(rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, W_W, W_H);
    int ki = 0, o = 0, md = 1;
    bool run = true, dirty = true;
    while (run) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT || (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) run = false;
            if (e.type != SDL_KEYDOWN) continue;
            const SDL_Keycode k = e.key.keysym.sym;
            const int n = (int)ks.size();
            if (k == SDLK_RIGHT || k == SDLK_DOWN) ki = (ki + 1) % n;
            if (k == SDLK_LEFT || k == SDLK_UP) ki = (ki + n - 1) % n;
            if (k == SDLK_PAGEDOWN) ki = (ki + 10) % n;
            if (k == SDLK_PAGEUP) ki = (ki + n - 10 % n) % n;
            if (k == SDLK_m) md = (md + 1) % 3;
            if (k == SDLK_t) o = (o + 1) % 4;
            if (k == SDLK_s) save("mk8_jw_prev.ppm", fr, W_W, W_H);
            dirty = true;
        }
        if (dirty) {
            draw(m, fr, W_W, W_H, ks[ki], o, md);
            SDL_UpdateTexture(tf, nullptr, fr.data(), W_W * 4);
            char t[256];
            std::snprintf(t, sizeof(t), "Mk8 programs  key %d/%zu  %s  %d picks  %s  (arrows/PgUp/PgDn key, M mode, T terrains,"
                " S save)  red nw, green ne, blue sw, yellow se, beige sand", ki + 1, ks.size(), dsc(ks[ki]).c_str(),
                m.picks(ks[ki]), G_MD[md]);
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
