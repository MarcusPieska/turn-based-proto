//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "civic_trait_attribution.h"

#include <cstdlib>
#include <cstring>

#include "civic_static_data.h"
#include "civic_static_key.h"
#include "civ_trait_affinity.h"
#include "item_effect_helpers.h"
#include "item_effects.h"
#include "trait_aff_score.h"
#include "trait_affinity_map.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

u8* CivicTraitAttribution::m_masks = nullptr;
u16* CivicTraitAttribution::m_bases = nullptr;
u16* CivicTraitAttribution::m_lucky = nullptr;
u16 CivicTraitAttribution::m_n = 0;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static u8 trait_bit (CivTrait trait) {
    return static_cast<u8>(1u << static_cast<u16>(trait));
}

static void apply_token (const TraitAffinityMap& aff, cstr token, u8* mask, u16* scores, u16* lucky) {
    if (!token || !mask || !scores || !lucky) {
        return;
    }
    const u16 idx = aff.name_to_idx(token);
    if (idx == U16_KEY_NULL) {
        return;
    }
    const TraitAffinityRowStruct& row = aff.get_row(idx);
    for (u16 ti = 0; ti < CivTraitAffinity::k_n; ++ti) {
        const CivTrait owner = static_cast<CivTrait>(ti);
        scores[ti] = static_cast<u16>(scores[ti] + trait_aff_token_score(row, owner));
    }
    *lucky = static_cast<u16>(*lucky + row.m_lucky);
    for (u8 i = 0; i < row.m_trait_n; ++i) {
        *mask = static_cast<u8>(*mask | trait_bit(static_cast<CivTrait>(row.m_traits[i])));
    }
}

static void apply_effects (const TraitAffinityMap& aff, const ItemEffectsStruct& fx, u8* mask, u16* scores, u16* lucky) {
    for (u16 i = 0; i < MAX_EFFECT_COUNT; ++i) {
        const ItemEffectStruct& slot = fx.items[i];
        const ItemEffectType tp = static_cast<ItemEffectType>(slot.type);
        if (tp == ItemEffectType::NONE) {
            continue;
        }
        if (tp == ItemEffectType::BOOSTER) {
            apply_token(aff, ItemEffectHelper::booster_type_enum_to_str(slot.effect.booster.target_id), mask, scores, lucky);
            continue;
        }
        if (tp == ItemEffectType::PRODUCE) {
            const ItemEffectProduce& pr = slot.effect.produce;
            if (pr.kind == ItemProduceKind::YIELD) {
                apply_token(
                    aff,
                    ItemEffectHelper::produce_yield_enum_to_str(static_cast<ItemProduceYield>(pr.target_id)),
                    mask,
                    scores,
                    lucky);
            }
        }
    }
}

//================================================================================================================================
//=> - CivicTraitAttribution -
//================================================================================================================================

bool CivicTraitAttribution::begin (const CivicStaticData& civics, const TraitAffinityMap& aff) {
    clear();
    const u16 n = civics.get_item_count();
    if (n == 0 || aff.get_row_count() == 0) {
        return false;
    }
    const u32 score_n = static_cast<u32>(n) * static_cast<u32>(CivTraitAffinity::k_n);
    u8* masks = static_cast<u8*>(std::malloc(static_cast<size_t>(n)));
    u16* bases = static_cast<u16*>(std::malloc(static_cast<size_t>(score_n) * sizeof(u16)));
    u16* lucky = static_cast<u16*>(std::malloc(static_cast<size_t>(n) * sizeof(u16)));
    if (masks == nullptr || bases == nullptr || lucky == nullptr) {
        std::free(masks);
        std::free(bases);
        std::free(lucky);
        return false;
    }
    std::memset(masks, 0, static_cast<size_t>(n));
    std::memset(bases, 0, static_cast<size_t>(score_n) * sizeof(u16));
    std::memset(lucky, 0, static_cast<size_t>(n) * sizeof(u16));
    for (u16 i = 0; i < n; ++i) {
        const CivicStaticDataStruct& item = civics.get_item(CivicStaticDataKey::from_raw(i));
        apply_effects(aff, item.effects, &masks[i], bases + static_cast<u32>(i) * CivTraitAffinity::k_n, &lucky[i]);
    }
    m_masks = masks;
    m_bases = bases;
    m_lucky = lucky;
    m_n = n;
    return true;
}

void CivicTraitAttribution::clear () {
    if (m_masks != nullptr) {
        std::free(m_masks);
        m_masks = nullptr;
    }
    if (m_bases != nullptr) {
        std::free(m_bases);
        m_bases = nullptr;
    }
    if (m_lucky != nullptr) {
        std::free(m_lucky);
        m_lucky = nullptr;
    }
    m_n = 0;
}

bool CivicTraitAttribution::ready () {
    return m_masks != nullptr && m_bases != nullptr && m_lucky != nullptr && m_n > 0;
}

u16 CivicTraitAttribution::civic_n () {
    return m_n;
}

u8 CivicTraitAttribution::mask (u16 civic_idx) {
    if (m_masks == nullptr || civic_idx >= m_n) {
        return 0;
    }
    return m_masks[civic_idx];
}

u16 CivicTraitAttribution::base (u16 civic_idx, CivTrait owner) {
    if (m_bases == nullptr || civic_idx >= m_n) {
        return 0;
    }
    const u16 ti = static_cast<u16>(owner);
    if (ti >= CivTraitAffinity::k_n) {
        return 0;
    }
    return m_bases[static_cast<u32>(civic_idx) * CivTraitAffinity::k_n + ti];
}

u16 CivicTraitAttribution::lucky (u16 civic_idx) {
    if (m_lucky == nullptr || civic_idx >= m_n) {
        return 0;
    }
    return m_lucky[civic_idx];
}

bool CivicTraitAttribution::has (u16 civic_idx, CivTrait trait) {
    return (mask(civic_idx) & trait_bit(trait)) != 0;
}

bool CivicTraitAttribution::add_tag (u16 civic_idx, CivTrait trait) {
    if (m_masks == nullptr || civic_idx >= m_n) {
        return false;
    }
    m_masks[civic_idx] = static_cast<u8>(m_masks[civic_idx] | trait_bit(trait));
    return true;
}

u16 CivicTraitAttribution::count_for (CivTrait trait) {
    if (m_masks == nullptr) {
        return 0;
    }
    const u8 bit = trait_bit(trait);
    u16 n = 0;
    for (u16 i = 0; i < m_n; ++i) {
        if ((m_masks[i] & bit) != 0) {
            n = static_cast<u16>(n + 1u);
        }
    }
    return n;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
