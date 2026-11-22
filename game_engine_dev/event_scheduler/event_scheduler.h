//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef EVENT_SCHEDULER_H
#define EVENT_SCHEDULER_H

#include "event.h"

class GameArraySimple;
class GameState;
class PlayerState;

//================================================================================================================================
//=> - EventScheduler -
//================================================================================================================================
//
//  Paged event bank + 100-slot circular day wheel (head/tail u32 lists). m_now is the current turn
//  bucket; schedule(0) appends to that FIFO and may run in the same tick(). Handlers see a const
//  Event; recycle follows return. Static GameState accessors for map / seats. Optional per-event
//  profiler hook around each dispatch.
//
//================================================================================================================================

class EventScheduler {
public:
    static const u16 HORIZON = 100;
    static const u16 FN_CAP = 256;
    static const u16 PAGE_N = 256;
    static const u16 PAGE_SZ = 256;

    typedef void (*ProfHook)(u16 fn, u8 enter);

    static bool begin (GameState* state);
    static void end ();
    static bool ready ();

    static bool reg_fn (u16 id, EventFn fn);
    static EventFn fn_at (u16 id);

    static u32 schedule (u16 delay, u16 fn, u16 a, u64 meta);
    static void tick ();

    static GameState* state ();
    static GameArraySimple& map ();
    static PlayerState* seat (u16 i);
    static u16 seat_n ();

    static void set_prof (ProfHook hook);
    static u32 live_n ();
    static u32 free_n ();
    static u16 now ();

private:
    EventScheduler () = delete;

    static Event* at (u32 idx);
    static u32 claim ();
    static void recycle (u32 idx);
    static void clr_wheel ();

    static GameState* m_state; // Bound match; null until begin
    static Event* m_pages[PAGE_N]; // Event pages; 256 events each
    static u32 m_free; // Free-list head
    static u32 m_hi; // Next never-used event index
    static u16 m_page_n; // Allocated page count
    static u32 m_live; // Outstanding scheduled events
    static u32 m_heads[HORIZON]; // Day-slot FIFO heads
    static u32 m_tails[HORIZON]; // Day-slot FIFO tails
    static u16 m_now; // Current day-slot index
    static EventFn m_fns[FN_CAP]; // Function table
    static ProfHook m_prof; // Optional enter/leave hook; null if none
    static u8 m_on; // 1 after begin, 0 after end
};

#endif // EVENT_SCHEDULER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
