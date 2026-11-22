//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef GAME_LOOP_BENCH_MNG_H
#define GAME_LOOP_BENCH_MNG_H

#include "game_primitives.h"

class EvalPaths;
class RuntimeStatics;

//================================================================================================================================
//=> - GameLoopBenchMng -
//================================================================================================================================
//
//  Global per-save game-loop fingerprint. One row per save: cities, units, city buildings, techs (sum across seats),
//  farms/mines/plantations/forts (1 + imp bits), roads, tiles owned, cities conquered (owner change vs prior save).
//
//================================================================================================================================

class GameLoopBenchMng {
public:
    static const u16 COL_N = 11;

    static const u16 COL_CITIES = 0;
    static const u16 COL_UNITS = 1;
    static const u16 COL_BLD = 2;
    static const u16 COL_TECHS = 3;
    static const u16 COL_FARMS = 4;
    static const u16 COL_MINES = 5;
    static const u16 COL_PLANT = 6;
    static const u16 COL_FORTS = 7;
    static const u16 COL_ROADS = 8;
    static const u16 COL_TILES = 9;
    static const u16 COL_CONQ = 10;

    GameLoopBenchMng ();
    ~GameLoopBenchMng ();

    void clr ();
    bool setup (u16 save_n);
    bool fill (const EvalPaths& paths, const RuntimeStatics& st);
    bool write (cstr path, const EvalPaths& paths) const;

    u16 save_n () const;
    u32 at (u16 save_i, u16 col) const;

private:
    GameLoopBenchMng (const GameLoopBenchMng&) = delete;
    GameLoopBenchMng& operator= (const GameLoopBenchMng&) = delete;

    u32* m_v; // Row-major save_n * COL_N metrics
    u16 m_save_n; // Save slot count
};

#endif // GAME_LOOP_BENCH_MNG_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
