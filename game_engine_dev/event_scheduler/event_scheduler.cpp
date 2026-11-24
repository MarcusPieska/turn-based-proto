//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "event_scheduler.h"

#include "assert_log.h"

//================================================================================================================================
//=> - Statics -
//================================================================================================================================

GameState* EventScheduler::m_state = nullptr;
u32* EventScheduler::m_next[EventScheduler::PAGE_N] = {};
u16* EventScheduler::m_fn_idx[EventScheduler::PAGE_N] = {};
Event* EventScheduler::m_meta[EventScheduler::PAGE_N] = {};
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

bool EventScheduler::grow (u32 page) {
    if (page >= PAGE_N) {
        return false;
    }
    if (m_next[page] != nullptr) {
        return true;
    }
    m_next[page] = new u32[PAGE_SZ]();
    m_fn_idx[page] = new u16[PAGE_SZ]();
    m_meta[page] = new Event[PAGE_SZ]();
    for (u16 i = 0; i < PAGE_SZ; ++i) {
        m_next[page][i] = U32_KEY_NULL;
        m_fn_idx[page][i] = U16_KEY_NULL;
        m_meta[page][i] = Event{};
    }
    m_page_n = static_cast<u16>(m_page_n + 1u);
    return true;
}

Event* EventScheduler::meta_at (u32 idx) {
    if (idx == U32_KEY_NULL) {
        return nullptr;
    }
    const u32 page = idx >> 8;
    const u32 slot = idx & 0xFFu;
    if (page >= PAGE_N || m_meta[page] == nullptr || slot >= PAGE_SZ) {
        return nullptr;
    }
    return &m_meta[page][slot];
}

u32* EventScheduler::next_at (u32 idx) {
    if (idx == U32_KEY_NULL) {
        return nullptr;
    }
    const u32 page = idx >> 8;
    const u32 slot = idx & 0xFFu;
    if (page >= PAGE_N || m_next[page] == nullptr || slot >= PAGE_SZ) {
        return nullptr;
    }
    return &m_next[page][slot];
}

u16* EventScheduler::fn_idx_at (u32 idx) {
    if (idx == U32_KEY_NULL) {
        return nullptr;
    }
    const u32 page = idx >> 8;
    const u32 slot = idx & 0xFFu;
    if (page >= PAGE_N || m_fn_idx[page] == nullptr || slot >= PAGE_SZ) {
        return nullptr;
    }
    return &m_fn_idx[page][slot];
}

void EventScheduler::clr_slot (u32 idx) {
    Event* e = meta_at(idx);
    u16* f = fn_idx_at(idx);
    if (e != nullptr) {
        *e = Event{};
    }
    if (f != nullptr) {
        *f = U16_KEY_NULL;
    }
}

u32 EventScheduler::claim () {
    if (m_free != U32_KEY_NULL) {
        const u32 idx = m_free;
        u32* nxt = next_at(idx);
        GAME_EXPECT(nxt != nullptr, "EventScheduler::claim free corrupt");
        m_free = *nxt;
        *nxt = U32_KEY_NULL;
        clr_slot(idx);
        m_live = m_live + 1u;
        return idx;
    }
    if (m_hi == U32_KEY_NULL) {
        return U32_KEY_NULL;
    }
    const u32 idx = m_hi;
    const u32 page = idx >> 8;
    if (!grow(page)) {
        return U32_KEY_NULL;
    }
    u32* nxt = next_at(idx);
    GAME_EXPECT(nxt != nullptr, "EventScheduler::claim grow corrupt");
    *nxt = U32_KEY_NULL;
    clr_slot(idx);
    m_hi = m_hi + 1u;
    m_live = m_live + 1u;
    return idx;
}

void EventScheduler::recycle (u32 idx) {
    u32* nxt = next_at(idx);
    if (nxt == nullptr) {
        return;
    }
    clr_slot(idx);
    *nxt = m_free;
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
        delete[] m_next[i];
        delete[] m_fn_idx[i];
        delete[] m_meta[i];
        m_next[i] = nullptr;
        m_fn_idx[i] = nullptr;
        m_meta[i] = nullptr;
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

u32 EventScheduler::schedule (u16 delay, u16 fn, const Event& meta) {
    const u32 idx = provision(fn, meta);
    if (idx == U32_KEY_NULL) {
        return U32_KEY_NULL;
    }
    if (!arm(idx, delay)) {
        drop(idx);
        return U32_KEY_NULL;
    }
    return idx;
}

u32 EventScheduler::provision (u16 fn, const Event& meta) {
    if (!ready() || fn >= FN_CAP || m_fns[fn] == nullptr) {
        return U32_KEY_NULL;
    }
    const u32 idx = claim();
    if (idx == U32_KEY_NULL) {
        return U32_KEY_NULL;
    }
    Event* e = meta_at(idx);
    u32* nxt = next_at(idx);
    u16* fidx = fn_idx_at(idx);
    GAME_EXPECT(e != nullptr && nxt != nullptr && fidx != nullptr, "EventScheduler::provision slot corrupt");
    *nxt = U32_KEY_NULL;
    *fidx = fn;
    *e = meta;
    return idx;
}

bool EventScheduler::arm (u32 idx, u16 delay) {
    if (!ready() || idx == U32_KEY_NULL || delay >= HORIZON) {
        return false;
    }
    u32* nxt = next_at(idx);
    u16* fidx = fn_idx_at(idx);
    if (nxt == nullptr || fidx == nullptr || *fidx == U16_KEY_NULL || m_fns[*fidx] == nullptr) {
        return false;
    }
    *nxt = U32_KEY_NULL;
    const u16 slot = static_cast<u16>((m_now + delay) % HORIZON);
    if (m_heads[slot] == U32_KEY_NULL) {
        m_heads[slot] = idx;
        m_tails[slot] = idx;
    } else {
        u32* t = next_at(m_tails[slot]);
        GAME_EXPECT(t != nullptr, "EventScheduler::arm tail corrupt");
        *t = idx;
        m_tails[slot] = idx;
    }
    return true;
}

void EventScheduler::drop (u32 idx) {
    if (!ready() || idx == U32_KEY_NULL) {
        return;
    }
    recycle(idx);
}

void EventScheduler::tick () {
    while (m_heads[m_now] != U32_KEY_NULL) {
        const u32 idx = m_heads[m_now];
        u32* nxt = next_at(idx);
        u16* fidx = fn_idx_at(idx);
        Event* e = meta_at(idx);
        GAME_EXPECT(nxt != nullptr && fidx != nullptr && e != nullptr, "EventScheduler::tick head corrupt");
        m_heads[m_now] = *nxt;
        if (m_heads[m_now] == U32_KEY_NULL) {
            m_tails[m_now] = U32_KEY_NULL;
        }
        *nxt = U32_KEY_NULL;
        const u16 fn = *fidx;
        EventFn fp = (fn < FN_CAP) ? m_fns[fn] : nullptr;
        GAME_EXPECT(fp != nullptr, "EventScheduler::tick null fn");
        const Event body = *e;
        if (m_prof != nullptr) {
            m_prof(fn, 1u);
        }
        fp(body);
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
        u32* nxt = next_at(i);
        if (nxt == nullptr) {
            break;
        }
        i = *nxt;
    }
    return n;
}

u16 EventScheduler::now () {
    return m_now;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
