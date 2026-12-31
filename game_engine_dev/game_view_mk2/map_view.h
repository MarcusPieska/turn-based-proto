//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MAP_VIEW_H
#define MAP_VIEW_H

#include <cstdint>
#include <string>
#include <vector>

#include "map_art.h"

class CityArray;
class GameArraySimple;
class SDL_Renderer;
class SDL_Texture;
class SDL_Window;
class UnitAddVector;

//================================================================================================================================
//=> - MapView -
//================================================================================================================================

// MapView: the mk2 window sink. It owns the camera, zoom, grid, selection and minimap, and draws a MapArt frame. Drivers
// feed runtime classes: GameArraySimple for the map, and optionally CityArray and UnitAddVector for static marks. The first
// feed loads art and the map; later feeds replace the map in place. tick() runs one frame and returns -1 on quit, 0 when
// idle, or the SDL key of n or m so a driver can step saves. hold() binds an already loaded MapArt, for the PPM tester.

class MapView {
public:
    bool open ();
    bool ppm (const char *terr, const char *clim, const char *art, int bm);
    bool hold (MapArt &m, int bm);
    bool feed (const GameArraySimple &map, const CityArray *ct, const UnitAddVector *un);
    int tick ();
    int run ();
    void close ();
    void bm (int k) { m_bm = k; }
    MapArt &art ();
    const std::string &err () const { return m_err; }

private:
    MapArt m_own;                                                                   // art owned when the sink loads a map
    MapArt *m_mp = nullptr;                                                         // art in use, owned or held
    SDL_Window *m_wnd = nullptr;                                                    // window
    SDL_Renderer *m_rd = nullptr;                                                   // renderer
    SDL_Texture *m_tf = nullptr;                                                    // view texture
    SDL_Texture *m_tm = nullptr;                                                    // minimap texture
    std::vector<uint8_t> m_fr;                                                      // view frame rgba
    std::vector<uint8_t> m_mn;                                                      // minimap rgba
    const GameArraySimple *m_map = nullptr;                                         // last fed map, for city and unit marks
    const CityArray *m_ct = nullptr;                                                // cities to mark, or null
    const UnitAddVector *m_un = nullptr;                                            // units to mark, or null
    std::string m_err;                                                              // last sink error
    std::string m_artp;                                                             // hill art path
    int m_bm = MapArt::B_TW;                                                        // blender pick
    int m_w = 1600;                                                                 // window width
    int m_h = 900;                                                                  // window height
    int m_z = 100;                                                                  // zoom percent
    int m_vw = 1600;                                                                // view width in world px
    int m_vh = 900;                                                                 // view height in world px
    int m_x = 0;                                                                    // camera x
    int m_y = 0;                                                                    // camera y
    int m_sr = -1;                                                                  // selected row
    int m_sc = -1;                                                                  // selected col
    int m_mr[4] = {};                                                               // minimap rect x y w h
    int m_drag = 0;                                                                 // minimap drag
    int m_grid = 1;                                                                 // geo grid on
    int m_dirty = 1;                                                                // redraw the view
    int m_key = 0;                                                                  // last n or m key
    double m_ms = 0.0;                                                              // last draw ms

    bool fail (const std::string &e);
    bool fit ();
    void home ();
    void mini ();
    void clamp ();
    void marks ();
};

#endif // MAP_VIEW_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
