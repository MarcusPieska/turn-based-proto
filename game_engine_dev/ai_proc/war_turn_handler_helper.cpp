//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "war_turn_handler_helper.h" 

#include "army_general.h"
#include "army_group_manager.h"
#include "booster_apply.h"
#include "city.h"
#include "dyn_booster_register.h"
#include "effect_ctx.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "land_sector_adj.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "sector_path_gradients.h"
#include "sector_support.h"
#include "unit_add_struct.h"
#include "unit_group_management.h"
#include "unit_movement_mng.h"
#include "unit_static_key.h"
#include "unit_utility_helper.h"
#include "war_staging_selector.h"
#include "war_turn_handler.h"
#include "whiteboard_mng.h"

//================================================================================================================================
//=> - WarTurnHandlerHelper -
//================================================================================================================================

bool WarTurnHandlerHelper::filt_land_army_grp (GameState& s, UnitAddKey* head_io) {
    if (head_io == nullptr || !head_io->is_valid() || s.m_statics == nullptr) {
        return false;
    }
    static const u16 k_cap = 2048u;
    UnitAddKey keys[k_cap];
    u16 n = 0u;
    u16 x = U16_KEY_NULL;
    u16 y = U16_KEY_NULL;
    UnitAddKey cur = *head_io;
    while (cur.is_valid() && n < k_cap) {
        UnitAddStruct* u = s.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        if (n == 0u) {
            x = u->m_x;
            y = u->m_y;
        }
        keys[n++] = cur;
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    if (n == 0u || x == U16_KEY_NULL) {
        return false;
    }
    UnitAddStruct* hu = s.m_units.get_unit_add(*head_io);
    if (hu == nullptr) {
        return false;
    }
    UnitAddKey nxt = UnitAddKey::from_raw(hu->m_next_unit_in_group);
    hu->m_next_unit_in_group = U16_KEY_NULL;
    while (nxt.is_valid()) {
        UnitAddStruct* tu = s.m_units.get_unit_add(nxt);
        if (tu == nullptr) {
            return false;
        }
        const UnitAddKey fol = UnitAddKey::from_raw(tu->m_next_unit_in_group);
        tu->m_next_unit_in_group = U16_KEY_NULL;
        if (!UnitMovementMng::stack_append(s, nxt, x, y)) {
            return false;
        }
        nxt = fol;
    }
    const u16 typ_n = s.m_statics->unit().get_item_count();
    UnitAddKey keep[k_cap];
    u16 kn = 0u;
    for (u16 i = 0; i < n; ++i) {
        const UnitAddStruct* u = s.m_units.get_unit_add(keys[i]);
        if (u == nullptr || u->m_unit_typ_idx >= typ_n) {
            continue;
        }
        const u16 ut = s.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx)).type;
        if (!UnitUtilityHelper::is_type_for_land_army(ut)) {
            continue;
        }
        keep[kn++] = keys[i];
    }
    if (kn == 0u) {
        *head_io = UnitAddKey::None();
        return false;
    }
    return UnitMovementMng::form_group_chain(s, keep, kn, head_io);
}

bool WarTurnHandlerHelper::pack_path_acc (
    SectorPathGradients* spg,
    u16 slot,
    GameState& st,
    u16 seat,
    u16 sx,
    u16 sy,
    u16 dx,
    u16 dy,
    u8 acc) {
    if (spg == nullptr || st.m_statics == nullptr) {
        return false;
    }
    if (spg->pack_path(slot, st, *st.m_statics, sx, sy, dx, dy, seat, acc) && spg->ok(slot)) {
        return true;
    }
    spg->release(slot);
    return false;
}

u16 WarTurnHandlerHelper::sec_at (const Whiteboard_2B* wb, u16 x, u16 y) {
    if (wb == nullptr || !wb->ok() || x >= wb->w() || y >= wb->h()) {
        return U16_KEY_NULL;
    }
    const u16 tag = wb->rd(x, y);
    return (tag == 0u) ? U16_KEY_NULL : static_cast<u16>(tag - 1u);
}

