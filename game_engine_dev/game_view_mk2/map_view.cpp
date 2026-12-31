//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <vector>

#include "game_array_simple.h"
#include "game_primitives.h"
#include "map_overlay_enum.h"
#include "map_view.h"

static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_BLD = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/dia_blend";
static const char *G_MATE = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";
static const char *G_POS = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/map_art_pos.txt";
static const int M_W = 400;
static const int M_H = 200;
static const int M_PAD = 10;
static const int SPD = 24;
static const int SPD_X = 4;
static const int E_MG = 50;
static const int E_SP = 8;
static const int Z_MIN = 50;
static const int Z_MAX = 200;
static const int Z_STEP = 10;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void view_sz (int w, int h, int z, int &vw, int &vh) {
    vw = std::max(1, w * 100 / z);
    vh = std::max(1, h * 100 / z);
}

static int to_wld (int s, int view, int win) {
    return (int)((long)s * view / std::max(1, win));
}

static int to_scr (int wld, int view, int win) {
    return (int)((long)wld * win / std::max(1, view));
}

static void tile_xy (int r, int c, int &cx, int &cy) {
    cx = (c - r) * MapArt::U_DX;
    cy = (c + r) * MapArt::U_DY;
}

static void draw_dia (SDL_Renderer *rd, int camx, int camy, int vw, int vh, int w, int h, int r, int c) {
    int cx = 0, cy = 0;
    tile_xy(r, c, cx, cy);
    const int sx = to_scr(cx - camx, vw, w), sy = to_scr(cy - camy, vh, h);
    const int hx = std::max(1, to_scr(MapArt::U_DX, vw, w)), hy = std::max(1, to_scr(MapArt::U_DY, vh, h));
    SDL_RenderDrawLine(rd, sx, sy - hy, sx + hx, sy);
    SDL_RenderDrawLine(rd, sx + hx, sy, sx, sy + hy);
    SDL_RenderDrawLine(rd, sx, sy + hy, sx - hx, sy);
    SDL_RenderDrawLine(rd, sx - hx, sy, sx, sy - hy);
}

static void draw_grid (SDL_Renderer *rd, const MapArt &m, int camx, int camy, int vw, int vh, int w, int h) {
    const int xs[4] = {camx, camx + vw, camx, camx + vw};
    const int ys[4] = {camy, camy, camy + vh, camy + vh};
    int r0 = m.rows(), r1 = 0, c0 = m.cols(), c1 = 0;
    for (int i = 0; i < 4; i++) {
        const double fu = xs[i] / (double)MapArt::U_DX, fv = ys[i] / (double)MapArt::U_DY;
        const int rr = (int)std::floor((fv - fu) * 0.5), cc = (int)std::floor((fv + fu) * 0.5);
        r0 = std::min(r0, rr);
        r1 = std::max(r1, rr);
        c0 = std::min(c0, cc);
        c1 = std::max(c1, cc);
    }
    r0 = std::max(0, r0 - 4);
    c0 = std::max(0, c0 - 4);
    r1 = std::min(m.rows() - 1, r1 + 4);
    c1 = std::min(m.cols() - 1, c1 + 4);
    SDL_SetRenderDrawColor(rd, 20, 20, 20, 180);
    for (int r = r0; r <= r1; r++)
        for (int c = c0; c <= c1; c++) {
            const int kd = m.kd(r, c);
            if (kd == 2) continue;
            if (kd == 1) {
                int ox = 0, oy = 0, n = 0;
                const uint8_t *xy = nullptr;
                if (!m.hbd(r, c, ox, oy, xy, n)) continue;
                for (int i = 0; i < n; i++) {
                    const int wx = ox + xy[i * 2], wy = oy + xy[i * 2 + 1];
                    const int sx = to_scr(wx - camx, vw, w), sy = to_scr(wy - camy, vh, h);
                    const int ex = to_scr(wx - camx + 1, vw, w), ey = to_scr(wy - camy + 1, vh, h);
                    const SDL_Rect pr = {sx, sy, std::max(1, ex - sx), std::max(1, ey - sy)};
                    SDL_RenderFillRect(rd, &pr);
                }
                continue;
            }
            int cx = 0, cy = 0;
            tile_xy(r, c, cx, cy);
            if (cx + MapArt::U_DX < camx || cx - MapArt::U_DX >= camx + vw) continue;
            if (cy + MapArt::U_DY < camy || cy - MapArt::U_DY >= camy + vh) continue;
            draw_dia(rd, camx, camy, vw, vh, w, h, r, c);
        }
}

