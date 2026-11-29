//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef TRAIT_AFF_SCORE_H
#define TRAIT_AFF_SCORE_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

struct TraitAffinityRowStruct;

//================================================================================================================================
//=> - Trait affinity token scores -
//================================================================================================================================
//
//  Data-only scoring from TraitAffinityRowStruct. weight(All) is flat. Each weight(Trait, Y) falls off
//  by half (floor) per ring step for at most two steps: Y, Y/2, Y/4, then 0. weight(Lucky) is not
//  included here; attributions sum it separately for lucky-seat ordering tables.
//
//================================================================================================================================

u16 trait_aff_falloff (u16 w, u16 dist);
u16 trait_aff_token_score (const TraitAffinityRowStruct& row, CivTrait owner);

#endif // TRAIT_AFF_SCORE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