u16 WarTurnHandlerHelper::own_seed_sec (u16 seat, u16 tgt, const LandSectorAdj* adj) {
    if (tgt == U16_KEY_NULL) {
        return U16_KEY_NULL;
    }
    if (SectorSupport::has_own_city(seat, tgt)) {
        return tgt;
    }
    if (adj == nullptr || !adj->ok()) {
        return U16_KEY_NULL;
    }
    for (u16 e = adj->hd(tgt); e != U16_KEY_NULL; e = adj->nx(e)) {
        const u16 n = adj->to(e);
        if (SectorSupport::has_own_city(seat, n)) {
            return n;
        }
    }
    return U16_KEY_NULL;
}

bool WarTurnHandlerHelper::cap_xy (const GameState& st, u16 seat, u16* ox, u16* oy) {
    if (ox == nullptr || oy == nullptr || st.m_player_states == nullptr || seat >= st.m_player_n) {
        return false;
    }
    const u16 ci = st.m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return false;
    }
    const City* c = st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        return false;
    }
    *ox = c->get_x();
    *oy = c->get_y();
    return true;
}

u16 WarTurnHandlerHelper::city_at_xy (const GameState& st, u16 seat, u16 x, u16 y) {
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        if (c->get_x() == x && c->get_y() == y) {
            return i;
        }
    }
    return U16_KEY_NULL;
}

bool WarTurnHandlerHelper::find_enemy_seed (
    const GameState& st,
    u16 seat,
    u16 enemy,
    u16 from_x,
    u16 from_y,
    u16* ox,
    u16* oy) {
    PROF_TH_WAR_ENTER(__func__);
    if (ox == nullptr || oy == nullptr) {
        LOG_WAR_FIND_ENEMY_SEED_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn));
        return false;
    }
    const u16 cn = st.m_cities.get_city_count();
    u32 best = 0xFFFFFFFFu;
    u16 bx = 0;
    u16 by = 0;
    bool found = false;
    for (u16 i = 0; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != enemy) {
            continue;
        }
        const u16 x = c->get_x();
        const u16 y = c->get_y();
        const u8 t = st.m_map.get_terrain(x, y);
        if (t == TERR_OCEAN[0] || t == TERR_SEA[0] || t == TERR_COASTAL[0]) {
            continue;
        }
        if (t == TERR_INLAND_SEA[0] || t == TERR_INLAND_LAKE[0]) {
            continue;
        }
        if (t == TERR_MOUNTAINS[0] || t == TERR_VOLCANO[0]) {
            continue;
        }
        const u32 adx = from_x > x ? static_cast<u32>(from_x - x) : static_cast<u32>(x - from_x);
        const u32 ady = from_y > y ? static_cast<u32>(from_y - y) : static_cast<u32>(y - from_y);
        const u32 d = adx + ady;
        if (!found || d < best) {
            best = d;
            bx = x;
            by = y;
            found = true;
        }
    }
    if (!found) {
        LOG_WAR_FIND_ENEMY_SEED_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn));
        return false;
    }
    *ox = bx;
    *oy = by;
    return true;
}

