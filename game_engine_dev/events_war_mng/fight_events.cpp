//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "fight_events.h"

#include "circum_path_stall.h"
#include "city.h"
#include "city_attack_manager.h"
#include "civ_relations.h"
#include "civ_static_key.h"
#include "event_scheduler.h"
#include "fight_pipe_ev.h"
#include "front_pipe_ev.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "group_mp_refill.h"
#include "mock_muster_siege.h"
#include "resolve_path_stall.h"
#include "runtime_statics.h"
#include "tile_entry_resolver.h"
#include "tile_transfer.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_group_management.h"
#include "unit_movement_mng.h"
#include "war_target_policy.h"
#include "war_turn_handler.h"
#include "war_turn_handler_helper.h"

#include "log_dbg.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static const u16 k_siege_army = 40u;
static const u16 k_siege_barrage = 5u;
static const u16 k_siege_min = 5u;

static bool seat_live (GameState& st, u16 seat) {
    return seat < st.m_player_n
        && st.m_player_states != nullptr
        && st.m_player_states[seat].m_is_active != 0u
        && st.m_player_states[seat].m_lucky != 0u;
}

static bool army_xy (GameState& st, u16 seat, u16* ox, u16* oy) {
    if (!FightPipeEv::sync_army(st, seat)) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(FightPipeEv::army(seat)));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    *ox = u->m_x;
    *oy = u->m_y;
    return true;
}

static void claim_city (GameState& s, u16 seat, u16 x, u16 y) {
    const u16 cn = s.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        City* c = s.m_cities.get_city(i);
        if (c == nullptr || c->get_x() != x || c->get_y() != y) {
            continue;
        }
        const u8 from = static_cast<u8>(c->get_owner());
        c->set_owner(seat);
        s.m_map.set_civ_owner(x, y, static_cast<u8>(seat));
        TileTransfer::apply(s, i, from, static_cast<u8>(seat), nullptr);
        LOG_WAR_CITY_CAPTURE::LOG(SC_U32(seat), SC_U32(from), SC_U32(x), SC_U32(y), SC_U32(s.m_current_turn));
        return;
    }
    LOG_WAR_CLAIM_CITY_MISS::LOG(SC_U32(seat), SC_U32(x), SC_U32(y), SC_U32(s.m_current_turn));
}

TileEntryRes fight_city_entry_atk (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat) {
    (void)foe_seat;
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return TileEntryRes::BlockRemains;
    }
    const u16 pipe_sec = FightPipeEv::ok(self_seat) ? FightPipeEv::sector(self_seat) : U16_KEY_NULL;
    const u16 tile_sec = WarTurnHandlerHelper::sec_at(WarTurnHandler::sec_wb(), x, y);
    if (pipe_sec == U16_KEY_NULL || tile_sec != pipe_sec) {
        // TODO: city not in sector.
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    if (!FightPipeEv::ok(self_seat) || FightPipeEv::army(self_seat) != unit_idx) {
        // TODO: units only / non-fight army entry on a city.
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    u16 cidx = U16_KEY_NULL;
    const u16 cn = st->m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = st->m_cities.get_city(i);
        if (c != nullptr && c->get_x() == x && c->get_y() == y) {
            cidx = i;
            break;
        }
    }
    if (cidx == U16_KEY_NULL || !FightPipeEv::set_city(*st, self_seat, cidx)) {
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    FightPipeEv::drop_march(self_seat);
    const u16 foe = FightPipeEv::enemy(self_seat);
    if (foe == U16_KEY_NULL) {
        LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
            SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
            SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(st->m_current_turn));
        return TileEntryRes::BlockRemains;
    }
    const CivRel rel = st->m_civ_relations.get(CivStaticDataKey::from_raw(self_seat), CivStaticDataKey::from_raw(foe));
    if (!FightPipeEv::at_war(self_seat) && rel != CivRel::CIV_REL_WAR) {
        DeclareWar::kick(self_seat);
    } else {
        FightPipeEv::set_at_war(self_seat, true);
        AssessSiege::kick(self_seat);
    }
    LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
        SC_U32(self_seat), SC_U32(unit_idx), SC_U32(x), SC_U32(y), 2u,
        SC_U32(static_cast<u8>(TileEntryRes::BlockRemains)), SC_U32(st->m_current_turn));
    return TileEntryRes::BlockRemains;
}

