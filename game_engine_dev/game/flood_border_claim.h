//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef FLOOD_BORDER_CLAIM_H
#define FLOOD_BORDER_CLAIM_H

#include "circular_tile_areas.h"
#include "game_primitives.h"

class GameArraySimple;

//================================================================================================================================
//=> - FloodBorderClaim -
//================================================================================================================================
//
//  Drop-in claim API matching CityBorder (bind_map / claim_disc / claim_expand / culture helpers).
//  Flood fills CircularTileAreas with 2/3 open step costs (4/6 on blockers); budget matches empty discs.
//  Blockers may be entered and traversed, but flood cannot exit a blocker onto non-blocking land.
//
//================================================================================================================================

class FloodBorderClaim {
public:
    static void bind_map (GameArraySimple* map);
    static GameArraySimple* map () { return m_map; }
    static CircArea get (u16 radius);
    static bool will_expand (u16 old_culture, u16 new_culture);
    static u16 radius_for (u16 culture);
    static void claim_expand (u16 cx, u16 cy, u16 old_culture, u16 new_culture, u8 owner);
    static void claim_disc (u16 cx, u16 cy, u16 radius, u8 owner);

private:
    static GameArraySimple* m_map; // Active match tile grid; null until bind_map
};

#endif // FLOOD_BORDER_CLAIM_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
