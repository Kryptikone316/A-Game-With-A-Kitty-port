/* Running state of the game: object instances, the current frame, globals. */
#ifndef GAME_H
#define GAME_H

#include "mmf.h"

#define TICK_HZ 50
#define MAX_INST 6000

typedef struct Inst {
    Object* o;
    int uid;                    /* never reused: creation number */
    int placed;                 /* index in the level's placement list, -1 for objects created while playing */
    double x, y;                /* hotspot position in the level */
    int alt[NALT];
    uint32_t flags;
    int visible, dead, destroying;
    int flash_ms, flash_t, flash_on;
    int ink, semi;              /* semi: 0 opaque .. 128 invisible */
    /* animation */
    int forced_anim;            /* -1 = follow movement */
    int cur_anim, dir;
    int frame, counter, loops_done, finished;
    int forced_frame;           /* -1 = none */
    int fin_anim, fin_tick;     /* "animation finished" is true during that tick */
    int released;               /* a forced animation ended: the next tick changes over to the normal one */
    int image;                  /* current image handle, -1 = none */
    int bx0, by0, bx1, by1;     /* the picture's rectangle in the level (empty without a picture) */
    /* what gets drawn: taken after movement and animation, before the events, as the original does. What an
     * event does to a sprite (move it, change its picture) shows on the next tick; collisions use the live values. */
    int shown, shown_x, shown_y, shown_image;
    int drawn_image, drawn_x0, drawn_y0, drawn_x1, drawn_y1;   /* the drawn rectangle; drawn_image -1 = none yet */
    /* movement */
    int speed, moving;
    int step, step_wait;
    double step_x, step_y, step_done;
    /* counter, string, box */
    int value, minv, maxv;
    char text[160];
    int text_shown;
    int picked;                 /* scratch mark for inst_bring_all */
    /* the last wall test's answer: it only changes with the picture or the rectangle (the level's mask is fixed) */
    int wall_image, wall_x, wall_y, wall_hit;   /* wall_image is the image handle + 1; 0 = nothing remembered */
} Inst;

typedef struct { int n, cap; Inst** v; } InstList;

typedef struct {
    int frame;                  /* current frame, 0 based */
    int next_frame;             /* -1 = stay */
    int restart_app, quit;
    unsigned tick;              /* ticks since the frame started */
    unsigned uid;
    int global[MAX_GLOBALS];
    int lives;
    int view_x, view_y;
    int ndraw;
    Inst* draw[MAX_INST];       /* drawing order, back to front (actives and other non-backdrop objects) */
    InstList by_obj[MAX_OBJECTS];
    uint8_t* mask;              /* level collision map, 1 = solid, 2 = ladder */
    int mask_w, mask_h;
    int mask_x, mask_y;         /* the level position of the map's first pixel: 0 or negative (walls past the edges) */
    uint32_t* solid;            /* the solid part of the mask, one bit per pixel */
    uint8_t group_on[8192];     /* by row index of the group-start row */
    unsigned box_changes[MAX_OBJECTS];   /* per type: goes up when a rectangle changes (live or as drawn), or by_obj
                                          * gains or loses */
} Game;

extern Game G;

/* run.c */
void frame_start(int n);
void frame_update(void);            /* animations and movements, once per tick */
void frame_sweep(void);             /* removes destroyed objects */
void frame_snapshot(void);          /* fixes what this tick's picture shows of each sprite */
Inst* inst_create(int obj, double x, double y);
void inst_destroy(Inst* in);
void inst_set_pos(Inst* in, double x, double y);
void inst_force_anim(Inst* in, int anim);
void inst_force_frame(Inst* in, int frame);
void inst_restore_frame(Inst* in);
void inst_set_dir_mask(Inst* in, uint32_t mask);
int inst_anim_playing(const Inst* in, int anim);
void inst_refresh_image(Inst* in);
void inst_update_box(Inst* in);     /* after the position or the picture changed */
void inst_bring(Inst* in, int to_front);
void inst_bring_all(Inst** v, int n, int to_front);   /* the same as bringing each in turn (no instance twice) */
int inst_box(const Inst* in, int* x, int* y, int* w, int* h);      /* current picture rectangle, 0 if none */
/* does a, where it is now, overlap b taken to be at the given rectangle with the given picture? */
int inst_overlap_at(const Inst* a, const Inst* b, int bx0, int by0, int bx1, int by1, int bimage);
/* floor() as a whole number, for positions (well inside int's range). The handheld's FPU does the cut-off itself;
 * the library floor() is a software routine there, and a busy step wants several thousand of these. */
static inline int ifloor(double v) { int i = (int)v; return i - (i > v); }

int inst_overlap_backdrop(Inst* in);
#ifdef KITTY_TEST
extern unsigned long g_backdrop_checks, g_pixels;
#endif
int mask_at(int x, int y);
void view_center_x(int x);
void view_center_y(int y);
int rnd(int n);

/* events.c */
void events_frame_start(void);
void events_run(void);
extern unsigned g_unknown_ops;

/* ext.c: the array extension, save files, file test */
typedef struct { int is_str; int i; char s[64]; } Value;
void arr_set(const char* key, const Value* v);
Value arr_get(const char* key);
void arr_clear(void);
void arr_add(const char* key, int n);
int arr_save(const char* name);
int arr_load(const char* name);
int save_exists(const char* name);
void save_set_dir(const char* dir);

/* audio.c */
void audio_init(void);
void sound_play(int handle);
void music_load(const char* name);
void music_play(void);
void music_set_light(int on);
void audio_set(int sounds_on, int music_on, int volume);       /* before the game starts */
void music_stop(void);

/* input.c: keys are Windows virtual-key codes as used by the game's events */
void input_update(unsigned pad);
void input_reset(void);
int key_down(int vk);
int key_pressed(int vk);

/* render.c */
void render_frame(uint16_t* fb, int w, int h, int pitch);
void render_message(uint16_t* fb, int w, int h, int pitch, const char* msg);
void render_pause(uint16_t* fb, int w, int h, int pitch);
/* menu.c: the port's "Exit" entry on the title menu (object numbers are the game's) */
#define MENU_CURSOR_OBJECT 79
#define MENU_TEXT_OBJECT 92                   /* the picture that reads "New / Load" */
unsigned menu_filter(unsigned pad, int* leave);
int menu_on_exit(void);

/* config.c: the player's settings, from config.txt */
#define FPS_MIN 25
#define FPS_MAX TICK_HZ                      /* the original's own speed: the settings only go down */
#define FPS_STEP 5
typedef struct {
    int background;             /* 0 full, 1 fewer, 2 sky only (the two heaviest places) */
    int background_button;      /* testing: L2 steps through them */
    int light_music;            /* music mixed at half rate */
    int sounds, music;          /* on or off */
    int volume;                 /* 0..100, sounds and music together */
    int fps;                    /* game steps (and pictures) a second; the original runs 50 */
} Config;
void config_load(const char* path, Config* c);
int config_save(const char* path, const Config* c);            /* 0 = written */

/* launcher.c: the port's opening menu */
int launcher_run(Config* c, const char* config_path, const char* save_dir);   /* 1 = play, 0 = leave */
void render_launcher(uint16_t* fb, const char* title, const char* const* items, const char* const* values, int n, int at, const char* text);

void render_set_scenery(int level);           /* 0 = all, 1 = fewer layers, 2 = fewest (heaviest screens only) */
void render_notice(uint16_t* fb, int w, int h, int pitch, const char* msg);

#endif