//================================================================================================================================
//=> - PickSector -
//================================================================================================================================

void PickSector::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_pick_sector.m_seat) || !FightPipeEv::ok(ev.m_pick_sector.m_seat)) {
        return;
    }
    const u16 seat = ev.m_pick_sector.m_seat;
    if (st->m_player_states[seat].m_only_lucky_seats_left != 0u) {
        Event nev{};
        nev.m_pick_sector.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    u16 ax = 0u;
    u16 ay = 0u;
    if (!army_xy(*st, seat, &ax, &ay)) {
        Event nev{};
        nev.m_pick_sector.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    WarTargetPlan plan;
    plan.m_enemy = U16_KEY_NULL;
    plan.m_sector = U16_KEY_NULL;
    plan.m_n = 0u;
    const bool got = war_target_pick(*st, seat, ax, ay, &plan) && plan.m_n > 0u
        && !FightPipeEv::enemy_bad(seat, plan.m_enemy)
        && FightPipeEv::apply_plan(seat, plan);
    if (!got) {
        LOG_FIGHT_PICK_SECTOR_STALL::LOG(SC_U32(seat), SC_U32(ax), SC_U32(ay), SC_U32(st->m_current_turn));
        Event nev{};
        nev.m_pick_sector.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    LOG_FIGHT_PICK_SECTOR::LOG(
        SC_U32(seat), SC_U32(FightPipeEv::sector(seat)), SC_U32(FightPipeEv::enemy(seat)),
        SC_U32(plan.m_n), SC_U32(st->m_current_turn));
    PickCity::kick(seat);
}

bool PickSector::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void PickSector::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_pick_sector.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - PickCity -
//================================================================================================================================

void PickCity::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_pick_city.m_seat) || !FightPipeEv::ok(ev.m_pick_city.m_seat)) {
        return;
    }
    const u16 seat = ev.m_pick_city.m_seat;
    if (!FightPipeEv::sync_army(*st, seat)) {
        PickSector::kick(seat);
        return;
    }
    u16 cidx = U16_KEY_NULL;
    u16 cx = 0u;
    u16 cy = 0u;
    if (!FightPipeEv::next_city(*st, seat, &cidx, &cx, &cy)) {
        const u16 sec = FightPipeEv::sector(seat);
        if (sec != U16_KEY_NULL) {
            WarTargetPlan cur;
            cur.m_enemy = FightPipeEv::enemy(seat);
            cur.m_sector = sec;
            cur.m_n = 0u;
            if (war_target_flood_sector(*st, seat, sec, &cur) && cur.m_n > 0u
                && FightPipeEv::apply_plan(seat, cur)
                && FightPipeEv::next_city(*st, seat, &cidx, &cx, &cy)) {
                LOG_FIGHT_PICK_CITY::LOG(
                    SC_U32(seat), SC_U32(cidx), SC_U32(FightPipeEv::enemy(seat)),
                    SC_U32(cx), SC_U32(cy), SC_U32(st->m_current_turn));
            } else {
                FightPipeEv::set_sector(seat, U16_KEY_NULL);
                LOG_WAR_SECT_DONE::LOG(SC_U32(seat), SC_U32(sec), SC_U32(st->m_current_turn));
                PickSector::kick(seat);
                return;
            }
        } else {
            PickSector::kick(seat);
            return;
        }
    }
    if (!FightPipeEv::pack_march(*st, seat, cx, cy)) {
        FightPipeEv::note_bad_city(seat, cidx);
        FightPipeEv::note_bad_enemy(seat, FightPipeEv::enemy(seat));
        LOG_FIGHT_PICK_CITY_UNREACH::LOG(
            SC_U32(seat), SC_U32(cidx), SC_U32(FightPipeEv::enemy(seat)),
            SC_U32(cx), SC_U32(cy), SC_U32(st->m_current_turn));
        FightPipeEv::drop_march(seat);
        PickSector::kick(seat);
        return;
    }
    FightPipeEv::drop_march(seat);
    LOG_FIGHT_PICK_CITY::LOG(
        SC_U32(seat), SC_U32(cidx), SC_U32(FightPipeEv::enemy(seat)),
        SC_U32(cx), SC_U32(cy), SC_U32(st->m_current_turn));
    const u16 foe = FightPipeEv::enemy(seat);
    if (foe == U16_KEY_NULL) {
        PickSector::kick(seat);
        return;
    }
    const CivRel rel = st->m_civ_relations.get(CivStaticDataKey::from_raw(seat), CivStaticDataKey::from_raw(foe));
    if (!FightPipeEv::at_war(seat) && rel != CivRel::CIV_REL_WAR) {
        DeclareWar::kick(seat);
        return;
    }
    FightPipeEv::set_at_war(seat, true);
    AssessSiege::kick(seat);
}