static void draw_sel (SDL_Renderer *rd, const MapArt &m, int camx, int camy, int vw, int vh, int w, int h, int sr, int sc) {
    static const int NB[8][2] = {{-1, 0}, {0, 1}, {1, 0}, {0, -1}, {-1, 1}, {1, 1}, {1, -1}, {-1, -1}};
    if (sr < 0 || sc < 0) return;
    for (int i = 0; i < 8; i++) {
        const int rr = sr + NB[i][0], cc = sc + NB[i][1];
        if (rr < 0 || cc < 0 || rr >= m.rows() || cc >= m.cols()) continue;
        if (i < 4) SDL_SetRenderDrawColor(rd, 0, 255, 0, 255);
        else SDL_SetRenderDrawColor(rd, 0, 160, 0, 255);
        draw_dia(rd, camx, camy, vw, vh, w, h, rr, cc);
    }
    SDL_SetRenderDrawColor(rd, 80, 255, 80, 255);
    draw_dia(rd, camx, camy, vw, vh, w, h, sr, sc);
}

static int on_mini (int mx, int my, const int *mr) {
    return mx >= mr[0] && my >= mr[1] && mx < mr[0] + mr[2] && my < mr[1] + mr[3];
}

//================================================================================================================================
//=> - MapView -
//================================================================================================================================

bool MapView::fail (const std::string &e) {
    m_err = e;
    return false;
}

MapArt &MapView::art () {
    return m_mp ? *m_mp : m_own;
}

bool MapView::fit () {
    if (m_tf) SDL_DestroyTexture(m_tf);
    m_tf = SDL_CreateTexture(m_rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, m_vw, m_vh);
    m_fr.assign((size_t)m_vw * m_vh * 4, 0);
    return m_tf != nullptr;
}

void MapView::clamp () {
    MapArt &m = art();
    m_x = std::max(m.wx0(), std::min(m_x, m.wx1() - m_vw));
    m_y = std::max(m.wy0(), std::min(m_y, m.wy1() - m_vh));
}

void MapView::home () {
    art().home(m_x, m_y);
    m_x -= m_vw / 2;
    m_y -= m_vh / 2;
    clamp();
}

void MapView::mini () {
    m_mn.assign((size_t)M_W * M_H * 4, 0);
    art().mini(m_mn.data(), M_W, M_H);
    if (m_tm) SDL_UpdateTexture(m_tm, nullptr, m_mn.data(), M_W * 4);
}

bool MapView::open () {
    if (SDL_Init(SDL_INIT_VIDEO) != 0) return fail(SDL_GetError());
    m_wnd = SDL_CreateWindow("Map art", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, m_w, m_h, 0);
    m_rd = m_wnd ? SDL_CreateRenderer(m_wnd, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC) : nullptr;
    if (!m_rd) return fail(SDL_GetError());
    view_sz(m_w, m_h, m_z, m_vw, m_vh);
    m_tm = SDL_CreateTexture(m_rd, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STATIC, M_W, M_H);
    if (!fit() || !m_tm) return fail(SDL_GetError());
    m_mr[0] = m_w - M_W - M_PAD;
    m_mr[1] = M_PAD;
    m_mr[2] = M_W;
    m_mr[3] = M_H;
    m_mp = &m_own;
    m_err.clear();
    return true;
}

