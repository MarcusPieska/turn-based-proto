//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "flood_border_claim.h"

#include "assert_log.h"
#include "circular_tile_areas.h"
#include "city_border.h"
#include "game_array_simple.h"
#include "game_map_defs.h"

//================================================================================================================================
//=> - Static data -
//================================================================================================================================

GameArraySimple* FloodBorderClaim::m_map = nullptr;

static const i8 k_dx[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
static const i8 k_dy[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
static const u16 k_r_max = 20;
static const u16 k_side_max = k_r_max * 2u + 1u;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool blk (u8 terr) {
    if (terr == TERR_MOUNTAINS[0] || terr == TERR_VOLCANO[0] || terr == TERR_NONE[0]) {
        return true;
    }
    return overlay_is_water_terr(terr);
}

static void stamp (GameArraySimple* map, u16 x, u16 y, u8 owner) {
    const u8 cur = map->get_civ_owner(x, y);
    if (cur != U8_KEY_NULL && cur != owner) {
        return;
    }
    map->set_civ_owner(x, y, owner);
}

//================================================================================================================================
//=> - FloodBorderClaim -
//================================================================================================================================

void FloodBorderClaim::bind_map (GameArraySimple* map) {
    m_map = map;
}

CircArea FloodBorderClaim::get (u16 radius) {
    return CircularTileAreas::get(radius);
}

bool FloodBorderClaim::will_expand (u16 old_culture, u16 new_culture) {
    return CityBorder::will_expand(old_culture, new_culture);
}

u16 FloodBorderClaim::radius_for (u16 culture) {
    return CityBorder::radius_for(culture);
}

void FloodBorderClaim::claim_disc (u16 cx, u16 cy, u16 radius, u8 owner) {
    GAME_EXPECT(m_map != nullptr, "FloodBorderClaim map");
    const CircArea area = CircularTileAreas::get(radius);
    if (area.m_lim == 0) {
        return;
    }
    if (cx >= m_map->width() || cy >= m_map->height()) {
        return;
    }
    const u16 side = static_cast<u16>(radius * 2u + 1u);
    GAME_EXPECT(side <= k_side_max, "FloodBorderClaim side");
    u8 mem[k_side_max * k_side_max];
    u8 dist[k_side_max * k_side_max];
    u8 inq[k_side_max * k_side_max];
    u16 qx[k_side_max * k_side_max];
    u16 qy[k_side_max * k_side_max];
    const u32 cells = static_cast<u32>(side) * static_cast<u32>(side);
    for (u32 i = 0; i < cells; ++i) {
        mem[i] = 0;
        dist[i] = 255;
        inq[i] = 0;
    }
    u8 budget = 0;
    for (u16 i = 0; i < area.m_lim; ++i) {
        const i8 odx = area.m_brd[i][0];
        const i8 ody = area.m_brd[i][1];
        const u8 ax = static_cast<u8>(odx < 0 ? -odx : odx);
        const u8 ay = static_cast<u8>(ody < 0 ? -ody : ody);
        const u8 a = ax > ay ? ax : ay;
        const u8 b = ax > ay ? ay : ax;
        const u8 pc = static_cast<u8>(static_cast<u16>(a) * 2u + b);
        if (pc > budget) {
            budget = pc;
        }
        const i32 x = static_cast<i32>(cx) + static_cast<i32>(odx);
        const i32 y = static_cast<i32>(cy) + static_cast<i32>(ody);
        if (x < 0 || y < 0) {
            continue;
        }
        const u16 ux = static_cast<u16>(x);
        const u16 uy = static_cast<u16>(y);
        if (ux >= m_map->width() || uy >= m_map->height()) {
            continue;
        }
        const i32 ldx = static_cast<i32>(ux) - static_cast<i32>(cx) + static_cast<i32>(radius);
        const i32 ldy = static_cast<i32>(uy) - static_cast<i32>(cy) + static_cast<i32>(radius);
        mem[static_cast<u32>(ldy) * side + static_cast<u32>(ldx)] = 1;
    }
    const u32 seed = static_cast<u32>(radius) * side + static_cast<u32>(radius);
    if (mem[seed] == 0) {
        return;
    }
    u32 qh = 0;
    u32 qt = 0;
    qx[0] = cx;
    qy[0] = cy;
    dist[seed] = 0;
    inq[seed] = 1;
    qt = 1;
    while (qh < qt) {
        const u16 x = qx[qh];
        const u16 y = qy[qh];
        ++qh;
        const i32 ldx0 = static_cast<i32>(x) - static_cast<i32>(cx) + static_cast<i32>(radius);
        const i32 ldy0 = static_cast<i32>(y) - static_cast<i32>(cy) + static_cast<i32>(radius);
        const u32 li0 = static_cast<u32>(ldy0) * side + static_cast<u32>(ldx0);
        inq[li0] = 0;
        const u8 d0 = dist[li0];
        stamp(m_map, x, y, owner);
        if (d0 >= budget) {
            continue;
        }
        const bool from_blk = blk(m_map->get_terrain(x, y));
        for (u8 d = 0; d < 8; ++d) {
            const i32 nx = static_cast<i32>(x) + static_cast<i32>(k_dx[d]);
            const i32 ny = static_cast<i32>(y) + static_cast<i32>(k_dy[d]);
            if (nx < 0 || ny < 0) {
                continue;
            }
            const u16 ux = static_cast<u16>(nx);
            const u16 uy = static_cast<u16>(ny);
            if (ux >= m_map->width() || uy >= m_map->height()) {
                continue;
            }
            const i32 ldx = static_cast<i32>(ux) - static_cast<i32>(cx) + static_cast<i32>(radius);
            const i32 ldy = static_cast<i32>(uy) - static_cast<i32>(cy) + static_cast<i32>(radius);
            if (ldx < 0 || ldy < 0 || ldx >= static_cast<i32>(side) || ldy >= static_cast<i32>(side)) {
                continue;
            }
            const u32 li = static_cast<u32>(ldy) * side + static_cast<u32>(ldx);
            if (mem[li] == 0) {
                continue;
            }
            const bool to_blk = blk(m_map->get_terrain(ux, uy));
            if (from_blk && !to_blk) {
                continue;
            }
            const bool diag = k_dx[d] != 0 && k_dy[d] != 0;
            u8 step = diag ? 3u : 2u;
            if (to_blk) {
                step = static_cast<u8>(step * 2u);
            }
            const u16 nd16 = static_cast<u16>(d0) + static_cast<u16>(step);
            if (nd16 > static_cast<u16>(budget)) {
                continue;
            }
            const u8 nd = static_cast<u8>(nd16);
            if (nd >= dist[li]) {
                continue;
            }
            dist[li] = nd;
            if (inq[li] != 0) {
                continue;
            }
            inq[li] = 1;
            qx[qt] = ux;
            qy[qt] = uy;
            ++qt;
        }
    }
}

void FloodBorderClaim::claim_expand (u16 cx, u16 cy, u16 old_culture, u16 new_culture, u8 owner) {
    const u16 r0 = radius_for(old_culture);
    const u16 r1 = radius_for(new_culture);
    if (r1 <= r0) {
        return;
    }
    claim_disc(cx, cy, r1, owner);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
