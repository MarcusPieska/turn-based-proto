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
#include "map_view.h"

static const char *G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const char *G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_BLD = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/dia_blend";
static const char *G_MATE = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";
static const char *G_POS = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/map_art_pos.txt";
static const int W_W = 1600;
static const int W_H = 900;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void clamp (const MapArt &m, int w, int h, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - w));
    y = std::max(m.wy0(), std::min(y, m.wy1() - h));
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
    std::printf("map %dx%d loaded in %.0f ms, blend %s, trees %s, hill borders %zu\n", m.cols(), m.rows(), lm, bn,
        m.trees() ? "on" : "off", m.bpn());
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
    MapView v;
    if (!v.open() || !v.hold(m, bm)) {
        std::fprintf(stderr, "view failed: %s\n", v.err().c_str());
        v.close();
        return 1;
    }
    v.run();
    v.close();
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
