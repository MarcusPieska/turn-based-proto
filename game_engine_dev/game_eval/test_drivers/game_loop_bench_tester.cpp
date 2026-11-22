//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cerrno>
#include <sys/stat.h>
#include <sys/types.h>

#include "eval_driver.h"
#include "eval_need.h"
#include "game_loop_bench_mng.h"
#include "runtime_static_loader.h"
#include "tech_age_mng.h"

//================================================================================================================================
//=> - Paths -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_DATA_NAME = "game-loop-bench";
static const char* G_PLOT_PY =
    "/home/w/Projects/rts-proto/game_engine_dev/game_eval/test_drivers/plot_game_loop_bench.py";
static const char* G_RT_LIB = "/home/w/Projects/rts-proto/game_engine_dev/data_io/runtime_static_loader_lib.so";
static const char* G_RT_DATA = "/home/w/Projects/rts-proto/game_engine_dev/";

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool mkdir_p (cstr path) {
    if (path == nullptr) {
        return false;
    }
    return ::mkdir(path, 0755) == 0 || errno == EEXIST;
}

static bool mkdir_deep (cstr path) {
    if (path == nullptr || path[0] == 0) {
        return false;
    }
    char tmp[512];
    if (std::snprintf(tmp, sizeof(tmp), "%s", path) <= 0) {
        return false;
    }
    const u32 n = static_cast<u32>(std::strlen(tmp));
    for (u32 i = 1; i < n; ++i) {
        if (tmp[i] != '/') {
            continue;
        }
        tmp[i] = 0;
        if (!mkdir_p(tmp)) {
            return false;
        }
        tmp[i] = '/';
    }
    return mkdir_p(tmp);
}

//================================================================================================================================
//=> - GameLoopBenchTester -
//================================================================================================================================

class GameLoopBenchTester : public EvalDriver {
public:
    GameLoopBenchTester ();

protected:
    int run () override;
};

static EvalNeed make_need () {
    EvalNeed n;
    n.save_seq();
    return n;
}

GameLoopBenchTester::GameLoopBenchTester ()
    : EvalDriver(make_need()) {
}

int GameLoopBenchTester::run () {
    const u16 save_n = paths().save_turn_n();
    if (save_n < 2) {
        std::printf("game_loop_bench: bad sizes saves=%u\n", static_cast<u32>(save_n));
        return 1;
    }
    RuntimeStaticLoader loader;
    if (!loader.load(G_RT_LIB, G_RT_DATA)) {
        std::printf("game_loop_bench: cannot load runtime statics\n");
        return 1;
    }
    if (!TechAgeMng::setup(loader.statics())) {
        std::printf("game_loop_bench: TechAgeMng::setup failed\n");
        return 1;
    }
    std::printf("game_loop_bench scanning %u saves\n", static_cast<u32>(save_n));
    GameLoopBenchMng mng;
    if (!mng.setup(save_n) || !mng.fill(paths(), loader.statics())) {
        std::printf("game_loop_bench: setup/fill failed\n");
        return 1;
    }
    char eval_dir[512];
    char data_dir[512];
    if (!paths().eval_dir(eval_dir, sizeof(eval_dir))
        || !paths().data_dir(G_DATA_NAME, data_dir, sizeof(data_dir))) {
        std::printf("game_loop_bench: bad out paths\n");
        return 1;
    }
    if (!mkdir_deep(eval_dir) || !mkdir_deep(data_dir)) {
        std::printf("game_loop_bench: cannot mkdir under %s\n", paths().out_root());
        return 1;
    }
    char bench_p[512];
    if (std::snprintf(bench_p, sizeof(bench_p), "%s/bench.txt", data_dir) <= 0) {
        return 1;
    }
    if (!mng.write(bench_p, paths())) {
        std::printf("game_loop_bench: write failed %s\n", bench_p);
        return 1;
    }
    std::printf("wrote %s saves=%u cols=%u\n",
        bench_p, static_cast<u32>(mng.save_n()), static_cast<u32>(GameLoopBenchMng::COL_N));
    {
        const u16 last = static_cast<u16>(mng.save_n() - 1u);
        std::printf(
            "final turn=%u cities=%u units=%u bld=%u techs=%u farms=%u mines=%u plantations=%u forts=%u roads=%u tiles_owned=%u cities_conquered=%u\n",
            paths().save_turn_at(last),
            mng.at(last, GameLoopBenchMng::COL_CITIES),
            mng.at(last, GameLoopBenchMng::COL_UNITS),
            mng.at(last, GameLoopBenchMng::COL_BLD),
            mng.at(last, GameLoopBenchMng::COL_TECHS),
            mng.at(last, GameLoopBenchMng::COL_FARMS),
            mng.at(last, GameLoopBenchMng::COL_MINES),
            mng.at(last, GameLoopBenchMng::COL_PLANT),
            mng.at(last, GameLoopBenchMng::COL_FORTS),
            mng.at(last, GameLoopBenchMng::COL_ROADS),
            mng.at(last, GameLoopBenchMng::COL_TILES),
            mng.at(last, GameLoopBenchMng::COL_CONQ));
    }
    std::fflush(stdout);
    char cmd[1024];
    if (std::snprintf(cmd, sizeof(cmd), "python3 '%s' '%s' '%s'", G_PLOT_PY, bench_p, eval_dir) <= 0) {
        return 1;
    }
    const int rc = std::system(cmd);
    if (rc != 0) {
        std::printf("game_loop_bench: plot script failed rc=%d\n", rc);
        return 1;
    }
    std::printf("game_loop_bench ok saves=%u\n", static_cast<u32>(save_n));
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main () {
    GameLoopBenchTester t;
    return t.go(G_PATHS);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
