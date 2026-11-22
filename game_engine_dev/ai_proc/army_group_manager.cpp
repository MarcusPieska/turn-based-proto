//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "army_group_manager.h"

#include "city.h"
#include "empire_muster.h"
#include "game_state.h"
#include "log_dbg.h"
#include "muster_dispatch.h"
#include "sector_path_gradients.h"
#include "unit_add_struct.h"
#include "unit_group_management.h"
#include "unit_movement_mng.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

ArmyGroupManager::DepTrack ArmyGroupManager::s_dep[ArmyGroupManager::k_seat_cap];
ArmyGroupManager::StandArmy ArmyGroupManager::s_stand[ArmyGroupManager::k_seat_cap][ArmyGroupManager::k_grp_use];

//================================================================================================================================
//=> - ArmyGroupManager -
//================================================================================================================================

ArmyGroupManager::ArmyGroupManager (GameState& st, u16 seat) :
    m_st(st),
    m_seat(seat),
    m_atk_n(0u),
    m_flag_i(U16_KEY_NULL),
    m_stg_x(0u),
    m_stg_y(0u),
    m_stg_on(false) {
    for (u16 i = 0; i < k_atk_cap; ++i) {
        m_atk[i].clr_slot(i);
    }
}

ArmyGroupManager::~ArmyGroupManager () {
    path_drop_all();
}

void ArmyGroupManager::reset_slots () {
    m_atk_n = 0u;
    m_flag_i = U16_KEY_NULL;
    for (u16 i = 0; i < k_atk_cap; ++i) {
        path_drop(i);
        m_atk[i].clr_slot(i);
    }
}

void ArmyGroupManager::path_drop (u16 army_i) {
    if (army_i >= k_atk_cap) {
        return;
    }
    if (m_atk[army_i].m_paths != nullptr && m_atk[army_i].m_path_i != U16_KEY_NULL) {
        m_atk[army_i].m_paths->release(m_atk[army_i].m_path_i);
    }
    m_atk[army_i].m_paths = nullptr;
    m_atk[army_i].m_path_i = U16_KEY_NULL;
}

void ArmyGroupManager::path_drop_all () {
    for (u16 i = 0; i < k_atk_cap; ++i) {
        path_drop(i);
    }
}

ArmyGroupState* ArmyGroupManager::army (u16 i) {
    return (i < k_atk_cap) ? &m_atk[i] : nullptr;
}

const ArmyGroupState* ArmyGroupManager::army (u16 i) const {
    return (i < k_atk_cap) ? &m_atk[i] : nullptr;
}

ArmyGroupState& ArmyGroupManager::at (u16 i) {
    return m_atk[i];
}

const ArmyGroupState& ArmyGroupManager::at (u16 i) const {
    return m_atk[i];
}

u16 ArmyGroupManager::atk_n () const {
    return m_atk_n;
}

void ArmyGroupManager::set_atk_n (u16 n) {
    m_atk_n = n;
}

u16 ArmyGroupManager::flag_i () const {
    return m_flag_i;
}

void ArmyGroupManager::set_flag_i (u16 i) {
    m_flag_i = i;
}

u16 ArmyGroupManager::grp_use_n () const {
    return (m_atk_n < k_grp_use) ? m_atk_n : k_grp_use;
}

u16 ArmyGroupManager::atk_hd (u16 i) const {
    return (i < k_atk_cap) ? m_atk[i].m_hd : U16_KEY_NULL;
}

u16 ArmyGroupManager::split_hd (u16 i) const {
    return (i < k_atk_cap) ? m_atk[i].m_split : U16_KEY_NULL;
}

bool ArmyGroupManager::has_armies () const {
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (m_atk[i].m_hd != U16_KEY_NULL) {
            return true;
        }
    }
    return false;
}

