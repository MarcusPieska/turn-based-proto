//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "city_role_small_wonder_map.h"

#include <cstdlib>

#include "bit_array.h"
#include "city_role_static_data.h"
#include "city_role_static_key.h"
#include "item_effects.h"
#include "small_wonder_static_data.h"
#include "small_wonder_static_key.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

BitArrayCL** CityRoleSmallWonderMap::m_rows = nullptr;
u16 CityRoleSmallWonderMap::m_role_n = 0;
u16 CityRoleSmallWonderMap::m_sw_n = 0;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool fx_has_booster (const ItemEffectsStruct& fx, ItemEffectBoosterType tp) {
    for (u16 i = 0; i < MAX_EFFECT_COUNT; ++i) {
        const ItemEffectStruct& slot = fx.items[i];
        if (slot.type != static_cast<u16>(ItemEffectType::BOOSTER)) {
            continue;
        }
        if (slot.effect.booster.target_id == tp) {
            return true;
        }
    }
    return false;
}

static bool role_hits_sw (const BoosterTypeList& boosters, const ItemEffectsStruct& fx) {
    for (u8 i = 0; i < boosters.m_n; ++i) {
        if (fx_has_booster(fx, boosters.m_types[i])) {
            return true;
        }
    }
    return false;
}

//================================================================================================================================
//=> - CityRoleSmallWonderMap -
//================================================================================================================================

bool CityRoleSmallWonderMap::begin (const CityRoleStaticData& roles, const SmallWonderStaticData& sw) {
    clear();
    const u16 role_n = roles.get_item_count();
    const u16 sw_n = sw.get_item_count();
    if (role_n == 0 || sw_n == 0) {
        return false;
    }
    BitArrayCL** rows = static_cast<BitArrayCL**>(std::malloc(static_cast<size_t>(role_n) * sizeof(BitArrayCL*)));
    if (rows == nullptr) {
        return false;
    }
    for (u16 r = 0; r < role_n; ++r) {
        rows[r] = nullptr;
    }
    for (u16 r = 0; r < role_n; ++r) {
        BitArrayCL* bits = new BitArrayCL(sw_n);
        if (bits == nullptr) {
            for (u16 j = 0; j < r; ++j) {
                delete rows[j];
            }
            std::free(rows);
            return false;
        }
        const CityRoleStaticDataStruct& role = roles.get_item(CityRoleStaticDataKey::from_raw(r));
        for (u16 s = 0; s < sw_n; ++s) {
            const SmallWonderStaticDataStruct& item = sw.get_item(SmallWonderStaticDataKey::from_raw(s));
            if (role_hits_sw(role.boosters, item.effects)) {
                bits->set_bit(s);
            }
        }
        rows[r] = bits;
    }
    m_rows = rows;
    m_role_n = role_n;
    m_sw_n = sw_n;
    return true;
}

void CityRoleSmallWonderMap::clear () {
    if (m_rows != nullptr) {
        for (u16 r = 0; r < m_role_n; ++r) {
            delete m_rows[r];
            m_rows[r] = nullptr;
        }
        std::free(m_rows);
        m_rows = nullptr;
    }
    m_role_n = 0;
    m_sw_n = 0;
}

bool CityRoleSmallWonderMap::ready () {
    return m_rows != nullptr && m_role_n > 0 && m_sw_n > 0;
}

u16 CityRoleSmallWonderMap::role_n () {
    return m_role_n;
}

u16 CityRoleSmallWonderMap::sw_n () {
    return m_sw_n;
}

const BitArrayCL* CityRoleSmallWonderMap::row (u16 role_idx) {
    if (m_rows == nullptr || role_idx >= m_role_n) {
        return nullptr;
    }
    return m_rows[role_idx];
}

bool CityRoleSmallWonderMap::has (u16 role_idx, u16 sw_idx) {
    const BitArrayCL* bits = row(role_idx);
    if (bits == nullptr || sw_idx >= m_sw_n) {
        return false;
    }
    return bits->get_bit(sw_idx) != 0;
}

u16 CityRoleSmallWonderMap::count_for (u16 role_idx) {
    const BitArrayCL* bits = row(role_idx);
    if (bits == nullptr) {
        return 0;
    }
    u16 n = 0;
    for (u16 s = 0; s < m_sw_n; ++s) {
        if (bits->get_bit(s) != 0) {
            n = static_cast<u16>(n + 1u);
        }
    }
    return n;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