bool PickCity::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void PickCity::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_pick_city.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - DeclareWar -
//================================================================================================================================

void DeclareWar::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_declare_war.m_seat) || !FightPipeEv::ok(ev.m_declare_war.m_seat)) {
        return;
    }
    const u16 seat = ev.m_declare_war.m_seat;
    const u16 foe = FightPipeEv::enemy(seat);
    if (foe == U16_KEY_NULL || foe >= st->m_player_n || foe == seat) {
        PickSector::kick(seat);
        return;
    }
    st->m_civ_relations.set(CivStaticDataKey::from_raw(seat), CivStaticDataKey::from_raw(foe), CivRel::CIV_REL_WAR);
    st->m_player_states[seat].m_at_war = 1u;
    FightPipeEv::set_at_war(seat, true);
    LOG_FIGHT_DECLARE::LOG(
        SC_U32(seat), SC_U32(foe), SC_U32(FightPipeEv::city_idx(seat)),
        SC_U32(FightPipeEv::city_x(seat)), SC_U32(FightPipeEv::city_y(seat)),
        SC_U32(st->m_current_turn));
    AssessSiege::kick(seat);
}

bool DeclareWar::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void DeclareWar::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_declare_war.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - AssessSiege -
//================================================================================================================================

void AssessSiege::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_assess_siege.m_seat) || !FightPipeEv::ok(ev.m_assess_siege.m_seat)) {
        return;
    }
    const u16 seat = ev.m_assess_siege.m_seat;
    if (!FightPipeEv::sync_army(*st, seat)) {
        PickSector::kick(seat);
        return;
    }
    const u16 cx = FightPipeEv::city_x(seat);
    const u16 cy = FightPipeEv::city_y(seat);
    const u16 cidx = FightPipeEv::city_idx(seat);
    if (cidx == U16_KEY_NULL) {
        PickCity::kick(seat);
        return;
    }
    City* c = st->m_cities.get_city(cidx);
    if (c == nullptr || c->get_owner() == seat) {
        PickCity::kick(seat);
        return;
    }
    MockMusterSiege mock;
    UnitAddKey heads[1] = { UnitAddKey::from_raw(FightPipeEv::army(seat)) };
    u16 cap_x = U16_KEY_NULL;
    u16 cap_y = U16_KEY_NULL;
    if (st->m_player_states != nullptr && seat < st->m_player_n) {
        const u16 mi = st->m_player_states[seat].m_muster_city;
        const City* cap = (mi != U16_KEY_NULL) ? st->m_cities.get_city(mi) : nullptr;
        if (cap != nullptr) {
            cap_x = cap->get_x();
            cap_y = cap->get_y();
        }
    }
    auto try_tile = [&](u16 tx, u16 ty) -> bool {
        if (tx == U16_KEY_NULL || ty == U16_KEY_NULL) {
            return false;
        }
        if (tx == cap_x && ty == cap_y) {
            return false;
        }
        UnitAddKey one = UnitAddKey::None();
        if (!UnitGroupManagement::form_one_tile_army(*st, tx, ty, seat, &one) || !one.is_valid()) {
            return false;
        }
        UnitMovementMng::set_grp_army(*st, one, 1u);
        UnitMovementMng::set_grp_campaign(*st, one, 1u);
        FightPipeEv::set_army(seat, one.value());
        heads[0] = one;
        return mock.collect_grps(*st, seat, heads, 1u) && mock.ok();
    };
    if (!mock.collect_grps(*st, seat, heads, 1u) || !mock.ok() || mock.army_n() < k_siege_min) {
        u16 ax = U16_KEY_NULL;
        u16 ay = U16_KEY_NULL;
        const u16 fa = FrontPipeEv::army(seat);
        if (fa != U16_KEY_NULL) {
            const UnitAddStruct* fu = st->m_units.get_unit_add(UnitAddKey::from_raw(fa));
            if (fu != nullptr && fu->m_x != U16_KEY_NULL && fu->m_health > 0u) {
                ax = fu->m_x;
                ay = fu->m_y;
            }
        }
        if (!try_tile(ax, ay)) {
            (void)try_tile(cx, cy);
        }
        if ((!mock.ok() || mock.army_n() < k_siege_min)) {
            u16 fx = U16_KEY_NULL;
            u16 fy = U16_KEY_NULL;
            if (army_xy(*st, seat, &fx, &fy)) {
                (void)try_tile(fx, fy);
            }
        }
        if ((!mock.ok() || mock.army_n() < k_siege_min) && st->m_player_states != nullptr) {
            u16 best_n = 0u;
            u16 bx = U16_KEY_NULL;
            u16 by = U16_KEY_NULL;
            const u32 scan_n = static_cast<u32>(st->m_units.get_head_unit_add_idx());
            for (u32 i = 0; i < scan_n; ++i) {
                const UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(static_cast<u16>(i)));
                if (u == nullptr || u->m_player_idx != seat || u->m_x == U16_KEY_NULL || u->m_health == 0u) {
                    continue;
                }
                if (u->m_x == cap_x && u->m_y == cap_y) {
                    continue;
                }
                if (u->m_in_army == 0u && u->m_in_campaign == 0u) {
                    continue;
                }
                UnitAddKey one = UnitAddKey::None();
                if (!UnitGroupManagement::form_one_tile_army(*st, u->m_x, u->m_y, seat, &one) || !one.is_valid()) {
                    continue;
                }
                UnitAddKey hs[1] = { one };
                MockMusterSiege tmp;
                if (!tmp.collect_grps(*st, seat, hs, 1u) || !tmp.ok() || tmp.army_n() <= best_n) {
                    continue;
                }
                best_n = tmp.army_n();
                bx = u->m_x;
                by = u->m_y;
            }
            if (bx != U16_KEY_NULL) {
                (void)try_tile(bx, by);
            }
        }
    }
    if (!mock.ok()) {
        LOG_FIGHT_ASSESS::LOG(SC_U32(seat), SC_U32(cidx), 0u, SC_U32(cx), SC_U32(cy), 2u, SC_U32(st->m_current_turn));
        Event nev{};
        nev.m_assess_siege.m_seat = seat;
        EventScheduler::schedule(5, FN, nev);
        return;
    }
    bool can = false;
    if (mock.army_n() < k_siege_min) {
        can = false;
    } else if ((mock.army_n() >= k_siege_army || mock.barrage_n(*st) >= k_siege_barrage)
        && mock.attack_n(*st) >= k_siege_barrage) {
        can = true;
    } else {
        MockSiegeRslt mr = {};
        can = mock.siege(*st, cx, cy, &mr) && mr.m_taken;
    }
    if (!can) {
        LOG_FIGHT_ASSESS::LOG(
            SC_U32(seat), SC_U32(cidx), SC_U32(mock.army_n()), SC_U32(cx), SC_U32(cy), 1u,
            SC_U32(st->m_current_turn));
        Event nev{};
        nev.m_assess_siege.m_seat = seat;
        EventScheduler::schedule(5, FN, nev);
        return;
    }
    LOG_FIGHT_ASSESS::LOG(
        SC_U32(seat), SC_U32(cidx), SC_U32(mock.army_n()), SC_U32(cx), SC_U32(cy), 0u,
        SC_U32(st->m_current_turn));
    MarchArmy::kick(seat);
}

