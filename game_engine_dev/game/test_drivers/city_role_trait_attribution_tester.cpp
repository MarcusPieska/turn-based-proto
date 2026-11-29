//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>

#include "city_role_enum.h"
#include "city_role_static_key.h"
#include "city_role_trait_attribution.h"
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

static void print_by_trait () {
    const u16 n = CityRoleTraitAttribution::role_n();
    for (u16 ti = 0; ti < 7; ++ti) {
        const CivTrait trait = static_cast<CivTrait>(ti);
        const u16 count = CityRoleTraitAttribution::count_for(trait);
        std::printf("\n%s: %u roles\n", trait_name(trait), (unsigned)count);
        for (u16 i = 0; i < n; ++i) {
            if (!CityRoleTraitAttribution::has(i, trait)) {
                continue;
            }
            std::printf("  %3u %s base=%u\n", (unsigned)i,
                g_rt_statics->city_role().get_name(CityRoleStaticDataKey::from_raw(i)),
                (unsigned)CityRoleTraitAttribution::base(i, trait));
        }
    }
}

//================================================================================================================================
//=> - Tests -
//================================================================================================================================

static void test_attribution () {
    note_result(ensure_statics(), "load runtime statics");
    if (g_rt_statics == nullptr) {
        return;
    }
    note_result(CityRoleTraitAttribution::begin(g_rt_statics->city_role(), g_rt_statics->trait_affinity_map()),
        "begin attribution");
    note_result(CityRoleTraitAttribution::ready(), "attribution ready");
    note_result(CityRoleTraitAttribution::role_n() == g_rt_statics->city_role().get_item_count(), "role_n matches catalog");

    const u16 army = static_cast<u16>(CityRole::Army_Muster);
    note_result(CityRoleTraitAttribution::has(army, CivTrait::Militaristic), "Army Muster Militaristic");
    note_result(CityRoleTraitAttribution::count_for(CivTrait::Militaristic) >= 1u, "Militaristic has roles");
    note_result(CityRoleTraitAttribution::mask(army) != 0, "Army Muster mask set");

    print_by_trait();

    CityRoleTraitAttribution::clear();
    note_result(!CityRoleTraitAttribution::ready(), "cleared");
    summarize_test_results();
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main () {
    test_attribution();
    if (total_test_fails > 0) {
        return 1;
    }
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
