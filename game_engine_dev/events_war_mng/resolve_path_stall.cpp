//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "resolve_path_stall.h"

#include "event_scheduler.h"
#include "game_state.h"
#include "log_dbg.h"
#include "tile_entry_resolver.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static Event s_cont[ResolvePathStall::CONT_N];
static u16 s_link[ResolvePathStall::CONT_N];
static u16 s_free = U16_KEY_NULL;
static u8 s_boot = 0u;

static void boot_cont () {
    if (s_boot != 0u) {
        return;
    }
    for (u16 i = 0; i < ResolvePathStall::CONT_N; ++i) {
        s_link[i] = static_cast<u16>(i + 1u);
        s_cont[i] = Event{};
    }
    s_link[ResolvePathStall::CONT_N - 1u] = U16_KEY_NULL;
    s_free = 0u;
    s_boot = 1u;
}

//================================================================================================================================
//=> - ResolvePathStall -
//================================================================================================================================

u16 ResolvePathStall::claim_cont () {
    boot_cont();
    if (s_free == U16_KEY_NULL) {
        return U16_KEY_NULL;
    }
    const u16 slot = s_free;
    s_free = s_link[slot];
    s_link[slot] = U16_KEY_NULL;
    s_cont[slot] = Event{};
    return slot;
}

void ResolvePathStall::free_cont (u16 slot) {
    if (slot >= CONT_N) {
        return;
    }
    boot_cont();
    s_cont[slot] = Event{};
    s_link[slot] = s_free;
    s_free = slot;
}

bool ResolvePathStall::try_clear (u16 head, u16 nx, u16 ny) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || head == U16_KEY_NULL) {
        return false;
    }
    const UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    const u16 seat = static_cast<u16>(u->m_player_idx);
    const TileEntryRes res = TileEntryResolver::resolve(head, nx, ny);
    const unsigned outcome = (res == TileEntryRes::Cleared) ? 1u : 0u;
    LOG_WAR_TILE_ENTRY_RESOLVE::LOG(
        SC_U32(seat), SC_U32(head), SC_U32(nx), SC_U32(ny), 8u, outcome, SC_U32(st->m_current_turn));
    if (res != TileEntryRes::Cleared) {
        return false;
    }
    const UnitAddKey key = UnitAddKey::from_raw(head);
    if (UnitMovementMng::can_step(*st, key, nx, ny, nullptr)) {
        (void)UnitMovementMng::apply_step(*st, key, nx, ny);
        return true;
    }
    return false;
}

void ResolvePathStall::on_event (const Event& ev) {
    const u16 head = ev.m_path_stall.m_head;
    const u16 walk_fn = ev.m_path_stall.m_walk_fn;
    const u16 nx = ev.m_path_stall.m_nx;
    const u16 ny = ev.m_path_stall.m_ny;
    const u32 cont = ev.m_path_stall.m_cont;
    Event walk{};
    if (cont != U32_KEY_NULL && cont < CONT_N) {
        walk = s_cont[static_cast<u16>(cont)];
        free_cont(static_cast<u16>(cont));
    }
    (void)try_clear(head, nx, ny);
    if (walk_fn != U16_KEY_NULL && EventScheduler::ready()) {
        EventScheduler::schedule(0, walk_fn, walk);
    }
}

bool ResolvePathStall::reg () {
    boot_cont();
    return EventScheduler::reg_fn(FN, on_event);
}

void ResolvePathStall::arm (u16 head, u16 nx, u16 ny, u16 delay) {
    ahead(head, nx, ny, delay, U16_KEY_NULL, Event{});
}

void ResolvePathStall::ahead (u16 head, u16 nx, u16 ny, u16 delay, u16 walk_fn, const Event& walk) {
    if (!EventScheduler::ready() || head == U16_KEY_NULL) {
        return;
    }
    Event ev{};
    ev.m_path_stall.m_head = head;
    ev.m_path_stall.m_walk_fn = walk_fn;
    ev.m_path_stall.m_nx = nx;
    ev.m_path_stall.m_ny = ny;
    ev.m_path_stall.m_cont = U32_KEY_NULL;
    if (walk_fn != U16_KEY_NULL) {
        const u16 slot = claim_cont();
        if (slot == U16_KEY_NULL) {
            EventScheduler::schedule(delay, walk_fn, walk);
            return;
        }
        s_cont[slot] = walk;
        ev.m_path_stall.m_cont = slot;
    }
    EventScheduler::schedule(delay, FN, ev);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
