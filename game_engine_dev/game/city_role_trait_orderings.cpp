//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "city_role_trait_orderings.h"

#include <cstdlib>
#include <cstring>

#include "bit_array.h"
#include "city_role_static_data.h"
#include "city_role_trait_attribution.h"
#include "civ_trait_affinity.h"
#include "trait_affinity_map.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

u16* CityRoleTraitOrderings::m_orders = nullptr;
u16* CityRoleTraitOrderings::m_lucky_orders = nullptr;
u16 CityRoleTraitOrderings::m_n = 0;

//================================================================================================================================
//=> - Score helpers -
//================================================================================================================================

struct OrdRow {
    u16 m_idx;
    i32 m_score;
};

static i32 item_score (CivTrait owner, u16 idx, bool lucky) {
    i32 s = static_cast<i32>(CityRoleTraitAttribution::base(idx, owner));
    if (lucky) {
        s = s + static_cast<i32>(CityRoleTraitAttribution::lucky(idx));
    }
    return s;
}

static int ord_cmp (const void* a, const void* b) {
    const OrdRow* ra = static_cast<const OrdRow*>(a);
    const OrdRow* rb = static_cast<const OrdRow*>(b);
    if (ra->m_score > rb->m_score) {
        return -1;
    }
    if (ra->m_score < rb->m_score) {
        return 1;
    }
    if (ra->m_idx < rb->m_idx) {
        return -1;
    }
    if (ra->m_idx > rb->m_idx) {
        return 1;
    }
    return 0;
}

static void fill_table (u16* orders, u16 n, OrdRow* rows, bool lucky) {
    for (u16 ti = 0; ti < CivTraitAffinity::k_n; ++ti) {
        const CivTrait owner = static_cast<CivTrait>(ti);
        for (u16 i = 0; i < n; ++i) {
            rows[i].m_idx = i;
            rows[i].m_score = item_score(owner, i, lucky);
        }
        std::qsort(rows, static_cast<size_t>(n), sizeof(OrdRow), ord_cmp);
        u16* row = orders + static_cast<u32>(ti) * static_cast<u32>(n);
        for (u16 i = 0; i < n; ++i) {
            row[i] = rows[i].m_idx;
        }
    }
}

//================================================================================================================================
//=> - CityRoleTraitOrderings -
//================================================================================================================================

bool CityRoleTraitOrderings::begin (const CityRoleStaticData& roles, const TraitAffinityMap& aff) {
    clear();
    if (!CityRoleTraitAttribution::ready()) {
        if (!CityRoleTraitAttribution::begin(roles, aff)) {
            return false;
        }
    }
    const u16 n = CityRoleTraitAttribution::role_n();
    if (n == 0 || n != roles.get_item_count()) {
        return false;
    }
    const u32 bytes = static_cast<u32>(CivTraitAffinity::k_n) * static_cast<u32>(n) * sizeof(u16);
    u16* orders = static_cast<u16*>(std::malloc(bytes));
    u16* lucky_orders = static_cast<u16*>(std::malloc(bytes));
    OrdRow* rows = static_cast<OrdRow*>(std::malloc(static_cast<size_t>(n) * sizeof(OrdRow)));
    if (orders == nullptr || lucky_orders == nullptr || rows == nullptr) {
        std::free(orders);
        std::free(lucky_orders);
        std::free(rows);
        return false;
    }

    m_orders = orders;
    m_lucky_orders = lucky_orders;
    m_n = n;
    fill_table(orders, n, rows, false);
    fill_table(lucky_orders, n, rows, true);
    std::free(rows);
    return true;
}

void CityRoleTraitOrderings::clear () {
    if (m_orders != nullptr) {
        std::free(m_orders);
        m_orders = nullptr;
    }
    if (m_lucky_orders != nullptr) {
        std::free(m_lucky_orders);
        m_lucky_orders = nullptr;
    }
    m_n = 0;
}

bool CityRoleTraitOrderings::ready () {
    return m_orders != nullptr && m_lucky_orders != nullptr && m_n > 0;
}

u16 CityRoleTraitOrderings::role_n () {
    return m_n;
}

u16 CityRoleTraitOrderings::at (u16 trait_idx, u16 slot, bool lucky) {
    if (m_orders == nullptr || m_lucky_orders == nullptr || trait_idx >= CivTraitAffinity::k_n || slot >= m_n) {
        return U16_KEY_NULL;
    }
    const u16* row = (lucky ? m_lucky_orders : m_orders) + static_cast<u32>(trait_idx) * static_cast<u32>(m_n);
    return row[slot];
}

u16 CityRoleTraitOrderings::pick (const BitArrayCL& available, u16 trait_idx, bool lucky, u16 start_slot) {
    if (m_orders == nullptr || m_lucky_orders == nullptr || trait_idx >= CivTraitAffinity::k_n) {
        return U16_KEY_NULL;
    }
    const u16* row = (lucky ? m_lucky_orders : m_orders) + static_cast<u32>(trait_idx) * static_cast<u32>(m_n);
    const u32 avail_n = available.get_count();
    for (u16 s = start_slot; s < m_n; ++s) {
        const u16 idx = row[s];
        if (static_cast<u32>(idx) >= avail_n) {
            continue;
        }
        if (available.get_bit(idx) != 0) {
            return idx;
        }
    }
    return U16_KEY_NULL;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
