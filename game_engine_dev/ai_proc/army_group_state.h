//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef ARMY_GROUP_STATE_H
#define ARMY_GROUP_STATE_H

#include "game_primitives.h"

class SectorPathGradients; 

//================================================================================================================================
//=> - WarAssault -
//================================================================================================================================
//
//  Result of assault: Ok captured; Stall barrage still damaging or melee MP spent with fight left; Fail hard stop.
//
//================================================================================================================================

enum class WarAssault : u8 {
    Ok = 0,
    Stall = 1,
    Fail = 2
};

//================================================================================================================================
//=> - ArmyPhase / ArmyTurnRslt -
//================================================================================================================================
//
//  Self-drive state for one army vs its current target. handle advances one phase step per call.
//  Busy still working; NeedTarget captured/rejoined/healed and ready for a new city; Stop hard end.
//
//================================================================================================================================

enum class ArmyPhase : u8 {
    Idle = 0,
    March = 1,
    Assault = 2,
    Rejoin = 3,
    Park = 4,
    Rally = 5
};

enum class ArmyTurnRslt : u8 {
    Busy = 0,
    NeedTarget = 1,
    Stop = 2
};

//================================================================================================================================
//=> - ArmyGroupState -
//================================================================================================================================
//
//  Single fighting group slot: head/split, target, path lease, phase, and last assault outputs.
//  Owned only by ArmyGroupManager (no parallel copies). ArmyTurnHandler mutates one slot in place.
//
//================================================================================================================================

struct ArmyGroupState {
    u16 m_hd; // Group head UnitAddKey raw; U16_KEY_NULL if empty
    u16 m_split; // Remainder outside city after split; U16_KEY_NULL if none
    u16 m_tx; // Active target city x
    u16 m_ty; // Active target city y
    u16 m_idx; // Slot index for logs
    u16 m_path_i; // Index into m_paths
    u16 m_front; // BorderFront index; U16_KEY_NULL if unbound
    SectorPathGradients* m_paths; // Non-owning path bank; null if unset
    ArmyPhase m_phase; // Self-drive phase for handle
    bool m_stall; // True when last assault returned Stall
    u32 m_br_tot; // Last barrage pass total HP removed
    u32 m_br_last; // Last barrage pass final-shot HP removed
    WarAssault m_assault; // Last assault result

    void clr_slot (u16 idx) {
        m_hd = U16_KEY_NULL;
        m_split = U16_KEY_NULL;
        m_tx = 0u;
        m_ty = 0u;
        m_idx = idx;
        m_path_i = U16_KEY_NULL;
        m_front = U16_KEY_NULL;
        m_paths = nullptr;
        m_phase = ArmyPhase::Idle;
        m_stall = false;
        m_br_tot = 0u;
        m_br_last = 0u;
        m_assault = WarAssault::Fail;
    }
};

using WarArmy = ArmyGroupState;

#endif // ARMY_GROUP_STATE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
