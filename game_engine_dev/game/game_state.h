//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef GAME_STATE_H
#define GAME_STATE_H

#define SETTLER_MISSION_SLOTS 20
#define GENERAL_SLOTS 10

#include "game_array_simple.h"
#include "bit_array.h"
#include "map_bit_overlay.h"
#include "map_bit_array_overlay.h"

#include "fort_add_vector.h"
#include "mine_add_vector.h"
#include "monastery_add_vector.h"
#include "outpost_add_vector.h"
#include "plantation_add_vector.h"
#include "shipyard_add_vector.h"
#include "trade_post_add_vector.h"
#include "unit_add_vector.h"
#include "unit_add_vector_key.h"
#include "civ_relations.h"
#include "combat_mods.h"
#include "city.h"
#include "city_array.h"
#include "sector_network.h"
#include "sector_network_router.h"
#include "city_network.h"

#include "army_general.h"
#include "army_role_count.h"
#include "game_primitives.h"
#include "gen_ai_helpers.h"
#include "resource_ledger.h"

class RuntimeStatics;
class TechAgeMng;

//================================================================================================================================
//=> - AiUnits -
//================================================================================================================================
//
//  AI land/naval unit production policy for a seat.
//
//================================================================================================================================

enum class AiUnits : u8 {
    AI_UNITS_DEFAULT = 0,
    AI_UNITS_AGGRESSIVE = 1
};

//================================================================================================================================
//=> - CityRoleAssign -
//================================================================================================================================

struct CityRoleAssign {
    u16 m_role; // City-role catalog index
    u16 m_city; // CityArray index hosting that role
};

//================================================================================================================================
//=> - PlayerState -
//================================================================================================================================
//
//  Per-player runtime slice inside GameState. One entry per seat in the match.
//  Binary (de)serialize of the seat array is owned by SimpleDynStateIO (used by GameIo::save/load_players).
//  Heap members are leaf buffers only; TechAgeMng process statics are setup-once and not part of the blob.
//
//================================================================================================================================

class PlayerState {
public:
    static constexpr float k_land_army_sup_fac = 2.0f; // Global free-support multiplier for army role builds

    PlayerState () {
        for (u16 i = 0; i < static_cast<u16>(SETTLER_MISSION_SLOTS); ++i) {
            m_settler_idx[i] = U16_KEY_NULL;
            m_settle_x[i] = U16_KEY_NULL;
            m_settle_y[i] = U16_KEY_NULL;
        }
    }

    u16* m_small_wonder_city = nullptr; // Built small wonder city index per catalog row; U16_KEY_NULL if none
    u16* m_small_wonder_plan = nullptr; // Planned SW city; U16_KEY_NULL = unlocked-unassigned or none
    CityRoleAssign* m_city_roles = nullptr; // Assigned (role,city) pairs; length m_city_role_cap
    u16 m_city_role_n = 0; // Filled prefix of m_city_roles
    u16 m_city_role_cap = 0; // Allocated role slots (= city-role catalog n)
    MapBitOverlay* m_explored_overlay = nullptr; // Fog/explored bit grid; same size as map
    BitArrayCL* m_techs_researched = nullptr; // Researched-tech bitset for this seat
    BitArrayCL* m_civics_adopted = nullptr; // Adopted-civic bitset for this seat
    TechAgeMng* m_tech_age = nullptr; // Per-seat age unlock gate; requires TechAgeMng::setup
    u32 m_commerce = 0; // Accumulated commerce treasury for this seat
    u32 m_research = 0; // Accumulated research beakers for this seat
    u32 m_commerce_from_turn = 0; // Commerce gained this turn; will split between commerce and research
    u16 m_ai_controlled = UINT16_MAX; // Nonzero if seat is AI-controlled
    u16 m_is_active = UINT16_MAX; // Nonzero if seat is still in the game
    u16 m_civ_index = UINT16_MAX; // Civ roster index for this seat
    u16 m_current_research_target_idx = U16_KEY_NULL; // Current research index
    u16 m_research_spending_perc = 100; // Percentage of commerce to spend on research; 0-100
    
