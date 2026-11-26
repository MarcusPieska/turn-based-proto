//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "tile_entry_resolver.h"

#include "city.h"
#include "game_state.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "unit_action_enum.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_type_action_map.h"

//================================================================================================================================
//=> - State -
//================================================================================================================================

GameState* TileEntryResolver::m_st = nullptr;
TileEntryResolver::CityAtkFn TileEntryResolver::m_city_atk = nullptr;

//================================================================================================================================
//=> - Bind -
//================================================================================================================================

void TileEntryResolver::bind_state (GameState* state) {
    m_st = state;
}

void TileEntryResolver::bind_city_atk (CityAtkFn fn) {
    m_city_atk = fn;
}

//================================================================================================================================
//=> - Stack helpers -
//================================================================================================================================

static bool typ_can (const GameState& s, u16 typ, UnitAction act) {
    if (s.m_statics == nullptr) {
        return false;
    }
    return s.m_statics->unit_type_action_map().unit_type_can_do(typ, static_cast<u16>(act));
}

static void flip_unit (UnitAddStruct* u, u16 self_seat) {
    if (u == nullptr) {
        return;
    }
    u->m_player_idx = self_seat;
    u->m_in_campaign = 0u;
    u->m_in_army = 0u;
}

static void flip_group (GameState& s, UnitAddKey head, u16 self_seat) {
    UnitAddKey cur = head;
    while (cur.is_valid()) {
        UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        flip_unit(u, self_seat);
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
}

bool TileEntryResolver::stack_all_capturable (u16 x, u16 y, u16 foe_seat) {
    if (m_st == nullptr) {
        return false;
    }
    GameState& s = *m_st;
    const u16 hd = s.m_map.get_unit_hd(x, y);
    if (hd == U16_KEY_NULL) {
        return false;
    }
    UnitAddKey cur = UnitAddKey::from_raw(hd);
    bool any = false;
    while (cur.is_valid()) {
        const UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            return false;
        }
        if (u->m_player_idx != foe_seat) {
            return false;
        }
        if (!typ_can(s, static_cast<u16>(u->m_unit_typ_idx), UnitAction::canBeCaptured)) {
            return false;
        }
        any = true;
        UnitAddKey g = cur;
        while (g.is_valid()) {
            const UnitAddStruct* gu = s.m_units.get_unit_add(g);
            if (gu == nullptr) {
                return false;
            }
            if (gu != u) {
                if (gu->m_player_idx != foe_seat) {
                    return false;
                }
                if (!typ_can(s, static_cast<u16>(gu->m_unit_typ_idx), UnitAction::canBeCaptured)) {
                    return false;
                }
            }
            if (gu->m_next_unit_in_group == U16_KEY_NULL) {
                break;
            }
            g = UnitAddKey::from_raw(gu->m_next_unit_in_group);
        }
        if (u->m_next_unit_on_tile == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_on_tile);
    }
    return any;
}

void TileEntryResolver::stack_flip_owner (u16 x, u16 y, u16 self_seat) {
    if (m_st == nullptr) {
        return;
    }
    GameState& s = *m_st;
    const u16 hd = s.m_map.get_unit_hd(x, y);
    if (hd == U16_KEY_NULL) {
        return;
    }
    UnitAddKey cur = UnitAddKey::from_raw(hd);
    while (cur.is_valid()) {
        UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
        flip_group(s, cur, self_seat);
        if (nxt == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(nxt);
    }
}

static bool foe_cap_xy (GameState& s, u16 foe, u16* cx, u16* cy) {
    if (cx == nullptr || cy == nullptr || s.m_player_states == nullptr || foe >= s.m_player_n) {
        return false;
    }
    const u16 mi = s.m_player_states[foe].m_muster_city;
    if (mi != U16_KEY_NULL) {
        const City* c = s.m_cities.get_city(mi);
        if (c != nullptr && c->get_owner() == foe) {
            *cx = c->get_x();
            *cy = c->get_y();
            return true;
        }
    }
    const u16 cn = s.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = s.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != foe) {
            continue;
        }
        *cx = c->get_x();
        *cy = c->get_y();
        return true;
    }
    return false;
}