bool MapView::hold (MapArt &m, int bm) {
    m_mp = &m;
    m_bm = bm;
    home();
    mini();
    m_dirty = 1;
    m_err.clear();
    return true;
}

bool MapView::ppm (const char *terr, const char *clim, const char *art, int bm) {
    m_bm = bm;
    m_artp = art && art[0] ? art : G_ART;
    m_mp = &m_own;
    auto t0 = std::chrono::steady_clock::now();
    if (!m_own.load(terr, clim, G_DAT, m_artp, G_MATE, G_TEX, G_BLD, bm)) return fail(m_own.err());
    auto t1 = std::chrono::steady_clock::now();
    const double lm = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::printf("map %dx%d loaded in %.0f ms, blend %s, trees %s, hill borders %zu\n", m_own.cols(), m_own.rows(), lm,
        m_own.bm() == MapArt::B_JW ? "mk8 jw" : "mk8 tw", m_own.trees() ? "on" : "off", m_own.bpn());
    home();
    mini();
    m_dirty = 1;
    m_err.clear();
    return true;
}

bool MapView::feed (const GameArraySimple &map, const CityArray *ct, const UnitAddVector *un) {
    m_ct = ct;
    m_un = un;
    m_map = &map;
    (void)m_ct;
    (void)m_un;
    m_mp = &m_own;
    if (!m_own.cols()) {
        auto t0 = std::chrono::steady_clock::now();
        if (!m_own.load(map, G_DAT, m_artp.empty() ? G_ART : m_artp.c_str(), G_MATE, G_TEX, G_BLD, m_bm))
            return fail(m_own.err());
        auto t1 = std::chrono::steady_clock::now();
        const double lm = std::chrono::duration<double, std::milli>(t1 - t0).count();
        std::printf("map %dx%d loaded in %.0f ms, blend %s, trees %s, hill borders %zu\n", m_own.cols(), m_own.rows(), lm,
            m_own.bm() == MapArt::B_JW ? "mk8 jw" : "mk8 tw", m_own.trees() ? "on" : "off", m_own.bpn());
        home();
    } else if (!m_own.maps(map)) return fail(m_own.err());
    mini();
    m_dirty = 1;
    m_err.clear();
    return true;
}

void MapView::marks () {
    if (!m_map) return;
    MapArt &m = art();
    const int xs[4] = {m_x, m_x + m_vw, m_x, m_x + m_vw};
    const int ys[4] = {m_y, m_y, m_y + m_vh, m_y + m_vh};
    int r0 = m.rows(), r1 = 0, c0 = m.cols(), c1 = 0;
    for (int i = 0; i < 4; i++) {
        const double fu = xs[i] / (double)MapArt::U_DX, fv = ys[i] / (double)MapArt::U_DY;
        const int rr = (int)std::floor((fv - fu) * 0.5), cc = (int)std::floor((fv + fu) * 0.5);
        r0 = std::min(r0, rr);
        r1 = std::max(r1, rr);
        c0 = std::min(c0, cc);
        c1 = std::max(c1, cc);
    }
    r0 = std::max(0, r0 - 2);
    c0 = std::max(0, c0 - 2);
    r1 = std::min(m.rows() - 1, r1 + 2);
    c1 = std::min(m.cols() - 1, c1 + 2);
    for (int r = r0; r <= r1; r++)
        for (int c = c0; c <= c1; c++) {
            int cx = 0, cy = 0;
            tile_xy(r, c, cx, cy);
            const u16 ov = m_map->get_overlay((u16)c, (u16)r);
            if (ov == (u16)MapOverlay::City) {
                SDL_SetRenderDrawColor(m_rd, 240, 80, 80, 255);
                draw_dia(m_rd, m_x, m_y, m_vw, m_vh, m_w, m_h, r, c);
            }
            if (m_map->get_unit_hd((u16)c, (u16)r) == U16_KEY_NULL) continue;
            SDL_SetRenderDrawColor(m_rd, 240, 220, 80, 255);
            const int sx = to_scr(cx - m_x, m_vw, m_w), sy = to_scr(cy - m_y, m_vh, m_h);
            const SDL_Rect pr = {sx - 2, sy - 2, 5, 5};
            SDL_RenderFillRect(m_rd, &pr);
        }
}