    u16 m_free_land_unit_support = 0; // Free land-unit support from CIV_* buildings this turn
    u16 m_free_naval_unit_support = 0; // Free naval-unit support from CIV_* buildings this turn
    u16 m_land_unit_upkeep_needed = 0; // Land support demand this turn before civ free
    u16 m_naval_unit_upkeep_needed = 0; // Naval support demand this turn before civ free
    
    u16 m_target_new_land_unit_support = 0; // Wasted civ free land support; build target in upkeep-cost units
    u16 m_target_new_naval_unit_support = 0; // Wasted civ free naval support; build target in upkeep-cost units
    u16 m_this_turn_new_land_unit_build_support = 0; // Upkeep-cost of land units in production this turn
    u16 m_this_turn_new_naval_unit_build_support = 0; // Upkeep-cost of naval units in production this turn
    u16 m_last_turn_new_land_unit_build_support = 0; // Prior this-turn land build support; carried before reset
    u16 m_last_turn_new_naval_unit_build_support = 0; // Prior this-turn naval build support; carried before reset
    
    u16 m_worker_mvt_to_build_perc = 1000; // Build-cost multiplier in percent; 1000 means 10x for mp deficit

    u16 m_target_settlements = 0; // Desired settler count; 0 off; STM sets SETTLER_MISSION_SLOTS with sites / 2 with none
    u16 m_settler_idx[SETTLER_MISSION_SLOTS]; // Settler mission slots; length SETTLER_MISSION_SLOTS
    u16 m_settle_x[SETTLER_MISSION_SLOTS]; // Cached settle site x; length SETTLER_MISSION_SLOTS
    u16 m_settle_y[SETTLER_MISSION_SLOTS]; // Cached settle site y; length SETTLER_MISSION_SLOTS
    u16 m_settle_n = 0; // Valid prefix of m_settle_x/y; 0 means refill on next refresh_targets
    u16 m_scout_1_idx = U16_KEY_NULL; // Scout unit slot 1
    u16 m_scout_2_idx = U16_KEY_NULL; // Scout unit slot 2
    u16 m_scout_3_idx = U16_KEY_NULL; // Scout unit slot 3
    u16 m_scout_4_idx = U16_KEY_NULL; // Scout unit slot 4
    ArmyGeneral m_generals[GENERAL_SLOTS]; // Deployed generals; empty slots have grp()==U16_KEY_NULL

    // The counters below are zeroed after the city turn loop; i.e., the city loop will know last turns unit counts
    u16 m_last_turn_settler_count = 0; // Settlers counted during last unit pass (SettlerTurnHandler::handle)
    u16 m_this_turn_settler_build_n = 0; // Settlers in city queues counted this city pass
    u16 m_last_turn_settler_build_n = 0; // Prior this-turn settler builds; carried before reset
    u16 m_defensive_unit_count = 0; // Defensive units counted during last unit pass (DefensiveUnitTurnHandler::handle)
    
    // The counters below are copied over after the city turn loop; i.e., the city loop will know last turns city counts
    u32 m_last_turn_population_count = 0; // Population counted during last city pass (CityTurnHandler::handle)
    u16 m_last_turn_city_count = 0; // Cities counted during last city pass (CityTurnHandler::handle)

    // The counters below are incremented during the city turn loop, and copied to the last turn counters after that
    u32 m_this_turn_population_count = 0; // Population counted during this turn (CityTurnHandler::handle)
    u16 m_this_turn_city_count = 0; // Cities counted during this turn (CityTurnHandler::handle)

    // AI procedure toggles
    u8 m_worker_tile_opt_scan = 0; // Worker tile optimization toggle; 0 off, 1 scan best
    u8 m_worker_tile_opt_reassign = 0; // Worker tile optimization toggle; 0 off, 1 reassign
    u8 m_tech_just_researched = 0; // 1 when a tech completed this turn; arms city worker-disk flags
    u8 m_lucky = 0; // Nonzero if seat was marked lucky at setup
    u8 m_at_war = 0; // Sticky: set when this seat starts a war; blocks another declare
    AiUnits m_ai_units = AiUnits::AI_UNITS_DEFAULT; // Unit production policy; Default for all seats for now
    u8 m_ai_units_tog = 0; // Aggressive army role counter; %3 -> def/atk/arty
    u16 m_muster_city = U16_KEY_NULL; // Shared muster city index; capital for now
    u16 m_only_lucky_seats_left = 0; // Nonzero: adj sector fronts exhausted; park conquest (phase-2 later)
    ArmyRoleCount m_army_roles; // Built+building defend/attack/barrage counts for production balance
    ResourceLedger m_res_ledger; // Per-seat resource stockpile; length matches resource catalog
};