bool ArmyGroupManager::bind_standing (u16 i, u16 hd, u16 front) {
    if (i >= k_grp_use || hd == U16_KEY_NULL) {
        return false;
    }
    const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(hd));
    if (u == nullptr) {
        return false;
    }
    path_drop(i);
    m_atk[i].m_hd = hd;
    m_atk[i].m_split = U16_KEY_NULL;
    m_atk[i].m_front = front;
    m_atk[i].m_idx = i;
    m_atk[i].m_phase = ArmyPhase::Idle;
    m_atk[i].m_stall = false;
    m_atk[i].m_br_tot = 0u;
    m_atk[i].m_br_last = 0u;
    m_atk[i].m_assault = WarAssault::Fail;
    UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(hd), 1u);
    UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(hd), 1u);
    if (static_cast<u16>(i + 1u) > m_atk_n) {
        m_atk_n = static_cast<u16>(i + 1u);
    }
    if (m_flag_i == U16_KEY_NULL) {
        m_flag_i = i;
        LOG_WAR_FLAG_SET::LOG(SC_U32(m_seat), SC_U32(m_flag_i), SC_U32(m_st.m_current_turn));
    }
    dep_note_army(hd);
    return true;
}

void ArmyGroupManager::drop_army (u16 army_i) {
    if (army_i >= k_atk_cap) {
        return;
    }
    path_drop(army_i);
    m_atk[army_i].m_hd = U16_KEY_NULL;
    m_atk[army_i].m_split = U16_KEY_NULL;
    m_atk[army_i].m_phase = ArmyPhase::Idle;
    m_atk[army_i].m_front = U16_KEY_NULL;
    if (m_flag_i != army_i) {
        return;
    }
    m_flag_i = U16_KEY_NULL;
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (m_atk[i].m_hd != U16_KEY_NULL) {
            m_flag_i = i;
            break;
        }
    }
}

bool ArmyGroupManager::bind_formed_head (UnitAddKey head, u16 tx, u16 ty) {
    if (!head.is_valid()) {
        return false;
    }
    reset_slots();
    unlock_stg();
    UnitMovementMng::set_grp_army(m_st, head, 1u);
    UnitMovementMng::set_grp_campaign(m_st, head, 1u);
    m_atk[0].m_hd = head.value();
    m_atk[0].m_tx = tx;
    m_atk[0].m_ty = ty;
    m_atk[0].m_idx = 0u;
    m_flag_i = 0u;
    m_atk_n = 1u;
    LOG_WAR_FLAG_SET::LOG(SC_U32(m_seat), SC_U32(m_flag_i), SC_U32(m_st.m_current_turn));
    dep_note_army(head.value());
    dep_note_xy(tx, ty);
    return true;
}

void ArmyGroupManager::clr_campaign () {
    unlock_stg();
    for (u16 i = 0; i < k_atk_cap; ++i) {
        if (m_atk[i].m_hd != U16_KEY_NULL) {
            UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(m_atk[i].m_hd), 0u);
        }
        if (m_atk[i].m_split != U16_KEY_NULL) {
            UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(m_atk[i].m_split), 0u);
        }
    }
}

bool ArmyGroupManager::lock_stg (u16 x, u16 y) {
    if (m_stg_on) {
        return m_stg_x == x && m_stg_y == y;
    }
    m_stg_x = x;
    m_stg_y = y;
    m_stg_on = true;
    return true;
}

void ArmyGroupManager::force_stg (u16 x, u16 y) {
    m_stg_x = x;
    m_stg_y = y;
    m_stg_on = true;
}

void ArmyGroupManager::unlock_stg () {
    m_stg_on = false;
}

bool ArmyGroupManager::stg_on () const {
    return m_stg_on;
}

u16 ArmyGroupManager::stg_x () const {
    return m_stg_x;
}

u16 ArmyGroupManager::stg_y () const {
    return m_stg_y;
}

void ArmyGroupManager::clr_army_flags () {
    for (u16 i = 0; i < k_atk_cap; ++i) {
        if (m_atk[i].m_hd != U16_KEY_NULL) {
            UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(m_atk[i].m_hd), 0u);
        }
        if (m_atk[i].m_split != U16_KEY_NULL) {
            UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(m_atk[i].m_split), 0u);
        }
    }
}

