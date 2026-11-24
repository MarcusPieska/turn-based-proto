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
//  Three coupled paged arrays per slot: next_index (u32), function_index (u16), meta_data (Event).
//  100-slot circular day wheel (head/tail u32 lists). m_now is the current turn bucket;
//  schedule(0) appends to that FIFO and may run in the same tick(). Handlers see a const Event
//  meta payload only; recycle follows return. provision parks a slot off-wheel for u32 index-links;
//  arm puts it on the wheel; drop recycles a parked slot. Optional profiler hook around dispatch.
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

    static u32 schedule (u16 delay, u16 fn, const Event& meta);
    static u32 provision (u16 fn, const Event& meta);
    static bool arm (u32 idx, u16 delay);
    static void drop (u32 idx);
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

    static Event* meta_at (u32 idx);
    static u32* next_at (u32 idx);
    static u16* fn_idx_at (u32 idx);
    static bool grow (u32 page);
    static u32 claim ();
    static void recycle (u32 idx);
    static void clr_wheel ();
    static void clr_slot (u32 idx);

    static GameState* m_state; // Bound match; null until begin
    static u32* m_next[PAGE_N]; // next_index pages; wheel / free list
    static u16* m_fn_idx[PAGE_N]; // function_index pages; U16_KEY_NULL if unset
    static Event* m_meta[PAGE_N]; // meta_data pages; Event union each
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
