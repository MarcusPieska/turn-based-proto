//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>

#include "event_scheduler.h"

//================================================================================================================================
//=> - Globals -
//================================================================================================================================

static int g_fail = 0;
static int g_pass = 0;
static u32 g_order[16];
static u16 g_order_n = 0;
static u32 g_prof_enter = 0;
static u32 g_prof_leave = 0;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void note (bool ok, cstr msg) {
    if (ok) {
        g_pass = g_pass + 1;
        std::printf("PASS %s\n", msg);
    } else {
        g_fail = g_fail + 1;
        std::printf("FAIL %s\n", msg);
    }
}

static Event smoke (u16 a, u64 tag) {
    Event ev{};
    ev.m_smoke.m_a = a;
    ev.m_smoke.m_tag = tag;
    return ev;
}

static void on_mark (const Event& ev) {
    if (g_order_n < 16) {
        g_order[g_order_n] = static_cast<u32>(ev.m_smoke.m_tag);
        g_order_n = static_cast<u16>(g_order_n + 1u);
    }
}

static void on_chain (const Event& ev) {
    on_mark(ev);
    if (ev.m_smoke.m_a != 0u) {
        EventScheduler::schedule(0, 1, smoke(0, 99ull));
    }
}

static void on_delay (const Event& ev) {
    on_mark(ev);
}

static void prof_hook (u16 fn, u8 enter) {
    (void)fn;
    if (enter != 0u) {
        g_prof_enter = g_prof_enter + 1u;
    } else {
        g_prof_leave = g_prof_leave + 1u;
    }
}

//================================================================================================================================
//=> - Tests -
//================================================================================================================================

static void test_sizeof_event () {
    note(sizeof(Event) == 16u, "Event is 16 bytes");
}

static void test_same_turn_fifo () {
    g_order_n = 0;
    note(EventScheduler::begin(nullptr), "begin for fifo");
    note(EventScheduler::reg_fn(1, on_mark), "reg on_mark");
    note(EventScheduler::schedule(0, 1, smoke(0, 1ull)) != U32_KEY_NULL, "sched A");
    note(EventScheduler::schedule(0, 1, smoke(0, 2ull)) != U32_KEY_NULL, "sched B");
    note(EventScheduler::schedule(0, 1, smoke(0, 3ull)) != U32_KEY_NULL, "sched C");
    note(EventScheduler::live_n() == 3u, "live 3 before tick");
    EventScheduler::tick();
    note(g_order_n == 3u, "ran 3");
    note(g_order_n >= 3u && g_order[0] == 1u && g_order[1] == 2u && g_order[2] == 3u, "fifo order 1,2,3");
    note(EventScheduler::live_n() == 0u, "live 0 after tick");
    note(EventScheduler::free_n() == 3u, "free 3 after tick");
    note(EventScheduler::now() == 1u, "now advanced to 1");
    EventScheduler::end();
}

static void test_same_turn_chain () {
    g_order_n = 0;
    note(EventScheduler::begin(nullptr), "begin for chain");
    note(EventScheduler::reg_fn(1, on_chain), "reg on_chain");
    note(EventScheduler::schedule(0, 1, smoke(1, 7ull)) != U32_KEY_NULL, "sched chain seed");
    EventScheduler::tick();
    note(g_order_n == 2u && g_order[0] == 7u && g_order[1] == 99u, "chain ran seed then child");
    EventScheduler::end();
}

static void test_delay () {
    g_order_n = 0;
    note(EventScheduler::begin(nullptr), "begin for delay");
    note(EventScheduler::reg_fn(2, on_delay), "reg on_delay");
    note(EventScheduler::schedule(2, 2, smoke(0, 42ull)) != U32_KEY_NULL, "sched delay 2");
    EventScheduler::tick();
    note(g_order_n == 0u, "delay not yet");
    EventScheduler::tick();
    note(g_order_n == 0u, "delay still not");
    EventScheduler::tick();
    note(g_order_n == 1u && g_order[0] == 42u, "delay fired on third tick");
    EventScheduler::end();
}

static void test_recycle_and_prof () {
    g_order_n = 0;
    g_prof_enter = 0;
    g_prof_leave = 0;
    note(EventScheduler::begin(nullptr), "begin for recycle");
    EventScheduler::set_prof(prof_hook);
    note(EventScheduler::reg_fn(1, on_mark), "reg on_mark recycle");
    note(EventScheduler::schedule(0, 1, smoke(0, 5ull)) != U32_KEY_NULL, "sched recycle 1");
    EventScheduler::tick();
    note(g_prof_enter == 1u && g_prof_leave == 1u, "prof enter/leave once");
    note(EventScheduler::schedule(0, 1, smoke(0, 6ull)) != U32_KEY_NULL, "sched recycle 2");
    note(EventScheduler::live_n() == 1u, "live 1 reused");
    note(EventScheduler::free_n() == 0u, "free empty after reuse");
    EventScheduler::tick();
    note(g_order_n == 2u && g_order[1] == 6u, "recycled event ran");
    note(EventScheduler::state() == nullptr, "state null in smoke");
    EventScheduler::end();
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main () {
    test_sizeof_event();
    test_same_turn_fifo();
    test_same_turn_chain();
    test_delay();
    test_recycle_and_prof();
    std::printf("event_scheduler_tester pass=%d fail=%d\n", g_pass, g_fail);
    return (g_fail == 0) ? 0 : 1;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