int MapView::tick () {
    if (!m_rd || !m_mp) return -1;
    MapArt &m = art();
    m_key = 0;
    SDL_Event e;
    while (SDL_PollEvent(&e)) {
        if (e.type == SDL_QUIT || (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) return -1;
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_r && !e.key.repeat && !(e.key.keysym.mod & KMOD_CTRL)) {
            m.rc(!m.rc());
            m_dirty = 1;
        }
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_l && !e.key.repeat) {
            FILE *f = std::fopen(G_POS, "a");
            const int u = (int)std::floor((m_x + m_vw / 2) / (double)MapArt::U_DX + 0.5);
            const int v = (int)std::floor((m_y + m_vh / 2) / (double)MapArt::U_DY + 0.5), k = (u + v) & 1;
            if (f) std::fprintf(f, "%d %d %d %d %d %d\n", m_x, m_y, m_vw, m_vh, (v + k - u) / 2, (v + k + u) / 2);
            if (f) std::fclose(f);
        }
        if (e.type == SDL_KEYDOWN && !e.key.repeat
            && (e.key.keysym.sym == SDLK_PLUS || e.key.keysym.sym == SDLK_EQUALS || e.key.keysym.sym == SDLK_KP_PLUS
                || e.key.keysym.sym == SDLK_MINUS || e.key.keysym.sym == SDLK_KP_MINUS)) {
            const int nz = (e.key.keysym.sym == SDLK_MINUS || e.key.keysym.sym == SDLK_KP_MINUS)
                ? std::max(Z_MIN, m_z - Z_STEP) : std::min(Z_MAX, m_z + Z_STEP);
            if (nz != m_z) {
                const int cx = m_x + m_vw / 2, cy = m_y + m_vh / 2;
                m_z = nz;
                view_sz(m_w, m_h, m_z, m_vw, m_vh);
                if (!fit()) return -1;
                m_x = cx - m_vw / 2;
                m_y = cy - m_vh / 2;
                clamp();
                m_dirty = 1;
            }
        }
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_b && !e.key.repeat) {
            m.bl(!m.bl());
            m_dirty = 1;
        }
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_g && !e.key.repeat) m_grid = !m_grid;
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_o && !e.key.repeat && (e.key.keysym.mod & KMOD_CTRL)) {
            m.os(!m.os());
            m_dirty = 1;
        }
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_c && !e.key.repeat && m_sr >= 0 && m_sc >= 0) {
            int cx = 0, cy = 0;
            tile_xy(m_sr, m_sc, cx, cy);
            m_x = cx - m_vw / 2;
            m_y = cy - m_vh / 2;
            clamp();
            m_dirty = 1;
        }
        if (e.type == SDL_KEYDOWN && !e.key.repeat && (e.key.keysym.sym == SDLK_n || e.key.keysym.sym == SDLK_m))
            m_key = (int)e.key.keysym.sym;
        if (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_f && !e.key.repeat && !(e.key.keysym.mod & KMOD_CTRL)) {
            const bool fs = (SDL_GetWindowFlags(m_wnd) & SDL_WINDOW_FULLSCREEN_DESKTOP) != 0;
            SDL_SetWindowFullscreen(m_wnd, fs ? 0 : SDL_WINDOW_FULLSCREEN_DESKTOP);
        }
        if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) {
            int nw = m_w, nh = m_h;
            SDL_GetRendererOutputSize(m_rd, &nw, &nh);
            if (nw != m_w || nh != m_h) {
                const int cx = m_x + m_vw / 2, cy = m_y + m_vh / 2;
                m_w = nw;
                m_h = nh;
                view_sz(m_w, m_h, m_z, m_vw, m_vh);
                if (!fit()) return -1;
                m_x = cx - m_vw / 2;
                m_y = cy - m_vh / 2;
                m_mr[0] = m_w - M_W - M_PAD;
                clamp();
                m_dirty = 1;
            }
        }
        if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && on_mini(e.button.x, e.button.y, m_mr)) {
            m_drag = 1;
            m_x = m.wx0() + (int)((long)(e.button.x - m_mr[0]) * (m.wx1() - m.wx0()) / m_mr[2]) - m_vw / 2;
            m_y = m.wy0() + (int)((long)(e.button.y - m_mr[1]) * (m.wy1() - m.wy0()) / m_mr[3]) - m_vh / 2;
            clamp();
            m_dirty = 1;
        }
        if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && !on_mini(e.button.x, e.button.y, m_mr)) {
            const Uint8 *ks = SDL_GetKeyboardState(nullptr);
            const int ct = (ks[SDL_SCANCODE_LCTRL] || ks[SDL_SCANCODE_RCTRL]) ? 1 : 0;
            const int rk = ks[SDL_SCANCODE_R] ? 1 : 0, fk = ks[SDL_SCANCODE_F] ? 1 : 0;
            int tr = 0, tc = 0;
            if (!m.hit(m_x + to_wld(e.button.x, m_vw, m_w), m_y + to_wld(e.button.y, m_vh, m_h), tr, tc))
                std::printf("no tile\n");
            else if (ct && rk) m.tell(tr, tc);
            else if (ct && fk) {
                if (m.wood(tr, tc) < 0) std::printf("forest %d,%d unchanged\n", tr, tc);
                else m_dirty = 1;
            } else {
                m_sr = tr;
                m_sc = tc;
            }
            std::fflush(stdout);
        }
        if (e.type == SDL_MOUSEBUTTONUP && e.button.button == SDL_BUTTON_LEFT) m_drag = 0;
        if (e.type == SDL_MOUSEMOTION && m_drag && on_mini(e.motion.x, e.motion.y, m_mr)) {
            m_x = m.wx0() + (int)((long)(e.motion.x - m_mr[0]) * (m.wx1() - m.wx0()) / m_mr[2]) - m_vw / 2;
            m_y = m.wy0() + (int)((long)(e.motion.y - m_mr[1]) * (m.wy1() - m.wy0()) / m_mr[3]) - m_vh / 2;
            clamp();
            m_dirty = 1;
        }
    }
    const Uint8 *ks = SDL_GetKeyboardState(nullptr);
    const int sp = std::max(1, SPD * 100 / m_z) * ((ks[SDL_SCANCODE_LSHIFT] || ks[SDL_SCANCODE_RSHIFT]) ? SPD_X : 1);
    const int dx = (ks[SDL_SCANCODE_RIGHT] ? sp : 0) - (ks[SDL_SCANCODE_LEFT] ? sp : 0);
    const int dy = (ks[SDL_SCANCODE_DOWN] ? sp : 0) - (ks[SDL_SCANCODE_UP] ? sp : 0);
    if (dx || dy) {
        const int ox = m_x, oy = m_y;
        m_x += dx;
        m_y += dy;
        clamp();
        m_dirty = m_dirty || m_x != ox || m_y != oy;
    }
    int gx = 0, gy = 0, wx0 = 0, wy0 = 0;
    SDL_GetGlobalMouseState(&gx, &gy);
    SDL_GetWindowPosition(m_wnd, &wx0, &wy0);
    const int mx = gx - wx0, my = gy - wy0;
    if (!m_drag && mx >= 0 && my >= 0 && mx < m_w && my < m_h && !on_mini(mx, my, m_mr)) {
        int ex = 0, ey = 0;
        if (mx < E_MG) ex = -(E_SP + (E_MG - mx) / 5);
        else if (mx >= m_w - E_MG) ex = E_SP + (mx - (m_w - E_MG)) / 5;
        if (my < E_MG) ey = -(E_SP + (E_MG - my) / 5);
        else if (my >= m_h - E_MG) ey = E_SP + (my - (m_h - E_MG)) / 5;
        ex = ex * 100 / m_z;
        ey = ey * 100 / m_z;
        if (ks[SDL_SCANCODE_LSHIFT] || ks[SDL_SCANCODE_RSHIFT]) {
            ex *= SPD_X;
            ey *= SPD_X;
        }
        if (ex || ey) {
            const int ox = m_x, oy = m_y;
            m_x += ex;
            m_y += ey;
            clamp();
            m_dirty = m_dirty || m_x != ox || m_y != oy;
        }
    }
    if (!m.cols()) {
        SDL_RenderClear(m_rd);
        SDL_RenderPresent(m_rd);
        return m_key;
    }
    if (m_dirty) {
        auto a = std::chrono::steady_clock::now();
        const int n = m.draw(m_fr.data(), m_vw, m_vh, m_x, m_y);
        auto b = std::chrono::steady_clock::now();
        m_ms = std::chrono::duration<double, std::milli>(b - a).count();
        SDL_UpdateTexture(m_tf, nullptr, m_fr.data(), m_vw * 4);
        char t[256];
        const char *bn = m.bm() == MapArt::B_JW ? "mk8 jw" : "mk8 tw";
        const char *rs = m.rc() ? "on" : "off", *bs = m.bl() ? "on" : "off";
        std::snprintf(t, sizeof(t), "Map art  view %d,%d  zoom %d  draw %.1f ms  panes %zu (+%d)  sprite px %d  pairs %zu"
            "  recur %s (R)  blend %s %s (B)  full (F)", m_x, m_y, m_z, m_ms, m.panes(), m.made(), n, m.art().pairs(), rs,
            bn, bs);
        SDL_SetWindowTitle(m_wnd, t);
        m_dirty = 0;
    }
    SDL_RenderCopy(m_rd, m_tf, nullptr, nullptr);
    SDL_SetRenderDrawBlendMode(m_rd, SDL_BLENDMODE_BLEND);
    if (m_grid) draw_grid(m_rd, m, m_x, m_y, m_vw, m_vh, m_w, m_h);
    draw_sel(m_rd, m, m_x, m_y, m_vw, m_vh, m_w, m_h, m_sr, m_sc);
    marks();
    const SDL_Rect mr = {m_mr[0], m_mr[1], m_mr[2], m_mr[3]};
    SDL_RenderCopy(m_rd, m_tm, nullptr, &mr);
    const double fx = (double)mr.w / (m.wx1() - m.wx0()), fy = (double)mr.h / (m.wy1() - m.wy0());
    const SDL_Rect vr = {mr.x + (int)((m_x - m.wx0()) * fx), mr.y + (int)((m_y - m.wy0()) * fy),
        std::max(2, (int)(m_vw * fx)), std::max(2, (int)(m_vh * fy))};
    SDL_SetRenderDrawColor(m_rd, 255, 255, 255, 255);
    SDL_RenderDrawRect(m_rd, &vr);
    SDL_SetRenderDrawColor(m_rd, 90, 90, 90, 255);
    SDL_RenderDrawRect(m_rd, &mr);
    SDL_RenderPresent(m_rd);
    return m_key;
}

int MapView::run () {
    int k = 0;
    while ((k = tick()) >= 0) {
    }
    return 0;
}

void MapView::close () {
    if (m_tm) SDL_DestroyTexture(m_tm);
    if (m_tf) SDL_DestroyTexture(m_tf);
    if (m_rd) SDL_DestroyRenderer(m_rd);
    if (m_wnd) SDL_DestroyWindow(m_wnd);
    m_tm = nullptr;
    m_tf = nullptr;
    m_rd = nullptr;
    m_wnd = nullptr;
    SDL_Quit();
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