static void tile_unlink_hd (GameState& s, UnitAddKey key) {
    UnitAddStruct* u = s.m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return;
    }
    const u16 ox = static_cast<u16>(u->m_x);
    const u16 oy = static_cast<u16>(u->m_y);
    if (ox >= s.m_map.width() || oy >= s.m_map.height()) {
        u->m_next_unit_on_tile = U16_KEY_NULL;
        return;
    }
    const u16 hd = s.m_map.get_unit_hd(ox, oy);
    if (hd == key.value()) {
        s.m_map.set_unit_hd(ox, oy, static_cast<u16>(u->m_next_unit_on_tile));
    } else {
        UnitAddKey cur = UnitAddKey::from_raw(hd);
        while (cur.is_valid()) {
            UnitAddStruct* cu = s.m_units.get_unit_add(cur);
            if (cu == nullptr) {
                break;
            }
            if (cu->m_next_unit_on_tile == key.value()) {
                cu->m_next_unit_on_tile = u->m_next_unit_on_tile;
                break;
            }
            if (cu->m_next_unit_on_tile == U16_KEY_NULL) {
                break;
            }
            cur = UnitAddKey::from_raw(cu->m_next_unit_on_tile);
        }
    }
    u->m_next_unit_on_tile = U16_KEY_NULL;
}

static bool tile_prepend_solo (GameState& s, UnitAddKey key, u16 x, u16 y) {
    UnitAddStruct* u = s.m_units.get_unit_add(key);
    if (u == nullptr || x >= s.m_map.width() || y >= s.m_map.height()) {
        return false;
    }
    u->m_x = x;
    u->m_y = y;
    u->m_next_unit_in_group = U16_KEY_NULL;
    u->m_next_unit_on_tile = s.m_map.get_unit_hd(x, y);
    u->m_in_campaign = 0u;
    return s.m_map.set_unit_hd(x, y, key.value());
}

static bool expel_grp_to_cap (GameState& s, UnitAddKey head, u16 cx, u16 cy) {
    static const u16 k_cap = 256u;
    UnitAddKey keys[k_cap];
    u16 kn = 0u;
    UnitAddKey cur = head;
    while (cur.is_valid() && kn < k_cap) {
        UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            return false;
        }
        keys[kn] = cur;
        kn = static_cast<u16>(kn + 1u);
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    if (kn == 0u) {
        return false;
    }
    tile_unlink_hd(s, head);
    for (u16 i = 0; i < kn; ++i) {
        UnitAddStruct* u = s.m_units.get_unit_add(keys[i]);
        if (u == nullptr) {
            return false;
        }
        u->m_next_unit_in_group = U16_KEY_NULL;
        u->m_next_unit_on_tile = U16_KEY_NULL;
        if (!tile_prepend_solo(s, keys[i], cx, cy)) {
            return false;
        }
    }
    return true;
}

//================================================================================================================================
//=> - Paths -
//================================================================================================================================

bool TileEntryResolver::city_at (u16 x, u16 y, u16* out_foe) {
    if (m_st == nullptr) {
        return false;
    }
    const u16 cn = m_st->m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = m_st->m_cities.get_city(i);
        if (c == nullptr || c->get_x() != x || c->get_y() != y) {
            continue;
        }
        if (out_foe != nullptr) {
            *out_foe = c->get_owner();
        }
        return true;
    }
    return false;
}

TileEntryRes TileEntryResolver::try_capture (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat) {
    // TODO: connect any captured worker to a job process (or similar) so work does not linger idle.
    // Capture/expel may later offer a "ransom" path where the AI lets the player buy units back.
    if (!stack_all_capturable(x, y, foe_seat)) {
        return TileEntryRes::BlockRemains;
    }
    stack_flip_owner(x, y, self_seat);
    LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
        SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 1u,
        SC_U32(static_cast<u8>(TileEntryRes::Cleared)), SC_U32(m_st->m_current_turn));
    return TileEntryRes::Cleared;
}

