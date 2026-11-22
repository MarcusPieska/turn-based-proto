//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "event_scheduler.h"

#include "assert_log.h"
#include "game_array_simple.h"
#include "game_state.h"

//================================================================================================================================
//=> - EventScheduler world accessors -
//================================================================================================================================

GameArraySimple& EventScheduler::map () {
    GAME_EXPECT(m_state != nullptr, "EventScheduler::map null state");
    return m_state->m_map;
}

PlayerState* EventScheduler::seat (u16 i) {
    GAME_EXPECT(m_state != nullptr, "EventScheduler::seat null state");
    if (i >= m_state->m_player_n || m_state->m_player_states == nullptr) {
        return nullptr;
    }
    return &m_state->m_player_states[i];
}

u16 EventScheduler::seat_n () {
    if (m_state == nullptr) {
        return 0;
    }
    return m_state->m_player_n;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