u32 ArmyGroupManager::army_size (u16 army_i) const {
    if (army_i >= k_atk_cap || m_atk[army_i].m_hd == U16_KEY_NULL) {
        return 0u;
    }
    u32 sz = 0u;
    UnitAddKey cur = UnitAddKey::from_raw(m_atk[army_i].m_hd);
    while (cur.is_valid()) {
        const UnitAddStruct* u = m_st.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        sz += static_cast<u32>(u->m_unit_size);
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    return sz;
}

void ArmyGroupManager::dep_add (u16* arr, u16 cap, u16 hd) {
    if (arr == nullptr || hd == U16_KEY_NULL) {
        return;
    }
    for (u16 i = 0; i < cap; ++i) {
        if (arr[i] == hd) {
            return;
        }
    }
    for (u16 i = 0; i < cap; ++i) {
        if (arr[i] == U16_KEY_NULL) {
            arr[i] = hd;
            return;
        }
    }
}

void ArmyGroupManager::dep_del (u16* arr, u16 cap, u16 hd) {
    if (arr == nullptr || hd == U16_KEY_NULL) {
        return;
    }
    for (u16 i = 0; i < cap; ++i) {
        if (arr[i] == hd) {
            arr[i] = U16_KEY_NULL;
        }
    }
}

void ArmyGroupManager::dep_idle_seat (u16 seat) {
    if (seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_dep_army; ++i) {
        s_dep[seat].m_army[i] = U16_KEY_NULL;
    }
    for (u16 i = 0; i < k_dep_rf; ++i) {
        s_dep[seat].m_rf[i] = U16_KEY_NULL;
    }
    for (u16 i = 0; i < k_dep_split; ++i) {
        s_dep[seat].m_split[i] = U16_KEY_NULL;
    }
    s_dep[seat].m_cx = U16_KEY_NULL;
    s_dep[seat].m_cy = U16_KEY_NULL;
    s_dep[seat].m_ax = U16_KEY_NULL;
    s_dep[seat].m_ay = U16_KEY_NULL;
}

void ArmyGroupManager::dep_note_army (u16 hd) {
    if (m_seat >= k_seat_cap) {
        return;
    }
    dep_add(s_dep[m_seat].m_army, k_dep_army, hd);
}

void ArmyGroupManager::dep_note_split (u16 hd) {
    if (m_seat >= k_seat_cap) {
        return;
    }
    dep_add(s_dep[m_seat].m_split, k_dep_split, hd);
}

void ArmyGroupManager::dep_note_xy (u16 x, u16 y) {
    if (m_seat >= k_seat_cap || x == U16_KEY_NULL) {
        return;
    }
    s_dep[m_seat].m_cx = x;
    s_dep[m_seat].m_cy = y;
}

void ArmyGroupManager::dep_note_army_xy (u16 x, u16 y) {
    if (m_seat >= k_seat_cap || x == U16_KEY_NULL) {
        return;
    }
    s_dep[m_seat].m_ax = x;
    s_dep[m_seat].m_ay = y;
}

void ArmyGroupManager::dep_del_army (u16 hd) {
    if (m_seat >= k_seat_cap) {
        return;
    }
    dep_del(s_dep[m_seat].m_army, k_dep_army, hd);
}

void ArmyGroupManager::dep_sync_rf () {
    if (m_seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_dep_rf; ++i) {
        s_dep[m_seat].m_rf[i] = U16_KEY_NULL;
    }
    EmpireMuster* emp = EmpireMuster::at(m_seat);
    if (emp == nullptr) {
        return;
    }
    const MusterDispatch& d = emp->disp();
    if (d.busy()) {
        dep_add(s_dep[m_seat].m_rf, k_dep_rf, d.hd().value());
    }
    const u16 ah = d.army();
    if (ah != U16_KEY_NULL) {
        dep_note_army(ah);
    }
}

void ArmyGroupManager::dep_sync_from_slots () {
    if (m_seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_dep_army; ++i) {
        s_dep[m_seat].m_army[i] = U16_KEY_NULL;
    }
    for (u16 i = 0; i < k_dep_split; ++i) {
        s_dep[m_seat].m_split[i] = U16_KEY_NULL;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        if (m_atk[i].m_hd != U16_KEY_NULL) {
            dep_note_army(m_atk[i].m_hd);
            dep_note_xy(m_atk[i].m_tx, m_atk[i].m_ty);
        }
        if (m_atk[i].m_split != U16_KEY_NULL) {
            dep_note_split(m_atk[i].m_split);
        }
    }
    dep_sync_rf();
}

void ArmyGroupManager::dep_clr_tile (u16 x, u16 y) {
    if (x == U16_KEY_NULL || y == U16_KEY_NULL || x >= m_st.m_map.width() || y >= m_st.m_map.height()) {
        return;
    }
    u16 cur = m_st.m_map.get_unit_hd(x, y);
    while (cur != U16_KEY_NULL) {
        UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
        if (u->m_player_idx == m_seat && (u->m_in_campaign != 0u || u->m_in_army != 0u)) {
            UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(cur), 0u);
            UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(cur), 0u);
        }
        cur = nxt;
    }
}

