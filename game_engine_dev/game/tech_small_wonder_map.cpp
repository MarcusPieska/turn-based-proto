//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "tech_small_wonder_map.h"

#include <cstdlib>

#include "bit_array.h"
#include "item_reqs.h"
#include "small_wonder_static_data.h"
#include "small_wonder_static_key.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

BitArrayCL** TechSmallWonderMap::m_rows = nullptr;
BitArrayCL* TechSmallWonderMap::m_any = nullptr;
u16 TechSmallWonderMap::m_tech_n = 0;
u16 TechSmallWonderMap::m_sw_n = 0;

//================================================================================================================================
//=> - TechSmallWonderMap -
//================================================================================================================================

bool TechSmallWonderMap::begin (u16 tech_n, const SmallWonderStaticData& sw) {
    clear();
    const u16 sw_n = sw.get_item_count();
    if (tech_n == 0 || sw_n == 0) {
        return false;
    }
    BitArrayCL* any = new BitArrayCL(tech_n);
    if (any == nullptr) {
        return false;
    }
    BitArrayCL** rows = static_cast<BitArrayCL**>(std::malloc(static_cast<size_t>(tech_n) * sizeof(BitArrayCL*)));
    if (rows == nullptr) {
        delete any;
        return false;
    }
    for (u16 t = 0; t < tech_n; ++t) {
        rows[t] = nullptr;
    }
    for (u16 t = 0; t < tech_n; ++t) {
        BitArrayCL* bits = new BitArrayCL(sw_n);
        if (bits == nullptr) {
            for (u16 j = 0; j < t; ++j) {
                delete rows[j];
            }
            std::free(rows);
            delete any;
            return false;
        }
        rows[t] = bits;
    }
    for (u16 s = 0; s < sw_n; ++s) {
        const SmallWonderStaticDataStruct& item = sw.get_item(SmallWonderStaticDataKey::from_raw(s));
        for (u8 i = 0; i < MAX_PREREQ_COUNT; ++i) {
            if (item.reqs.types[i] != ITEM_REQ_TYPE_TECH) {
                continue;
            }
            const u16 tech = item.reqs.indices[i];
            if (tech >= tech_n) {
                continue;
            }
            rows[tech]->set_bit(s);
            any->set_bit(tech);
        }
    }
    m_rows = rows;
    m_any = any;
    m_tech_n = tech_n;
    m_sw_n = sw_n;
    return true;
}

void TechSmallWonderMap::clear () {
    if (m_rows != nullptr) {
        for (u16 t = 0; t < m_tech_n; ++t) {
            delete m_rows[t];
            m_rows[t] = nullptr;
        }
        std::free(m_rows);
        m_rows = nullptr;
    }
    delete m_any;
    m_any = nullptr;
    m_tech_n = 0;
    m_sw_n = 0;
}

bool TechSmallWonderMap::ready () {
    return m_rows != nullptr && m_any != nullptr && m_tech_n > 0 && m_sw_n > 0;
}

u16 TechSmallWonderMap::tech_n () {
    return m_tech_n;
}

u16 TechSmallWonderMap::sw_n () {
    return m_sw_n;
}

bool TechSmallWonderMap::yields_any (u16 tech_idx) {
    if (m_any == nullptr || tech_idx >= m_tech_n) {
        return false;
    }
    return m_any->get_bit(tech_idx) != 0;
}

const BitArrayCL* TechSmallWonderMap::row (u16 tech_idx) {
    if (m_rows == nullptr || tech_idx >= m_tech_n) {
        return nullptr;
    }
    return m_rows[tech_idx];
}

bool TechSmallWonderMap::has (u16 tech_idx, u16 sw_idx) {
    const BitArrayCL* bits = row(tech_idx);
    if (bits == nullptr || sw_idx >= m_sw_n) {
        return false;
    }
    return bits->get_bit(sw_idx) != 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
