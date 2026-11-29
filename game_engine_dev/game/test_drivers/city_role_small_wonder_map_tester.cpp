//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>

#include "city_role_enum.h"
#include "city_role_small_wonder_map.h"
#include "city_role_static_key.h"
#include "runtime_static_loader.h"
#include "small_wonder_enum.h"
#include "small_wonder_static_key.h"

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

//================================================================================================================================
//=> - Tests -
//================================================================================================================================

static void test_map () {
    note_result(ensure_statics(), "load runtime statics");
    if (g_rt_statics == nullptr) {
        return;
    }
    note_result(CityRoleSmallWonderMap::begin(g_rt_statics->city_role(), g_rt_statics->small_wonder()), "begin map");
    note_result(CityRoleSmallWonderMap::ready(), "map ready");
    note_result(CityRoleSmallWonderMap::role_n() == g_rt_statics->city_role().get_item_count(), "role_n matches");
    note_result(CityRoleSmallWonderMap::sw_n() == g_rt_statics->small_wonder().get_item_count(), "sw_n matches");

    const u16 army = static_cast<u16>(CityRole::Army_Muster);
    note_result(CityRoleSmallWonderMap::row(army) != nullptr, "Army Muster row");
    note_result(CityRoleSmallWonderMap::has(army, static_cast<u16>(SmallWonder::Warband_Hall)), "Army Muster hits Warband Hall");
    note_result(CityRoleSmallWonderMap::has(army, static_cast<u16>(SmallWonder::Great_Drill_Yard)), "Army Muster hits Great Drill Yard");
    note_result(CityRoleSmallWonderMap::has(army, static_cast<u16>(SmallWonder::Pentagon)), "Army Muster hits Pentagon");
    note_result(!CityRoleSmallWonderMap::has(army, static_cast<u16>(SmallWonder::Palace)), "Army Muster skips Palace");
    note_result(!CityRoleSmallWonderMap::has(army, static_cast<u16>(SmallWonder::Wall_Street)), "Army Muster skips Wall Street");
    note_result(CityRoleSmallWonderMap::count_for(army) >= 5u, "Army Muster has several small wonders");

    std::printf("\nArmy Muster small wonders (%u):\n", (unsigned)CityRoleSmallWonderMap::count_for(army));
    for (u16 s = 0; s < CityRoleSmallWonderMap::sw_n(); ++s) {
        if (!CityRoleSmallWonderMap::has(army, s)) {
            continue;
        }
        std::printf("  %3u %s\n", (unsigned)s, g_rt_statics->small_wonder().get_name(SmallWonderStaticDataKey::from_raw(s)));
    }

    CityRoleSmallWonderMap::clear();
    note_result(!CityRoleSmallWonderMap::ready(), "cleared");
    summarize_test_results();
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main () {
    test_map();
    if (total_test_fails > 0) {
        return 1;
    }
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