TileEntryRes TileEntryResolver::try_attack (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat) {
    u16 city_foe = U16_KEY_NULL;
    if (!city_at(x, y, &city_foe)) {
        // TODO: units only — no open-field combat sim yet.
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(m_st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    const u16 use_foe = (city_foe != U16_KEY_NULL) ? city_foe : foe_seat;
    if (m_city_atk == nullptr) {
        // TODO: city not in sector (no fight-pipe city assault bound).
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(m_st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    return m_city_atk(self_seat, unit_idx, x, y, use_foe);
}

TileEntryRes TileEntryResolver::try_expel (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat) {
    // Capture/expel may later offer a "ransom" path where the AI lets the player buy units back.
    if (m_st == nullptr) {
        return TileEntryRes::BlockRemains;
    }
    GameState& s = *m_st;
    u16 cx = 0u;
    u16 cy = 0u;
    if (!foe_cap_xy(s, foe_seat, &cx, &cy) || (cx == x && cy == y)) {
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 3u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(s.m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    static const u16 k_hd_cap = 256u;
    UnitAddKey foe_hd[k_hd_cap];
    u16 foe_n = 0u;
    UnitAddKey cur = UnitAddKey::from_raw(s.m_map.get_unit_hd(x, y));
    while (cur.is_valid() && foe_n < k_hd_cap) {
        UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
        if (u->m_player_idx == foe_seat) {
            foe_hd[foe_n] = cur;
            foe_n = static_cast<u16>(foe_n + 1u);
        }
        if (nxt == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(nxt);
    }
    if (foe_n == 0u) {
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 3u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(s.m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    for (u16 i = 0; i < foe_n; ++i) {
        if (!expel_grp_to_cap(s, foe_hd[i], cx, cy)) {
            LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
                SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 3u,
                SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(s.m_current_turn));
            return TileEntryRes::BlockRemains;
        }
    }
    LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
        SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 3u,
        SC_U32(static_cast<u8>(TileEntryRes::Cleared)), SC_U32(s.m_current_turn));
    return TileEntryRes::Cleared;
}

//================================================================================================================================
//=> - Resolve -
//================================================================================================================================

TileEntryRes TileEntryResolver::resolve (u16 unit_idx, u16 x, u16 y) {
    if (m_st == nullptr || m_st->m_statics == nullptr) {
        return TileEntryRes::BlockRemains;
    }
    GameState& s = *m_st;
    const UnitAddStruct* mover = s.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
    if (mover == nullptr) {
        return TileEntryRes::BlockRemains;
    }
    const u16 self_seat = static_cast<u16>(mover->m_player_idx);
    const u16 hd = s.m_map.get_unit_hd(x, y);
    if (hd == U16_KEY_NULL) {
        return TileEntryRes::BlockRemains;
    }
    const UnitAddStruct* blk = s.m_units.get_unit_add(UnitAddKey::from_raw(hd));
    if (blk == nullptr || blk->m_player_idx == self_seat) {
        return TileEntryRes::BlockRemains;
    }
    const u16 foe_seat = static_cast<u16>(blk->m_player_idx);
    if (stack_all_capturable(x, y, foe_seat)) {
        return try_capture(self_seat, unit_idx, x, y, foe_seat);
    }
    bool armed = false;
    UnitAddKey cur = UnitAddKey::from_raw(hd);
    while (cur.is_valid()) {
        const UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        const u16 typ = static_cast<u16>(u->m_unit_typ_idx);
        if (typ_can(s, typ, UnitAction::canAttack) || typ_can(s, typ, UnitAction::canBarrage)) {
            armed = true;
            break;
        }
        if (u->m_next_unit_on_tile == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_on_tile);
    }
    if (armed) {
        return try_attack(self_seat, unit_idx, x, y, foe_seat);
    }
    return try_expel(self_seat, unit_idx, x, y, foe_seat);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