bool AssessSiege::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void AssessSiege::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_assess_siege.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - MarchArmy -
//================================================================================================================================

void MarchArmy::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_march_army.m_seat) || !FightPipeEv::ok(ev.m_march_army.m_seat)) {
        return;
    }
    const u16 seat = ev.m_march_army.m_seat;
    if (!FightPipeEv::sync_army(*st, seat)) {
        PickSector::kick(seat);
        return;
    }
    const u16 cx = FightPipeEv::city_x(seat);
    const u16 cy = FightPipeEv::city_y(seat);
    const u16 cidx = FightPipeEv::city_idx(seat);
    if (cidx == U16_KEY_NULL) {
        PickCity::kick(seat);
        return;
    }
    City* c = st->m_cities.get_city(cidx);
    if (c == nullptr || c->get_owner() == seat) {
        PickCity::kick(seat);
        return;
    }
    if (FightPipeEv::army_at(*st, seat, cx, cy) || FightPipeEv::peek_is(*st, seat, cx, cy)) {
        AssaultCity::kick(seat);
        return;
    }
    u16 ax = 0u;
    u16 ay = 0u;
    if (!army_xy(*st, seat, &ax, &ay)) {
        PickSector::kick(seat);
        return;
    }
    const i32 adx = static_cast<i32>(ax) - static_cast<i32>(cx);
    const i32 ady = static_cast<i32>(ay) - static_cast<i32>(cy);
    const i32 man = (adx < 0 ? -adx : adx) + (ady < 0 ? -ady : ady);
    if (man <= 1) {
        AssaultCity::kick(seat);
        return;
    }
    u64 stall = ev.m_march_army.m_stall;
    if (!FightPipeEv::have_march(seat, cx, cy)) {
        if (!FightPipeEv::pack_march(*st, seat, cx, cy)) {
            stall = stall + 1ull;
            LOG_FIGHT_MARCH::LOG(
                SC_U32(seat), SC_U32(cidx), SC_U32(ax), SC_U32(ay), SC_U32(cx), SC_U32(cy),
                1u, SC_U32(stall), SC_U32(st->m_current_turn));
            if (stall >= 8ull) {
                FightPipeEv::drop_march(seat);
                FightPipeEv::note_bad_city(seat, cidx);
                FightPipeEv::note_bad_enemy(seat, FightPipeEv::enemy(seat));
                LOG_FIGHT_MARCH::LOG(
                    SC_U32(seat), SC_U32(cidx), 0u, 0u, SC_U32(cx), SC_U32(cy),
                    2u, SC_U32(stall), SC_U32(st->m_current_turn));
                PickSector::kick(seat);
                return;
            }
            Event walk{};
            walk.m_march_army.m_seat = seat;
            walk.m_march_army.m_stall = stall;
            GroupMpRefill::ahead(FightPipeEv::army(seat), 1u, FN, walk);
            return;
        }
        stall = 0ull;
        LOG_FIGHT_MARCH::LOG(
            SC_U32(seat), SC_U32(cidx), SC_U32(ax), SC_U32(ay), SC_U32(cx), SC_U32(cy),
            0u, 0u, SC_U32(st->m_current_turn));
    }
    const u16 x0 = ax;
    const u16 y0 = ay;
    (void)FightPipeEv::step_march(*st, seat);
    if (FightPipeEv::army_at(*st, seat, cx, cy) || FightPipeEv::peek_is(*st, seat, cx, cy)) {
        AssaultCity::kick(seat);
        return;
    }
    u16 x1 = x0;
    u16 y1 = y0;
    (void)army_xy(*st, seat, &x1, &y1);
    if (x1 == x0 && y1 == y0) {
        stall = stall + 1ull;
        const i32 mdx = static_cast<i32>(x1) - static_cast<i32>(cx);
        const i32 mdy = static_cast<i32>(y1) - static_cast<i32>(cy);
        const i32 near = (mdx < 0 ? -mdx : mdx) + (mdy < 0 ? -mdy : mdy);
        if (near <= 1) {
            AssaultCity::kick(seat);
            return;
        }
        const u8 csr = FightPipeEv::last_csr(seat);
        if (csr == static_cast<u8>(CanStepFail::Domain) || (stall % 8ull) == 0ull) {
            FightPipeEv::drop_march(seat);
            (void)FightPipeEv::pack_march(*st, seat, cx, cy);
        }
        if (stall >= 40ull) {
            LOG_FIGHT_MARCH::LOG(
                SC_U32(seat), SC_U32(cidx), SC_U32(x1), SC_U32(y1), SC_U32(cx), SC_U32(cy),
                3u, SC_U32(stall), SC_U32(st->m_current_turn));
            FightPipeEv::drop_march(seat);
            AssessSiege::kick(seat);
            return;
        }
        if (csr == static_cast<u8>(CanStepFail::Entry) || csr == static_cast<u8>(CanStepFail::Domain)) {
            const u16 hd = FightPipeEv::army(seat);
            const u16 ox = FightPipeEv::last_nx(seat);
            const u16 oy = FightPipeEv::last_ny(seat);
            Event walk{};
            walk.m_march_army.m_seat = seat;
            walk.m_march_army.m_stall = stall;
            if (csr == static_cast<u8>(CanStepFail::Entry)) {
                (void)ResolvePathStall::try_clear(hd, ox, oy);
                if (UnitMovementMng::can_step(*st, UnitAddKey::from_raw(hd), ox, oy, nullptr)) {
                    (void)UnitMovementMng::apply_step(*st, UnitAddKey::from_raw(hd), ox, oy);
                    GroupMpRefill::ahead(hd, 1u, FN, walk);
                    return;
                }
                if (FightPipeEv::city_x(seat) == ox && FightPipeEv::city_y(seat) == oy) {
                    return;
                }
            }
            u16 cx = ox;
            u16 cy = oy;
            u16 dnx = U16_KEY_NULL;
            u16 dny = U16_KEY_NULL;
            bool got_d = false;
            for (u32 g = 0; g < 16u; ++g) {
                u16 nx = U16_KEY_NULL;
                u16 ny = U16_KEY_NULL;
                if (!FightPipeEv::peek_at(*st, seat, cx, cy, &nx, &ny)) {
                    break;
                }
                const u8 tt = st->m_map.get_terrain(nx, ny);
                const bool wtr = tt == TERR_OCEAN[0] || tt == TERR_SEA[0] || tt == TERR_COASTAL[0]
                    || tt == TERR_INLAND_SEA[0] || tt == TERR_INLAND_LAKE[0];
                if (tt != TERR_MOUNTAINS[0] && !wtr) {
                    dnx = nx;
                    dny = ny;
                    got_d = true;
                    break;
                }
                cx = nx;
                cy = ny;
            }
            CircumPeek plan{};
            if (got_d && CircumPathStall::peek(hd, ox, oy, dnx, dny, &plan)) {
                CircumPathStall::kick(hd, ox, oy, plan, FN, walk);
                return;
            }
        }
    } else {
        stall = 0ull;
    }
    Event walk{};
    walk.m_march_army.m_seat = seat;
    walk.m_march_army.m_stall = stall;
    GroupMpRefill::ahead(FightPipeEv::army(seat), 1u, FN, walk);
}