bool ArmyGroupManager::cap_xy (u16* ox, u16* oy) const {
    if (ox == nullptr || oy == nullptr || m_st.m_player_states == nullptr || m_seat >= m_st.m_player_n) {
        return false;
    }
    const u16 ci = m_st.m_player_states[m_seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return false;
    }
    const City* c = m_st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != m_seat) {
        return false;
    }
    *ox = c->get_x();
    *oy = c->get_y();
    return true;
}

void ArmyGroupManager::dep_release () {
    if (m_seat >= k_seat_cap) {
        return;
    }
    const u16* piles[3] = {s_dep[m_seat].m_army, s_dep[m_seat].m_rf, s_dep[m_seat].m_split};
    const u16 caps[3] = {k_dep_army, k_dep_rf, k_dep_split};
    for (u16 p = 0; p < 3u; ++p) {
        for (u16 i = 0; i < caps[p]; ++i) {
            const u16 raw = piles[p][i];
            if (raw == U16_KEY_NULL) {
                continue;
            }
            UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(raw), 0u);
            UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(raw), 0u);
        }
    }
    dep_clr_tile(s_dep[m_seat].m_ax, s_dep[m_seat].m_ay);
    dep_clr_tile(s_dep[m_seat].m_cx, s_dep[m_seat].m_cy);
    u16 cx = 0u;
    u16 cy = 0u;
    if (cap_xy(&cx, &cy)) {
        dep_clr_tile(cx, cy);
    }
    dep_idle_seat(m_seat);
}

bool ArmyGroupManager::try_form_xy (u16 front, u16 x, u16 y) {
    if (x == U16_KEY_NULL || y == U16_KEY_NULL) {
        return false;
    }
    UnitAddKey hd = UnitAddKey::None();
    if (!UnitGroupManagement::form_one_tile_army(m_st, x, y, m_seat, &hd) || !hd.is_valid()) {
        return false;
    }
    if (!bind_standing(0u, hd.value(), front)) {
        return false;
    }
    dep_note_army(hd.value());
    return true;
}

bool ArmyGroupManager::try_form_adj (u16 front, u16 cx, u16 cy) {
    if (cx == U16_KEY_NULL || cy == U16_KEY_NULL) {
        return false;
    }
    static const i8 k_dx[9] = {0, -1, 1, 0, 0, -1, -1, 1, 1};
    static const i8 k_dy[9] = {0, 0, 0, -1, 1, -1, 1, -1, 1};
    const u16 w = m_st.m_map.width();
    const u16 h = m_st.m_map.height();
    for (u16 i = 0; i < 9u; ++i) {
        const i32 nx = static_cast<i32>(cx) + static_cast<i32>(k_dx[i]);
        const i32 ny = static_cast<i32>(cy) + static_cast<i32>(k_dy[i]);
        if (nx < 0 || ny < 0 || nx >= static_cast<i32>(w) || ny >= static_cast<i32>(h)) {
            continue;
        }
        if (try_form_xy(front, static_cast<u16>(nx), static_cast<u16>(ny))) {
            return true;
        }
    }
    return false;
}

