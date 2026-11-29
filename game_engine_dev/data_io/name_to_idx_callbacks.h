//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef NAME_TO_IDX_CBS_H
#define NAME_TO_IDX_CBS_H

#include "game_primitives.h"

//================================================================================================================================
//=> - NameToIdxCbs -
//================================================================================================================================

typedef struct NameToIdxCbs {
    u16 (*building_name_to_idx)(cstr);
    u16 (*toggle_city_name_to_idx)(cstr);
    u16 (*toggle_civ_name_to_idx)(cstr);
    u16 (*toggle_global_name_to_idx)(cstr);
    u16 (*city_job_name_to_idx)(cstr);
    u16 (*civ_name_to_idx)(cstr);
    u16 (*civ_trait_name_to_idx)(cstr);
    u16 (*effect_name_to_idx)(cstr);
    u16 (*government_name_to_idx)(cstr);
    u16 (*civic_type_name_to_idx)(cstr);
    u16 (*civic_name_to_idx)(cstr);
    u16 (*resource_name_to_idx)(cstr);
    u16 (*res_dist_name_to_idx)(cstr);
    u16 (*res_type_name_to_idx)(cstr);
    u16 (*small_wonder_name_to_idx)(cstr);
    u16 (*tech_era_name_to_idx)(cstr);
    u16 (*tech_age_name_to_idx)(cstr);
    u16 (*tech_name_to_idx)(cstr);
    u16 (*unit_name_to_idx)(cstr);
    u16 (*unit_action_name_to_idx)(cstr);
    u16 (*unit_role_name_to_idx)(cstr);
    u16 (*city_role_name_to_idx)(cstr);
    u16 (*unit_type_name_to_idx)(cstr);
    u16 (*unit_domain_name_to_idx)(cstr);
    u16 (*unit_level_name_to_idx)(cstr);
    u16 (*wonder_name_to_idx)(cstr);
    u16 (*map_overlay_name_to_idx)(cstr);
    u16 (*map_attribute_name_to_idx)(cstr);
    u16 (*map_terrain_name_to_idx)(cstr);
    u16 (*map_climate_name_to_idx)(cstr);
    u16 (*worker_job_target_name_to_idx)(cstr);
    u16 (*worker_job_type_name_to_idx)(cstr);
    u16 (*worker_job_name_to_idx)(cstr);
    u16 (*worker_job_imp_name_to_idx)(cstr);
    u16 (*tile_yield_type_name_to_idx)(cstr);
    u16 (*improvement_yield_name_to_idx)(cstr);
} NameToIdxCbs;

#endif // NAME_TO_IDX_CBS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
