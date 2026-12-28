//================================================================================================================================
//=> - 12x12 farm board drawn by MapArt, with hit testing in world pixels -
//================================================================================================================================

#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include "map_art.h"

static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_BLD = "/home/w/Projects/rts-proto/gen_hill/dia_blend";
static const char *G_MATE = "/home/w/Projects/rts-proto/gen_hill/mates/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";

static MapArt *G_MAP = nullptr;
static std::string G_ERR;
static std::string G_DIR;

//================================================================================================================================
//=> - C API -
//================================================================================================================================

extern "C" {

int fb_open (const char *dir) {
    if (G_MAP) return 1;
    if (!dir || !dir[0]) {
        G_ERR = "map dir";
        return 0;
    }
    G_DIR = dir;
    G_MAP = new MapArt();
    const std::string terr = G_DIR + "/terrain.ppm", clim = G_DIR + "/climate.ppm";
    if (!G_MAP->load(terr, clim, G_DAT, G_ART, G_MATE, G_TEX, G_BLD, MapArt::B_TW)) {
        G_ERR = G_MAP->err();
        delete G_MAP;
        G_MAP = nullptr;
        return 0;
    }
    G_ERR.clear();
    return 1;
}

void fb_close () {
    delete G_MAP;
    G_MAP = nullptr;
}

const char *fb_err () {
    return G_ERR.c_str();
}

int fb_maps (const char *dir) {
    if (!G_MAP) return fb_open(dir);
    const std::string terr = std::string(dir) + "/terrain.ppm", clim = std::string(dir) + "/climate.ppm";
    if (!G_MAP->maps(terr, clim)) {
        G_ERR = G_MAP->err();
        return 0;
    }
    G_DIR = dir;
    G_ERR.clear();
    return 1;
}

void fb_span (int *w, int *h, int *x0, int *y0) {
    if (!G_MAP) {
        *w = *h = *x0 = *y0 = 0;
        return;
    }
    *x0 = G_MAP->wx0();
    *y0 = G_MAP->wy0();
    *w = G_MAP->wx1() - G_MAP->wx0();
    *h = G_MAP->wy1() - G_MAP->wy0();
}

int fb_hit (int px, int py) {
    int r = 0, c = 0;
    if (!G_MAP || !G_MAP->hit(px + G_MAP->wx0(), py + G_MAP->wy0(), r, c)) return -1;
    return r * G_MAP->cols() + c;
}

void fb_farms (const uint8_t *on, const uint8_t *rgba, int cw, int ch, const int16_t *dx, const int16_t *dy) {
    if (!G_MAP) return;
    G_MAP->crops(on, rgba, cw, ch, dx, dy);
}

void fb_draw (uint8_t *dst, int w, int h) {
    if (!G_MAP || w < 1 || h < 1) return;
    std::vector<uint8_t> fr((size_t)w * h * 4);
    G_MAP->draw(fr.data(), w, h, G_MAP->wx0(), G_MAP->wy0());
    for (int i = 0; i < w * h; i++) {
        dst[i * 3] = fr[i * 4];
        dst[i * 3 + 1] = fr[i * 4 + 1];
        dst[i * 3 + 2] = fr[i * 4 + 2];
    }
}

}

//================================================================================================================================
//=> - End -
//================================================================================================================================