bool ArmyGroupManager::try_bind_hds (u16 front, const u16* arr, u16 cap) {
    if (arr == nullptr) {
        return false;
    }
    for (u16 i = 0; i < cap; ++i) {
        const u16 raw = arr[i];
        if (raw == U16_KEY_NULL) {
            continue;
        }
        const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(raw));
        if (u == nullptr || u->m_x == U16_KEY_NULL || u->m_health == 0u || u->m_player_idx != m_seat) {
            continue;
        }
        if (bind_standing(0u, raw, front)) {
            dep_note_army(raw);
            dep_note_army_xy(u->m_x, u->m_y);
            return true;
        }
    }
    return false;
}

bool ArmyGroupManager::try_tracked_hds (u16 front, const u16* arr, u16 cap) {
    if (arr == nullptr) {
        return false;
    }
    for (u16 i = 0; i < cap; ++i) {
        const u16 raw = arr[i];
        if (raw == U16_KEY_NULL) {
            continue;
        }
        const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(raw));
        if (u == nullptr || u->m_x == U16_KEY_NULL || u->m_health == 0u || u->m_player_idx != m_seat) {
            continue;
        }
        if (try_form_xy(front, u->m_x, u->m_y)) {
            return true;
        }
    }
    return false;
}

bool ArmyGroupManager::try_rebind (u16 front, u16 staging_x, u16 staging_y, u16 target_x, u16 target_y) {
    if (m_seat >= k_seat_cap) {
        return false;
    }
    dep_sync_rf();
    if (try_bind_hds(front, s_dep[m_seat].m_army, k_dep_army)) {
        return true;
    }
    if (try_bind_hds(front, s_dep[m_seat].m_rf, k_dep_rf)) {
        return true;
    }
    if (try_bind_hds(front, s_dep[m_seat].m_split, k_dep_split)) {
        return true;
    }
    if (try_form_xy(front, staging_x, staging_y)) {
        return true;
    }
    if (try_tracked_hds(front, s_dep[m_seat].m_army, k_dep_army)) {
        return true;
    }
    if (try_tracked_hds(front, s_dep[m_seat].m_rf, k_dep_rf)) {
        return true;
    }
    if (try_tracked_hds(front, s_dep[m_seat].m_split, k_dep_split)) {
        return true;
    }
    if (try_form_adj(front, s_dep[m_seat].m_ax, s_dep[m_seat].m_ay)) {
        return true;
    }
    u16 cx = 0u;
    u16 cy = 0u;
    if (cap_xy(&cx, &cy) && try_form_xy(front, cx, cy)) {
        return true;
    }
    if (try_form_adj(front, s_dep[m_seat].m_cx, s_dep[m_seat].m_cy)) {
        return true;
    }
    if (try_form_adj(front, target_x, target_y)) {
        return true;
    }
    return false;
}

void ArmyGroupManager::dep_clr_tile_seat (GameState& st, u16 seat, u16 x, u16 y) {
    if (x == U16_KEY_NULL || y == U16_KEY_NULL || x >= st.m_map.width() || y >= st.m_map.height()) {
        return;
    }
    u16 cur = st.m_map.get_unit_hd(x, y);
    while (cur != U16_KEY_NULL) {
        UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
        if (u->m_player_idx == seat && (u->m_in_campaign != 0u || u->m_in_army != 0u)) {
            UnitMovementMng::set_grp_army(st, UnitAddKey::from_raw(cur), 0u);
            UnitMovementMng::set_grp_campaign(st, UnitAddKey::from_raw(cur), 0u);
        }
        cur = nxt;
    }
}