bool MarchArmy::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void MarchArmy::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event walk{};
    walk.m_march_army.m_seat = seat;
    walk.m_march_army.m_stall = 0ull;
    GroupMpRefill::ahead(FightPipeEv::army(seat), 0u, FN, walk);
}

//================================================================================================================================
//=> - AssaultCity -
//================================================================================================================================

void AssaultCity::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_assault_city.m_seat) || !FightPipeEv::ok(ev.m_assault_city.m_seat)) {
        return;
    }
    const u16 seat = ev.m_assault_city.m_seat;
    if (!FightPipeEv::sync_army(*st, seat)) {
        PickSector::kick(seat);
        return;
    }
    const u16 cx = FightPipeEv::city_x(seat);
    const u16 cy = FightPipeEv::city_y(seat);
    const u16 cidx = FightPipeEv::city_idx(seat);
    if (cidx == U16_KEY_NULL) {
        PickCity::kick(seat);
        return;
    }
    City* c = st->m_cities.get_city(cidx);
    if (c == nullptr || c->get_owner() == seat) {
        PickCity::kick(seat);
        return;
    }
    UnitAddKey head = UnitAddKey::from_raw(FightPipeEv::army(seat));
#if defined(LUCKY_SEAT_INSTANT_COMBAT_WIN)
    const u8 from_i = static_cast<u8>(c->get_owner());
    claim_city(*st, seat, cx, cy);
    FightPipeEv::drop_march(seat);
    FightPipeEv::clr_split(seat);
    LOG_FIGHT_ASSAULT::LOG(
        SC_U32(seat), SC_U32(cidx), SC_U32(from_i), SC_U32(cx), SC_U32(cy),
        U16_KEY_NULL, U16_KEY_NULL, 0u, 0u, SC_U32(st->m_current_turn));
    PickCity::kick(seat);
    return;
