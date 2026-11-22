//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef ARMY_TURN_HANDLER_H
#define ARMY_TURN_HANDLER_H

#include "army_group_state.h"
#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - ArmyTurnHandler -
//================================================================================================================================
//
//  Single-army self-driver: handle walks, assaults (claims on Ok), rejoins, and heals one target cycle.
//  Step helpers are private; ArmyTurnTestHlp (test drivers only) is friended for step-level tests.
//  Multi-army ownership lives in ArmyGroupManager; campaign/target pick stays in WarTurnHandler.
//
//================================================================================================================================

class ArmyTurnTestHlp;

class ArmyTurnHandler {
public:
    ArmyTurnHandler () = delete;

    static ArmyTurnRslt handle (GameState& s, u16 seat, u16 enemy, ArmyGroupState& army);

private:
    friend class ArmyTurnTestHlp;

    static bool walk (GameState& s, ArmyGroupState& army);
    static WarAssault assault (GameState& s, u16 seat, ArmyGroupState& army, u16 city_x, u16 city_y);
    static bool rejoin_move (GameState& s, u16 seat, u16 enemy, ArmyGroupState& army);
    static bool rejoin_link (GameState& s, ArmyGroupState& army);
    static u16 rest_heal (GameState& s, ArmyGroupState& army);
    static bool can_fight (const GameState& s, const ArmyGroupState& army);
    static bool can_cont (const GameState& s, const ArmyGroupState& army);
    static void refill_grp (GameState& s, u16 head_idx);
    static void claim_city (GameState& s, u16 seat, u16 x, u16 y);
    static void rel_cap (GameState& s, ArmyGroupState& army);
    static u8 try_opp (GameState& s, u16 seat, ArmyGroupState& army, u16 cx, u16 cy);
};

#endif // ARMY_TURN_HANDLER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