bool WarTurnHandlerHelper::city_in_use (const ArmyGroupManager& armies, u16 x, u16 y, u16 skip_army) {
    for (u16 i = 0; i < armies.grp_use_n(); ++i) {
        if (i == skip_army || armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        if (armies.at(i).m_phase == ArmyPhase::Idle) {
            continue;
        }
        if (armies.at(i).m_tx == x && armies.at(i).m_ty == y) {
            return true;
        }
    }
    return false;
}

void WarTurnHandlerHelper::muster_units (
    const GameState& st,
    const MusterCity* grp,
    u16 grp_n,
    u32* unit_n,
    u32* size_sum) {
    u32 un = 0u;
    u32 sz = 0u;
    if (grp != nullptr) {
        for (u16 i = 0; i < grp_n; ++i) {
            UnitAddKey cur = UnitAddKey::from_raw(grp[i].m_hd);
            while (cur.is_valid()) {
                const UnitAddStruct* u = st.m_units.get_unit_add(cur);
                if (u == nullptr) {
                    break;
                }
                ++un;
                sz += static_cast<u32>(u->m_unit_size);
                if (u->m_next_unit_in_group == U16_KEY_NULL) {
                    break;
                }
                cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
            }
        }
    }
    if (unit_n != nullptr) {
        *unit_n = un;
    }
    if (size_sum != nullptr) {
        *size_sum = sz;
    }
}

u16 WarTurnHandlerHelper::gen_lim (GameState& st, u16 seat) {
    u16 lim = static_cast<u16>(GENERAL_SLOTS);
    if (st.m_statics == nullptr || st.m_player_states == nullptr || seat >= st.m_player_n) {
        return lim;
    }
    const PlayerState& ps = st.m_player_states[seat];
    EffectCtx ctx = {};
    ctx.m_owner = seat;
    ctx.m_city_idx = U16_KEY_NULL;
    ctx.m_tech = ps.m_techs_researched;
    ctx.m_wonder_city = st.m_wonder_city;
    ctx.m_wonder_n = st.m_wonder_count;
    ctx.m_small_wonder_city = ps.m_small_wonder_city;
    ctx.m_small_wonder_n = st.m_small_wonder_count;
    effect_ctx_bind_civ_traits(ctx, *st.m_statics, ps.m_civ_index);
    const DynBoosterRegister& reg = st.m_statics->dyn_booster();
    u16 n = 0u;
    n = apply_booster_u16(n, reg.determine(ItemEffectBoosterType::ARMY_GENERAL_LIMIT, ItemEffectsScope::LOCAL, ctx));
    n = apply_booster_u16(n, reg.determine(ItemEffectBoosterType::ARMY_GENERAL_LIMIT, ItemEffectsScope::CITY, ctx));
    n = apply_booster_u16(n, reg.determine(ItemEffectBoosterType::ARMY_GENERAL_LIMIT, ItemEffectsScope::CIV, ctx));
    n = apply_booster_u16(n, reg.determine(ItemEffectBoosterType::ARMY_GENERAL_LIMIT, ItemEffectsScope::GLOBAL, ctx));
    if (n > 0u && n < lim) {
        lim = n;
    }
    return lim;
}

bool WarTurnHandlerHelper::flag_xy (
    const GameState& st,
    const ArmyGroupManager& armies,
    u16 sx,
    u16 sy,
    u16* ox,
    u16* oy) {
    if (ox == nullptr || oy == nullptr) {
        return false;
    }
    const u16 fi = armies.flag_i();
    if (fi != U16_KEY_NULL && fi < ArmyGroupManager::k_atk_cap && armies.at(fi).m_hd != U16_KEY_NULL) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(armies.at(fi).m_hd));
        if (u != nullptr && u->m_x != U16_KEY_NULL) {
            *ox = u->m_x;
            *oy = u->m_y;
            return true;
        }
    }
    *ox = sx;
    *oy = sy;
    return true;
}

bool WarTurnHandlerHelper::army_in_own_city (
    const GameState& st,
    const ArmyGroupManager& armies,
    u16 seat,
    u16 army_i) {
    if (army_i >= ArmyGroupManager::k_atk_cap || armies.at(army_i).m_hd == U16_KEY_NULL) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(armies.at(army_i).m_hd));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        if (c->get_x() == u->m_x && c->get_y() == u->m_y) {
            return true;
        }
    }
    return false;
}

bool WarTurnHandlerHelper::pick_staging_city (const GameState& s, u16 seat, u16 enemy, u16* ox, u16* oy) {
    return WarStagingSelector::pick(s, seat, enemy, ox, oy);
}

bool WarTurnHandlerHelper::seat_on_tile (const GameState& st, u16 seat, u16 x, u16 y) {
    u16 cur = st.m_map.get_unit_hd(x, y);
    while (cur != U16_KEY_NULL) {
        const UnitAddStruct* hu = st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (hu == nullptr) {
            break;
        }
        const u16 nxt = hu->m_next_unit_on_tile;
        if (static_cast<u16>(hu->m_player_idx) == seat && hu->m_x != U16_KEY_NULL) {
            return true;
        }
        cur = nxt;
    }
    return false;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