#endif
    const u8 from = static_cast<u8>(c->get_owner());
    const CityAttackResult ar = CityAttackManager::assault(*st, &head, cx, cy);
    if (ar.m_r == CityAssault::Stall) {
        if (ar.m_stay.is_valid()) {
            FightPipeEv::set_army(seat, ar.m_stay.value());
        } else if (head.is_valid()) {
            FightPipeEv::set_army(seat, head.value());
        }
        LOG_FIGHT_ASSAULT::LOG(
            SC_U32(seat), SC_U32(cidx), 0u, SC_U32(cx), SC_U32(cy),
            U16_KEY_NULL, U16_KEY_NULL, 1u, SC_U32(ar.m_br_tot), SC_U32(st->m_current_turn));
        LOG_WAR_ASSAULT_STALL_STOP::LOG(
            SC_U32(seat), SC_U32(FightPipeEv::enemy(seat)), SC_U32(cx), SC_U32(cy),
            SC_U32(st->m_current_turn));
        Event nev{};
        nev.m_assault_city.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    if (ar.m_r != CityAssault::Ok) {
        u16 nh = U16_KEY_NULL;
        if (ar.m_occupy.is_valid()) {
            nh = ar.m_occupy.value();
        } else if (ar.m_stay.is_valid()) {
            nh = ar.m_stay.value();
        } else if (head.is_valid()) {
            nh = head.value();
        }
        if (nh != U16_KEY_NULL) {
            FightPipeEv::set_army(seat, nh);
        }
        LOG_FIGHT_ASSAULT::LOG(
            SC_U32(seat), SC_U32(cidx), 0u, SC_U32(cx), SC_U32(cy),
            U16_KEY_NULL, U16_KEY_NULL, 2u, 0u, SC_U32(st->m_current_turn));
        LOG_WAR_ASSAULT_CITY_FAIL::LOG(
            SC_U32(seat), SC_U32(cx), SC_U32(cy), SC_U32(FightPipeEv::army(seat)),
            SC_U32(st->m_current_turn));
        LOG_WAR_ASSAULT_FAIL_STOP::LOG(
            SC_U32(seat), SC_U32(FightPipeEv::enemy(seat)), SC_U32(cx), SC_U32(cy),
            SC_U32(st->m_current_turn));
        Event nev{};
        nev.m_assess_siege.m_seat = seat;
        EventScheduler::schedule(1, AssessSiege::FN, nev);
        return;
    }
    u16 occ = U16_KEY_NULL;
    u16 sty = U16_KEY_NULL;
    if (ar.m_occupy.is_valid()) {
        occ = ar.m_occupy.value();
        sty = ar.m_stay.is_valid() ? ar.m_stay.value() : U16_KEY_NULL;
    } else {
        occ = ar.m_stay.is_valid() ? ar.m_stay.value() : U16_KEY_NULL;
        sty = U16_KEY_NULL;
    }
    if (occ != U16_KEY_NULL) {
        FightPipeEv::set_army(seat, occ);
    }
    claim_city(*st, seat, cx, cy);
    FightPipeEv::drop_march(seat);
    FightPipeEv::set_split(seat, sty, occ);
    if (sty != U16_KEY_NULL) {
        GroupMpRefill::arm(sty, 1u);
    }
    if (occ != U16_KEY_NULL) {
        GroupMpRefill::arm(occ, 1u);
    }
    LOG_FIGHT_ASSAULT::LOG(
        SC_U32(seat), SC_U32(cidx), SC_U32(from), SC_U32(cx), SC_U32(cy),
        SC_U32(sty), SC_U32(occ), 0u, SC_U32(ar.m_br_tot), SC_U32(st->m_current_turn));
    if (sty != U16_KEY_NULL && occ != U16_KEY_NULL) {
        ReJoinCityOccupation::kick(seat);
        return;
    }
    FightPipeEv::clr_split(seat);
    PickCity::kick(seat);
}

