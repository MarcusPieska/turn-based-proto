//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <chrono>

#include "art_noise.h"

static const int N_ITEM = 12;

//================================================================================================================================
//=> - C api for the Python viewers -
//================================================================================================================================

extern "C" {

void *an_open (const char *dir) {
    ArtSet *s = new ArtSet();
    s->load(dir ? dir : "");
    return s;
}

void an_close (void *h) {
    delete (ArtSet *)h;
}

const char *an_err (void *h) {
    return h ? ((ArtSet *)h)->err().c_str() : "no handle";
}

int an_blend (void *h, int b0, int b1, int s0, int s1) {
    if (!h) return -1;
    ((ArtSet *)h)->blend(b0, b1, s0, s1);
    return 0;
}

int an_find (void *h, const char *name) {
    return h && name ? ((ArtSet *)h)->find(name) : -1;
}

int an_feet (void *h) {
    return h && ((ArtSet *)h)->feet() ? 1 : 0;
}

int an_ck (void *h, int on) {
    if (!h) return -1;
    if (on >= 0) ((ArtSet *)h)->ck(on != 0);
    return ((ArtSet *)h)->ck() ? 1 : (((ArtSet *)h)->cks() ? 0 : -1);
}

void an_drop (void *h) {
    if (h) ((ArtSet *)h)->drop();
}

long an_pairs (void *h, long *bytes) {
    if (!h) return -1;
    if (bytes) *bytes = (long)((ArtSet *)h)->pair_bytes();
    return (long)((ArtSet *)h)->pairs();
}

int an_info (void *h, int si, int lay, int *out) {
    const ArtSet *s = (const ArtSet *)h;
    if (!s || !out || si < 0 || si >= s->count() || lay < 0 || lay >= ArtSet::N_LAY) return -1;
    const ArtSheet &t = s->sheet(si, lay);
    out[0] = t.rows();
    out[1] = t.cols();
    out[2] = t.cw();
    out[3] = t.oh();
    out[4] = t.hd();
    return 0;
}

long an_frame (void *h, uint8_t *fr, int fw, int fh, const int *it, int n, double *sec) {
    const ArtSet *s = (const ArtSet *)h;
    if (!s || !fr || (!it && n > 0)) return -1;
    long px = 0;
    auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < n; i++) {
        const int *q = it + (size_t)i * N_ITEM;
        if (q[1] < 0 || q[1] >= s->count() || q[2] < 0 || q[2] >= ArtSet::N_LAY) continue;
        if (q[0] == 1)
            px += s->add(q[1], q[3], q[4], q[5], q[6], q[7], fr, fw, fh, q[10], q[11], q[8], q[9]);
        else if (q[0] == 2)
            px += s->fuse(q[1], q[3], q[4], q[5], q[6], q[7], fr, fw, fh, q[10], q[11], q[8], q[9]);
        else
            px += s->put(s->sheet(q[1], q[2]), q[3], q[4], fr, fw, fh, q[10], q[11], q[8], q[9]);
    }
    auto t1 = std::chrono::steady_clock::now();
    if (sec) *sec = std::chrono::duration<double>(t1 - t0).count();
    return px;
}

}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
