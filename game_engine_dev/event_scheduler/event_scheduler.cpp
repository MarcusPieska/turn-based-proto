//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "event_scheduler.h"

#include "assert_log.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

GameState* EventScheduler::m_state = nullptr;
Event* EventScheduler::m_pages[EventScheduler::PAGE_N] = {};
u32 EventScheduler::m_free = U32_KEY_NULL;
u32 EventScheduler::m_hi = 0;
u16 EventScheduler::m_page_n = 0;
u32 EventScheduler::m_live = 0;
u32 EventScheduler::m_heads[EventScheduler::HORIZON] = {};
u32 EventScheduler::m_tails[EventScheduler::HORIZON] = {};
u16 EventScheduler::m_now = 0;
EventFn EventScheduler::m_fns[EventScheduler::FN_CAP] = {};
EventScheduler::ProfHook EventScheduler::m_prof = nullptr;
u8 EventScheduler::m_on = 0;

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

void EventScheduler::clr_wheel () {
    for (u16 i = 0; i < HORIZON; ++i) {
        m_heads[i] = U32_KEY_NULL;
        m_tails[i] = U32_KEY_NULL;
    }
    m_now = 0;
}

Event* EventScheduler::at (u32 idx) {
    if (idx == U32_KEY_NULL) {
        return nullptr;
    }
    const u32 page = idx >> 8;
    const u32 slot = idx & 0xFFu;
    if (page >= PAGE_N || m_pages[page] == nullptr || slot >= PAGE_SZ) {
        return nullptr;
    }
    return &m_pages[page][slot];
}

u32 EventScheduler::claim () {
    if (m_free != U32_KEY_NULL) {
        const u32 idx = m_free;
        Event* e = at(idx);
        GAME_EXPECT(e != nullptr, "EventScheduler::claim free corrupt");
        m_free = e->m_next;
        e->m_next = U32_KEY_NULL;
        e->m_fn = U16_KEY_NULL;
        e->m_a = U16_KEY_NULL;
        e->m_meta.m_u64 = 0;
        m_live = m_live + 1u;
        return idx;
    }
    if (m_hi == U32_KEY_NULL) {
        return U32_KEY_NULL;
    }
    const u32 idx = m_hi;
    const u32 page = idx >> 8;
    const u32 slot = idx & 0xFFu;
    if (page >= PAGE_N) {
        return U32_KEY_NULL;
    }
    if (m_pages[page] == nullptr) {
        m_pages[page] = new Event[PAGE_SZ]();
        m_page_n = static_cast<u16>(m_page_n + 1u);
    }
    Event& e = m_pages[page][slot];
    e.m_next = U32_KEY_NULL;
    e.m_fn = U16_KEY_NULL;
    e.m_a = U16_KEY_NULL;
    e.m_meta.m_u64 = 0;
    m_hi = m_hi + 1u;
    m_live = m_live + 1u;
    return idx;
}

void EventScheduler::recycle (u32 idx) {
    Event* e = at(idx);
    if (e == nullptr) {
        return;
    }
    e->m_fn = U16_KEY_NULL;
    e->m_a = U16_KEY_NULL;
    e->m_meta.m_u64 = 0;
    e->m_next = m_free;
    m_free = idx;
    if (m_live > 0u) {
        m_live = m_live - 1u;
    }
}

//================================================================================================================================
//=> - EventScheduler -
//================================================================================================================================

bool EventScheduler::begin (GameState* state) {
    end();
    m_state = state;
    m_free = U32_KEY_NULL;
    m_hi = 0;
    m_live = 0;
    m_on = 1u;
    clr_wheel();
    return true;
}

void EventScheduler::end () {
    for (u16 i = 0; i < PAGE_N; ++i) {
        delete[] m_pages[i];
        m_pages[i] = nullptr;
    }
    m_page_n = 0;
    m_free = U32_KEY_NULL;
    m_hi = 0;
    m_live = 0;
    clr_wheel();
    for (u16 i = 0; i < FN_CAP; ++i) {
        m_fns[i] = nullptr;
    }
    m_prof = nullptr;
    m_state = nullptr;
    m_on = 0u;
}

bool EventScheduler::ready () {
    return m_on != 0u;
}

bool EventScheduler::reg_fn (u16 id, EventFn fn) {
    if (id >= FN_CAP || fn == nullptr) {
        return false;
    }
    m_fns[id] = fn;
    return true;
}

EventFn EventScheduler::fn_at (u16 id) {
    if (id >= FN_CAP) {
        return nullptr;
    }
    return m_fns[id];
}

u32 EventScheduler::schedule (u16 delay, u16 fn, u16 a, u64 meta) {
    if (delay >= HORIZON || fn >= FN_CAP || m_fns[fn] == nullptr) {
        return U32_KEY_NULL;
    }
    const u32 idx = claim();
    if (idx == U32_KEY_NULL) {
        return U32_KEY_NULL;
    }
    Event* e = at(idx);
    e->m_next = U32_KEY_NULL;
    e->m_fn = fn;
    e->m_a = a;
    e->m_meta.m_u64 = meta;
    const u16 slot = static_cast<u16>((m_now + delay) % HORIZON);
    if (m_heads[slot] == U32_KEY_NULL) {
        m_heads[slot] = idx;
        m_tails[slot] = idx;
    } else {
        Event* t = at(m_tails[slot]);
        GAME_EXPECT(t != nullptr, "EventScheduler::schedule tail corrupt");
        t->m_next = idx;
        m_tails[slot] = idx;
    }
    return idx;
}

void EventScheduler::tick () {
    while (m_heads[m_now] != U32_KEY_NULL) {
        const u32 idx = m_heads[m_now];
        Event* e = at(idx);
        GAME_EXPECT(e != nullptr, "EventScheduler::tick head corrupt");
        m_heads[m_now] = e->m_next;
        if (m_heads[m_now] == U32_KEY_NULL) {
            m_tails[m_now] = U32_KEY_NULL;
        }
        e->m_next = U32_KEY_NULL;
        const u16 fn = e->m_fn;
        EventFn fp = (fn < FN_CAP) ? m_fns[fn] : nullptr;
        GAME_EXPECT(fp != nullptr, "EventScheduler::tick null fn");
        if (m_prof != nullptr) {
            m_prof(fn, 1u);
        }
        fp(*e);
        if (m_prof != nullptr) {
            m_prof(fn, 0u);
        }
        recycle(idx);
    }
    m_now = static_cast<u16>((m_now + 1u) % HORIZON);
}

GameState* EventScheduler::state () {
    return m_state;
}

void EventScheduler::set_prof (ProfHook hook) {
    m_prof = hook;
}

u32 EventScheduler::live_n () {
    return m_live;
}

u32 EventScheduler::free_n () {
    u32 n = 0;
    u32 i = m_free;
    while (i != U32_KEY_NULL) {
        n = n + 1u;
        Event* e = at(i);
        if (e == nullptr) {
            break;
        }
        i = e->m_next;
    }
    return n;
}

u16 EventScheduler::now () {
    return m_now;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