bool AssaultCity::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void AssaultCity::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_assault_city.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - ReJoinCityOccupation -
//================================================================================================================================

void ReJoinCityOccupation::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !seat_live(*st, ev.m_rejoin_occ.m_seat) || !FightPipeEv::ok(ev.m_rejoin_occ.m_seat)) {
        return;
    }
    const u16 seat = ev.m_rejoin_occ.m_seat;
    const u16 sty = FightPipeEv::stay(seat);
    const u16 occ = FightPipeEv::occupy(seat);
    if (sty == U16_KEY_NULL) {
        FightPipeEv::clr_split(seat);
        LOG_FIGHT_REJOIN::LOG(
            SC_U32(seat), U16_KEY_NULL, 0u, 0u, U16_KEY_NULL, U16_KEY_NULL, 1u,
            SC_U32(st->m_current_turn));
        PickCity::kick(seat);
        return;
    }
    if (occ == U16_KEY_NULL) {
        FightPipeEv::set_army(seat, sty);
        FightPipeEv::clr_split(seat);
        LOG_FIGHT_REJOIN::LOG(
            SC_U32(seat), SC_U32(sty), 0u, 0u, SC_U32(sty), U16_KEY_NULL, 2u,
            SC_U32(st->m_current_turn));
        PickCity::kick(seat);
        return;
    }
    const UnitAddStruct* ou = st->m_units.get_unit_add(UnitAddKey::from_raw(occ));
    UnitAddStruct* su = st->m_units.get_unit_add(UnitAddKey::from_raw(sty));
    if (ou == nullptr || ou->m_x == U16_KEY_NULL) {
        FightPipeEv::set_army(seat, sty);
        FightPipeEv::clr_split(seat);
        LOG_FIGHT_REJOIN::LOG(
            SC_U32(seat), SC_U32(sty), 0u, 0u, SC_U32(sty), U16_KEY_NULL, 3u,
            SC_U32(st->m_current_turn));
        PickCity::kick(seat);
        return;
    }
    if (su == nullptr || su->m_x == U16_KEY_NULL) {
        FightPipeEv::set_army(seat, occ);
        FightPipeEv::clr_split(seat);
        LOG_FIGHT_REJOIN::LOG(
            SC_U32(seat), SC_U32(occ), 0u, 0u, U16_KEY_NULL, SC_U32(occ), 4u,
            SC_U32(st->m_current_turn));
        PickCity::kick(seat);
        return;
    }
    const u16 dx = ou->m_x;
    const u16 dy = ou->m_y;
    const u16 sx = su->m_x;
    const u16 sy = su->m_y;
    if (sx != dx || sy != dy) {
        const UnitAddKey key = UnitAddKey::from_raw(sty);
        UnitMovementMng::set_grp_campaign(*st, key, 1u);
        if (!UnitMovementMng::can_step(*st, key, dx, dy, nullptr)
            || !UnitMovementMng::apply_step(*st, key, dx, dy)) {
            LOG_FIGHT_REJOIN::LOG(
                SC_U32(seat), SC_U32(sty), SC_U32(sx), SC_U32(sy), SC_U32(sty), SC_U32(occ), 5u,
                SC_U32(st->m_current_turn));
            LOG_WAR_REJOIN_MOVE_FAIL::LOG(
                SC_U32(seat), SC_U32(FightPipeEv::enemy(seat)), 0u, SC_U32(st->m_current_turn),
                5u, SC_U32(sx), SC_U32(sy), SC_U32(dx), SC_U32(dy));
            Event walk{};
            walk.m_rejoin_occ.m_seat = seat;
            GroupMpRefill::ahead(sty, 1u, FN, walk);
            return;
        }
    }
    UnitAddKey one = UnitAddKey::None();
    if (!UnitGroupManagement::form_one_tile_army(*st, dx, dy, seat, &one) || !one.is_valid()) {
        FightPipeEv::set_army(seat, occ);
        FightPipeEv::clr_split(seat);
        LOG_FIGHT_REJOIN::LOG(
            SC_U32(seat), SC_U32(occ), SC_U32(dx), SC_U32(dy), SC_U32(sty), SC_U32(occ), 6u,
            SC_U32(st->m_current_turn));
        PickCity::kick(seat);
        return;
    }
    UnitMovementMng::set_grp_army(*st, one, 1u);
    UnitMovementMng::set_grp_campaign(*st, one, 1u);
    FightPipeEv::set_army(seat, one.value());
    FightPipeEv::clr_split(seat);
    LOG_FIGHT_REJOIN::LOG(
        SC_U32(seat), SC_U32(one.value()), SC_U32(dx), SC_U32(dy), SC_U32(sty), SC_U32(occ), 0u,
        SC_U32(st->m_current_turn));
    PickCity::kick(seat);
}

bool ReJoinCityOccupation::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void ReJoinCityOccupation::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event walk{};
    walk.m_rejoin_occ.m_seat = seat;
    GroupMpRefill::ahead(FightPipeEv::stay(seat), 1u, FN, walk);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
