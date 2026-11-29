//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "research_turn_handler.h"
#include "assert_log.h"
#include "bit_array.h"
#include "civ_static_data.h"
#include "civ_static_key.h"
#include "civ_trait_enum.h"
#include "civic_adopt_helper.h"
#include "game_state.h"
#include "small_wonder_planner.h"
#include "general_assessor.h"
#include "runtime_statics.h"
#include "tech_static_data.h"
#include "tech_trait_orderings.h"
#include "tech_age_mng.h"
#include "log_dbg.h"

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void clr_owned (BitArrayCL& available, const BitArrayCL& owned) {
    const u32 n = available.get_count();
    for (u32 i = 0; i < n; ++i) {
        if (owned.get_bit(i) != 0) {
            available.clear_bit(i);
        }
    }
}

static void clr_age_locked (BitArrayCL& available, const TechAgeMng& ages) {
    const u32 n = available.get_count();
    for (u32 i = 0; i < n; ++i) {
        if (available.get_bit(i) == 0) {
            continue;
        }
        if (!ages.is_available(static_cast<u16>(i))) {
            available.clear_bit(i);
        }
    }
}

static void pick_target (PlayerState& ps, const RuntimeStatics& st) {
    if (ps.m_current_research_target_idx != U16_KEY_NULL) {
        return;
    }
    const u16 tech_n = st.tech().get_item_count();
    GAME_EXPECT(tech_n != 0, "ResearchTurnHandler pick_target tech count");
    GAME_EXPECT(ps.m_tech_age != nullptr, "ResearchTurnHandler pick_target tech age");
    if (ps.m_techs_researched == nullptr) {
        ps.m_techs_researched = new BitArrayCL(tech_n);
    }
    GAME_EXPECT(ps.m_techs_researched != nullptr, "ResearchTurnHandler pick_target techs null");
    BitArrayCL resource(st.resource().get_item_count());
    BitArrayCL building(st.building().get_item_count());
    BitArrayCL toggle_city(st.toggle_city().get_item_count());
    BitArrayCL civ(st.civ().get_item_count()); 
    for (u32 i = 0; i < resource.get_count(); ++i) { 
        resource.set_bit(i);
    }
    GAME_EXPECT(ps.m_civ_index < civ.get_count(), "ResearchTurnHandler pick_target civ index");
    civ.set_bit(ps.m_civ_index);
    BitArrayCL civ_trait(st.civ_trait().get_item_count());
    GAME_EXPECT(ps.m_civ_index < st.civ().get_item_count(), "ResearchTurnHandler pick_target civ row");
    const CivStaticDataStruct& civ_row = st.civ().get_item(CivStaticDataKey::from_raw(ps.m_civ_index));
    for (u32 t = 0; t < MAX_CIV_TRAIT_COUNT; ++t) {
        const u16 tix = civ_row.traits.indices[t];
        if (tix != U16_KEY_NULL && tix < civ_trait.get_count()) {
            civ_trait.set_bit(tix);
        }
    }
    AssessorCtx ctx = {};
    ctx.m_tech = ps.m_techs_researched;
    ctx.m_civ = &civ;
    ctx.m_city_idx = 0;
    ctx.m_resource_bank = nullptr;
    ctx.m_building_bank = nullptr;
    ctx.m_toggle_city_bank = nullptr;
    ctx.m_resource = &resource;
    ctx.m_building = &building;
    ctx.m_toggle_city = &toggle_city;
    ctx.m_civ_trait = &civ_trait;
    BitArrayCL available(tech_n);
    const TechStaticDataStruct* items = &st.tech().get_item(TechStaticDataKey::from_raw(0));
    GeneralAssessor::assess_tech(&available, tech_n, items, ctx);
    clr_owned(available, *ps.m_techs_researched);
    clr_age_locked(available, *ps.m_tech_age);

    const CivTrait trait = static_cast<CivTrait>(civ_row.traits.indices[0]);
    GAME_EXPECT(TechTraitOrderings::ready(), "ResearchTurnHandler pick_target orderings");
    const u16 pick = TechTraitOrderings::pick(available, static_cast<u16>(trait), ps.m_lucky != 0u);
    if (pick == U16_KEY_NULL) {
        return;
    }
    ps.m_current_research_target_idx = pick;
}

static void bank_commerce (PlayerState& ps) {
    GAME_EXPECT(ps.m_research_spending_perc <= 100u, "ResearchTurnHandler bank_commerce perc");
    const u16 perc = ps.m_research_spending_perc;
    const u32 from = ps.m_commerce_from_turn;
    const u32 to_research = (from * static_cast<u32>(perc)) / 100u;
    const u32 to_commerce = from - to_research;
    ps.m_research = ps.m_research + to_research;
    ps.m_commerce = ps.m_commerce + to_commerce;
    ps.m_commerce_from_turn = 0;
}

static void finish_ready (GameState& state, u16 player) {
    GAME_EXPECT(state.m_statics != nullptr, "ResearchTurnHandler finish_ready statics");
    GAME_EXPECT(state.m_player_states != nullptr, "ResearchTurnHandler finish_ready seats");
    GAME_EXPECT(player < state.m_player_n, "ResearchTurnHandler finish_ready player");
    PlayerState& ps = state.m_player_states[player];
    const RuntimeStatics& st = *state.m_statics;
    GAME_EXPECT(ps.m_techs_researched != nullptr, "ResearchTurnHandler finish_ready techs null");
    GAME_EXPECT(ps.m_tech_age != nullptr, "ResearchTurnHandler finish_ready tech age");
    while (true) {
        if (ps.m_current_research_target_idx == U16_KEY_NULL) {
            pick_target(ps, st);
        }
        const u16 tgt = ps.m_current_research_target_idx;
        if (tgt == U16_KEY_NULL) {
            return;
        }
        GAME_EXPECT(tgt < st.tech().get_item_count(), "ResearchTurnHandler finish_ready target");
        const u32 cost = st.tech().get_item(TechStaticDataKey::from_raw(tgt)).cost;
        if (ps.m_research < cost) {
            return;
        }
        ps.m_research = ps.m_research - cost;
        ps.m_techs_researched->set_bit(tgt);
        ps.m_tech_age->log_tech(tgt);
        LOG_PLAYER_TECH_DISCOVER::LOG(player, tgt);
        ps.m_tech_just_researched = 1;
        ps.m_current_research_target_idx = U16_KEY_NULL;
        SmallWonderPlanner::on_tech(state, player, tgt);
        CivicAdoptHelper::fill(state, player);
    }
}

//================================================================================================================================
//=> - ResearchTurnHandler -
//================================================================================================================================

void ResearchTurnHandler::begin (GameState& state) {
    GAME_EXPECT(state.m_player_states != nullptr, "ResearchTurnHandler begin got nullptr player states");
    GAME_EXPECT(state.m_statics != nullptr, "ResearchTurnHandler begin got nullptr statics");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        pick_target(state.m_player_states[p], *state.m_statics);
    }
}

void ResearchTurnHandler::handle (GameState& state, u16 player) {
    GAME_EXPECT(state.m_player_states != nullptr, "ResearchTurnHandler handle got nullptr player states");
    GAME_EXPECT(state.m_statics != nullptr, "ResearchTurnHandler handle got nullptr statics");
    GAME_EXPECT(player < state.m_player_n, "ResearchTurnHandler handle player out of bounds");
    PlayerState& ps = state.m_player_states[player];
    bank_commerce(ps);
    finish_ready(state, player);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