//================================================================================================================================
//=> - GameState -
//================================================================================================================================
//
//  Owns all mutable data for one match: map, players, improvements, units, and overlays. 
//  Built or restored by GameSetup (new game or load file).
//  Advanced each turn by GameLoop; AI and sim systems read from here.
//
//================================================================================================================================

class GameState {
public:
    void clear (); // Release map, players, overlays; reset counters
    bool city_net_on_found (u16 city_idx); // Extend city hop links after a city is placed

    // Transitional: stacks/unstack not fully wired; see UnitMovementMng
    bool spawn (u16 x, u16 y, u16 player_idx, const u16* typ_idxs, u16 typ_n);

    u32 m_current_turn = 0; // Turn counter; incremented by GameLoop::step
    u32 m_turn_limit = 1000; // External driver stops calling step when m_current_turn reaches this
    u16 m_player_n = 0; // Seat count in m_player_states; size of m_player_states array
    u16 m_players_remaining = 0; // Seats not eliminated
    PlayerState* m_player_states = nullptr; // Array of length m_player_n
    bool m_age_of_exploration = true; // If true, fog/explore rules apply; else, all see all 
    const RuntimeStatics* m_statics = nullptr; // Process-wide static data; not owned by GameState
    CivRelations m_civ_relations; // Per-seat relation rows (keys = seat indices)
    CombatMods m_combat_mods; // Role-vs-role combat pct table; CITY_DEFENSE on defender only
    u16* m_wonder_city = nullptr; // Built world wonder city index per catalog row; U16_KEY_NULL if none
    u16 m_wonder_count = 0; // Length of m_wonder_city
    u16 m_small_wonder_count = 0; // Length of each player's m_small_wonder_city
    UnitAddVector m_units; // Unit pool; tile stacks linked via UnitAddStruct::m_next_unit
    CityArray m_cities; // City pool; map tiles link via m_add_idx when m_add_typ is city
    GameArraySimple m_map; // World grid; terrain, rivers, tile handles
    SectorNetwork m_sector_net; // Land/water sector lattice for general pathing
    SectorNetworkRouter m_sector_rt; // Hop router over m_sector_net land links
    CityNetwork m_city_net; // Virtual hop links between cities for road routing
    GenAiHelpers m_ai_help; // Pre-computed city / pass / fort intents and settle order

    // Adds on map, owned by tile owner via GameTileSimple::m_civ_owner
    FortAddVector m_adds_fort; 
    MineAddVector m_adds_mine; 
    MonasteryAddVector m_adds_monastery; 
    OutpostAddVector m_adds_outpost; 
    PlantationAddVector m_adds_plantation;
    ShipyardAddVector m_adds_shipyard;
    TradePostAddVector m_adds_trade_post; 

    // Cached values for quick access
    u16 m_land_settler_type_idx = U16_KEY_NULL; // Settler type index
    u16 m_land_worker_type_idx = U16_KEY_NULL; // Worker type index
    u16 m_land_scout_type_idx = U16_KEY_NULL; // Scout type index
    u16 m_land_defense_type_idx = U16_KEY_NULL; // Defense type index
    u16 m_land_attack_type_idx = U16_KEY_NULL; // Attack type index
    u16 m_land_mobile_type_idx = U16_KEY_NULL; // Mobile type index
    u16 m_land_artillery_type_idx = U16_KEY_NULL; // Artillery type index
    u16 m_land_paradrop_type_idx = U16_KEY_NULL; // Paradrop type index
    u8 m_path_worker = 1; // 1 workers step to job tiles; 0 apply remotely
};

#endif // GAME_STATE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