void ArmyGroupManager::dep_release_seat (GameState& st, u16 seat) {
    if (seat >= k_seat_cap) {
        return;
    }
    const u16* piles[3] = {s_dep[seat].m_army, s_dep[seat].m_rf, s_dep[seat].m_split};
    const u16 caps[3] = {k_dep_army, k_dep_rf, k_dep_split};
    for (u16 p = 0; p < 3u; ++p) {
        for (u16 i = 0; i < caps[p]; ++i) {
            const u16 raw = piles[p][i];
            if (raw == U16_KEY_NULL) {
                continue;
            }
            UnitMovementMng::set_grp_army(st, UnitAddKey::from_raw(raw), 0u);
            UnitMovementMng::set_grp_campaign(st, UnitAddKey::from_raw(raw), 0u);
        }
    }
    dep_clr_tile_seat(st, seat, s_dep[seat].m_ax, s_dep[seat].m_ay);
    dep_clr_tile_seat(st, seat, s_dep[seat].m_cx, s_dep[seat].m_cy);
    if (st.m_player_states != nullptr && seat < st.m_player_n) {
        const u16 ci = st.m_player_states[seat].m_muster_city;
        if (ci != U16_KEY_NULL) {
            const City* c = st.m_cities.get_city(ci);
            if (c != nullptr && c->get_owner() == seat) {
                dep_clr_tile_seat(st, seat, c->get_x(), c->get_y());
            }
        }
    }
    dep_idle_seat(seat);
}

void ArmyGroupManager::seat_idle (u16 seat) {
    if (seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        s_stand[seat][i].m_hd = U16_KEY_NULL;
        s_stand[seat][i].m_front = U16_KEY_NULL;
    }
    dep_idle_seat(seat);
}

void ArmyGroupManager::seat_idle_all (u16 n) {
    const u16 lim = (n < k_seat_cap) ? n : k_seat_cap;
    for (u16 s = 0; s < lim; ++s) {
        seat_idle(s);
    }
}

void ArmyGroupManager::stand_save (u16 seat, ArmyGroupManager* camp) {
    if (seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        s_stand[seat][i].m_hd = U16_KEY_NULL;
        s_stand[seat][i].m_front = U16_KEY_NULL;
    }
    if (camp == nullptr) {
        return;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        const ArmyGroupState* a = camp->army(i);
        if (a == nullptr || a->m_hd == U16_KEY_NULL) {
            continue;
        }
        s_stand[seat][i].m_hd = a->m_hd;
        s_stand[seat][i].m_front = a->m_front;
    }
}

void ArmyGroupManager::stand_clear_front (GameState& st, u16 seat, u16 fi) {
    if (seat >= k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        if (s_stand[seat][i].m_front != fi || s_stand[seat][i].m_hd == U16_KEY_NULL) {
            continue;
        }
        UnitMovementMng::set_grp_army(st, UnitAddKey::from_raw(s_stand[seat][i].m_hd), 0u);
        s_stand[seat][i].m_hd = U16_KEY_NULL;
        s_stand[seat][i].m_front = U16_KEY_NULL;
    }
}

u16 ArmyGroupManager::stand_load (ArmyGroupManager& camp, u16 seat) {
    u16 n = 0u;
    if (seat >= k_seat_cap) {
        return 0u;
    }
    for (u16 i = 0; i < k_grp_use; ++i) {
        const u16 hd = s_stand[seat][i].m_hd;
        if (hd == U16_KEY_NULL) {
            continue;
        }
        if (!camp.bind_standing(i, hd, s_stand[seat][i].m_front)) {
            s_stand[seat][i].m_hd = U16_KEY_NULL;
            s_stand[seat][i].m_front = U16_KEY_NULL;
            continue;
        }
        n = static_cast<u16>(n + 1u);
    }
    return n;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
