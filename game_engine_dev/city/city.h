//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_H
#define CITY_H

#include "game_primitives.h"

class BitArrayCL;
class GeneralBitBank;
class GameState;
class RuntimeStatics;
class UnitAddVector;
struct UnitAddStruct;
struct PlayerState;

//================================================================================================================================
//=> - City class -
//================================================================================================================================
//
//  Per-city runtime state: growth/production buckets and build queue. Flag/resource/building bits live in CityArray banks.
//  Location and owner are set via init when a dormant page slot is activated; constructor only zeroes production fields.
//
//================================================================================================================================

typedef struct MiscCityData {
    u64 m_city_defense_deduction : 16; // Barrage softens city defense boost; subtracted in combat
    u64 m_tile_imp_count : 8; // Worker mk2: outstanding jobs on worked disk (saturates; may lag tech)
    u64 m_free_land_unit_support : 7;
    u64 m_free_naval_unit_support : 7;
    u64 m_city_has_worker : 1; // 1 = city has queued/built a worker; 0 = not yet
    u64 m_target_unit_size : 6; // The size of the unit formation that the city is targeting
    u64 m_unit_is_being_extended : 1; // True if the unit is being extended
    u64 m_new_muster_flood : 1; // 1 = seat muster flood since last reach verify
    u64 m_in_muster_reach : 1; // 1 = city walks to seat muster city on shared board
    u64 m_barraged : 1; // 1 = barraged this turn; restore_defense skips once then clears
    u64 m_needs_small_wonders : 1; // 1 = planned small wonder(s) still unbuilt for this city
    u64 m_unused : 14;
} MiscCityData;

class alignas(8) City {
public:
    City ();
    ~City ();

    friend class GameIo;

    static void bind_statics (const RuntimeStatics& st);
    static void clear_assess_scratch ();
    static void bind_banks (GeneralBitBank* flags, GeneralBitBank* resources, GeneralBitBank* buildings);
    static void bind_units (UnitAddVector* units);
    static void bind_wonder_cities (u16* wonder_city);
    static void bind_player_states (PlayerState* states, u16 player_n);

    void init (u16 owner, u16 x, u16 y);

    BitArrayCL* get_buildable_buildings (u16 city_idx, BitArrayCL* techs, BitArrayCL* civ) const;
    BitArrayCL* get_buildable_wonders (u16 city_idx, BitArrayCL* techs, BitArrayCL* civ) const;
    BitArrayCL* get_buildable_small_wonders (u16 city_idx, BitArrayCL* techs, BitArrayCL* civ) const;
    BitArrayCL* get_trainable_units (u16 city_idx, BitArrayCL* techs, BitArrayCL* civ) const;
    u16 best_unit_of_type (u16 city_idx, BitArrayCL* techs, BitArrayCL* civ, u16 type_idx) const;

    void build_building (u16 building_idx);
    void build_wonder (u16 wonder_idx);
    void build_small_wonder (u16 small_wonder_idx);
    void build_unit (u16 unit_idx);
    void extend_unit (UnitAddStruct* unit);
    bool try_city_def_up (u16 city_idx);
    void accumulate_commerce ();

    i16 add_food (u16 city_idx, u16 amount, i16 net_sanitation);
    bool add_production (u16 city_idx, u16 amount);
    void add_commerce (u16 city_idx, u16 amount);
    void add_culture (u16 city_idx, u16 amount);
    u16 add_training (u16 city_idx, u16 amount);

    i16 get_city_net_sanitation (u16 sanitation_boost) const;
    u16 get_city_sanitation_boost (u16 city_idx) const;
    u16 get_current_food_store () const;
    u16 get_current_production_store () const;
    u16 get_current_culture () const;
    void set_culture (u16 culture);

    u16 get_current_population () const;
    void set_population (u16 pop);
    u16 get_owner () const;
    void set_owner (u16 owner);
    u16 get_x () const;
    u16 get_y () const;
    bool is_frontier () const;
    void city_no_longer_frontier ();

    bool city_has_worker () const;
    bool new_muster_flood () const;
    void set_new_muster_flood (bool v);
    bool in_muster_reach () const;
    void set_in_muster_reach (bool v);
    static void refresh_city_worker_flags (GameState& state, u16 player);
    u8 get_tile_imp_count () const;
    void set_tile_imp_count (u8 n);
    void add_tile_imp_count (i16 d);

    void refresh_unit_support (u16 city_idx);
    u16 calc_city_land_unit_support (u16 city_idx) const;
    u16 calc_city_naval_unit_support (u16 city_idx) const;
    void count_unit_build_support (PlayerState* ps);
    void refund_land_unit_upkeep (const UnitAddStruct& unit, PlayerState* ps);
    void refund_naval_unit_upkeep (const UnitAddStruct& unit, PlayerState* ps);
    u16 get_free_land_unit_support () const;
    u16 get_free_naval_unit_support () const;
    u16 get_defense_deduction () const;
    void set_defense_deduction (u16 v);
    void set_barraged (u8 v);
    void restore_defense ();
    bool needs_small_wonders () const;
    void set_needs_small_wonders (bool v);

    bool finish_if_ready (u16 city_idx);
    bool has_building (u16 city_idx, u16 building_idx) const;
    bool need_prod_pick () const;

    // Network management, for unit routing and AI road building
    void set_conn_city (u16 city_idx, u8 dir);
    u16 get_conn_city (u8 dir) const;
    bool is_conn_city_locked (u8 dir) const;
    bool is_conn_city_built (u8 dir) const;
    void conn_city_is_locked (u8 dir);
    void conn_city_is_built (u8 dir);

private:
    u16 m_owner; // Owning seat index; U16_KEY_NULL until init
    u16 m_x; // Map column; U16_KEY_NULL until init
    u16 m_y; // Map row; U16_KEY_NULL until init
    u16 m_bld_idx; // Active catalog index; U16_KEY_NULL if queue empty
    
    u16 m_pop_count; // City population
    u16 m_build_cost; // Current build cost; saved to avoid constant lookups
    u16 m_accumulated_production; // Production bucket toward current build
    u16 m_culture; // Culture score for this city; determines the city's borders
    
    u16 m_conn_city_nw; // Connection city to the north-west; U16_KEY_NULL if none
    u16 m_conn_city_ne; // Connection city to the north-east; U16_KEY_NULL if none
    u16 m_conn_city_sw; // Connection city to the south-west; U16_KEY_NULL if none
    u16 m_conn_city_se; // Connection city to the south-east; U16_KEY_NULL if none

    i8 m_accumulated_food; // Food bucket toward growth
    u8 m_build_type; // Active build category 
    u8 m_is_frontier_city; // Helper for AI settler sensing; true if city is near unclaimed territory
    u8 m_road_conn; // Four 2-bit fields (NE,NW,SE,SW): bit0 locked, bit1 built

    MiscCityData m_misc;
};

#endif // CITY_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
