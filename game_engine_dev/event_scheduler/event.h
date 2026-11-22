//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef EVENT_H
#define EVENT_H

#include "game_primitives.h"

//================================================================================================================================
//=> - Event -
//================================================================================================================================
//
//  Fixed 16-byte scheduler node. m_next links the same-turn FIFO (or the free list when recycled).
//  m_fn indexes EventScheduler's static function table. m_a + m_meta are handler-private payload;
//  m_a often holds a side-bank index for larger event state.
//
//================================================================================================================================

struct Event { 
    u32 m_next; // Next event on day list / free list; U32_KEY_NULL if none
    u16 m_fn; // Function table index; U16_KEY_NULL if unset
    u16 m_a; // Small meta / side-bank key
    union {
        u64 m_u64;
        struct {
            u32 m_lo;
            u32 m_hi;
        } m_u32x2;
        struct {
            u16 m_w0;
            u16 m_w1;
            u16 m_w2;
            u16 m_w3;
        } m_u16x4;
    } m_meta; // Handler-interpreted payload
};

typedef void (*EventFn)(const Event& ev);

static_assert(sizeof(Event) == 16, "Event must be 16 bytes");

#endif // EVENT_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
