//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef EVENT_H
#define EVENT_H

#include "game_primitives.h"

//================================================================================================================================
//=> - Per-event payload layouts (defined in each event header) -
//================================================================================================================================

#include "ev_smoke.h"
#include "settler_events.h"
#include "worker_events.h"
#include "events_war_mng/group_mp_refill.h"
#include "events_war_mng/resolve_path_stall.h"
#include "events_war_mng/circum_path_stall.h"
#include "events_war_mng/path_walk_ev.h"
#include "events_war_mng/path_to_muster.h"
#include "events_war_mng/capital_to_front.h"
#include "events_war_mng/fight_events.h"

//================================================================================================================================
//=> - Event -
//================================================================================================================================
//
//  Meta-data slot: 16-byte union of per-fn Ev_* structs. Scheduler stores these in the meta array;
//  next_index and function_index are parallel arrays, not part of this payload.
//
//================================================================================================================================

struct Event {
    union {
        EvSmoke m_smoke; // event_scheduler_tester
        EvSettler m_settler; // SettlerEvents
        EvWorker m_worker; // WorkerEvents
        EvGroupMpRefill m_mp_refill; // GroupMpRefill
        EvResolvePathStall m_path_stall; // ResolvePathStall
        EvCircumPathStall m_circum; // CircumPathStall
        EvPathWalk m_path_walk; // PathWalkEv
        EvPathToMuster m_path_muster; // PathToMuster
        EvDepartFront m_depart_front; // DepartFront
        EvPathToFront m_path_front; // PathToFront
        EvMergeFront m_merge_front; // MergeFront
        EvPickSector m_pick_sector; // PickSector
        EvPickCity m_pick_city; // PickCity
        EvDeclareWar m_declare_war; // DeclareWar
        EvAssessSiege m_assess_siege; // AssessSiege
        EvMarchArmy m_march_army; // MarchArmy
        EvAssaultCity m_assault_city; // AssaultCity
        EvReJoinCityOccupation m_rejoin_occ; // ReJoinCityOccupation
    };
};

typedef void (*EventFn)(const Event& ev);

static_assert(sizeof(Event) == 16, "Event must be 16 bytes");

#endif // EVENT_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
