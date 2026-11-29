//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "bit_array.h"
#include "city_role_enum.h"
#include "city_role_static_key.h"
#include "city_role_trait_attribution.h"
#include "city_role_trait_orderings.h"
#include "civ_trait_affinity.h"
#include "civ_trait_enum.h"
#include "runtime_static_loader.h"

//================================================================================================================================
//=> - Globals -
//================================================================================================================================

typedef const char* cstr;

static RuntimeStaticLoader g_rt_loader;
static RuntimeStatics* g_rt_statics = nullptr;

int test_count = 0;
int test_pass = 0;
int total_test_fails = 0;
int total_tests_run = 0;
int print_level = 1;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void note_result (bool cond, cstr msg) {
    test_count++;
    total_tests_run++;
    if (cond) {
        test_pass++;
        if (print_level > 1) {
            std::printf("*** TEST PASSED: %s\n", msg);
        }
    } else {
        total_test_fails++;
        std::printf("*** TEST FAILED: %s\n", msg);
    }
}

static void summarize_test_results () {
    std::printf("--------------------------------\n");
    std::printf(" Test count: %d\n", test_count);
    std::printf(" Test pass: %d\n", test_pass);
    std::printf(" Test fail: %d\n", test_count - test_pass);
    std::printf("--------------------------------\n");
    test_count = 0;
    test_pass = 0;
}

static bool ensure_statics () {
    if (g_rt_statics != nullptr) {
        return true;
    }
    if (!g_rt_loader.load("../../data_io/runtime_static_loader_lib.so", "../../")) {
        return false;
    }
    g_rt_statics = &g_rt_loader.statics();
    return true;
}

static cstr trait_name (CivTrait t) {
    switch (t) {
    case CivTrait::Agricultural: return "Agricultural";
    case CivTrait::Industrious: return "Industrious";
    case CivTrait::Expansionist: return "Expansionist";
    case CivTrait::Religious: return "Religious";
    case CivTrait::Militaristic: return "Militaristic";
    case CivTrait::Scientific: return "Scientific";
    case CivTrait::Commercial: return "Commercial";
    default: return "?";
    }
}

static cstr role_name (u16 idx) {
    return g_rt_statics->city_role().get_name(CityRoleStaticDataKey::from_raw(idx));
}

//================================================================================================================================
//=> - Tests -
//================================================================================================================================

static void test_orderings () {
    note_result(ensure_statics(), "load runtime statics");
    if (g_rt_statics == nullptr) {
        return;
    }
    note_result(CityRoleTraitOrderings::begin(g_rt_statics->city_role(), g_rt_statics->trait_affinity_map()),
        "begin orderings");
    note_result(CityRoleTraitOrderings::ready(), "orderings ready");
    const u16 n = CityRoleTraitOrderings::role_n();
    note_result(n == g_rt_statics->city_role().get_item_count(), "role_n matches");

    for (u16 ti = 0; ti < CivTraitAffinity::k_n; ++ti) {
        u8 seen[256];
        std::memset(seen, 0, sizeof(seen));
        note_result(n <= 256, "role_n fits seen buf");
        u8 ok_perm = 1;
        for (u16 s = 0; s < n; ++s) {
            const u16 r = CityRoleTraitOrderings::at(ti, s);
            if (r >= n || seen[r] != 0) {
                ok_perm = 0;
                break;
            }
            seen[r] = 1;
        }
        note_result(ok_perm != 0, "ordering is permutation");
    }

    std::printf("\ncity role orderings:\n");
    for (u16 ti = 0; ti < CivTraitAffinity::k_n; ++ti) {
        const CivTrait trait = static_cast<CivTrait>(ti);
        std::printf("\n%s:\n", trait_name(trait));
        for (u16 s = 0; s < n; ++s) {
            const u16 r = CityRoleTraitOrderings::at(ti, s);
            std::printf("  %2u. %3u %s\n", (unsigned)s, (unsigned)r, role_name(r));
        }
    }

    BitArrayCL avail(n);
    avail.set_bit(static_cast<u32>(CityRole::Army_Muster));
    const u16 mil = CityRoleTraitOrderings::pick(avail, static_cast<u16>(CivTrait::Militaristic));
    std::printf("\npick Militaristic from {Army Muster} -> %u %s\n",
        (unsigned)mil, (mil == U16_KEY_NULL) ? "-" : role_name(mil));
    note_result(mil == static_cast<u16>(CityRole::Army_Muster), "Militaristic picks Army Muster");

    CityRoleTraitOrderings::clear();
    CityRoleTraitAttribution::clear();
    note_result(!CityRoleTraitOrderings::ready(), "cleared");
    summarize_test_results();
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main () {
    test_orderings();
    if (total_test_fails > 0) {
        return 1;
    }
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
