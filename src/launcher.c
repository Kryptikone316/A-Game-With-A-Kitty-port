/* The port's own opening menu: Play Game, Settings, Exit Game. Nothing here belongs to the original game. */
#include "game.h"
#include "plat.h"
#include <dirent.h>
#include <stdio.h>
#include <string.h>

enum { S_MAIN, S_SETTINGS, S_CONFIRM };
enum { M_PLAY, M_SETTINGS, M_EXIT, M_COUNT };
enum { O_SOUNDS, O_MUSIC, O_VOLUME, O_FPS, O_SCENERY, O_QUALITY, O_RESET, O_BACK, O_COUNT };

/* Takes the game's save files away, so the next game starts as the very first one. Each is renamed, not deleted:
 * "name.sav.erased" is never read by the game, and can be renamed back by hand after a mistake. Returns how many
 * there were, or -1 if one could not be moved. */
static int erase_saves(const char* dir) {
    DIR* d = opendir(dir);
    struct dirent* e;
    char names[16][128];
    int n = 0, i, failed = 0;
    if (!d) return 0;
    while ((e = readdir(d)) != NULL && n < 16) {
        size_t len = strlen(e->d_name);
        if (len > 4 && len < sizeof names[0] && !strcmp(e->d_name + len - 4, ".sav")) strcpy(names[n++], e->d_name);
    }
    closedir(d);
    for (i = 0; i < n; i++) {
        char from[1100], to[1120];
        snprintf(from, sizeof from, "%.900s/%.127s", dir, names[i]);
        snprintf(to, sizeof to, "%s.erased", from);
        if (rename(from, to)) { fprintf(stderr, "kitty: could not erase %s\n", from); failed = 1; }
        else fprintf(stderr, "kitty: save %s erased (kept as .erased)\n", from);
    }
    return failed ? -1 : n;
}

static const char* option_help(int o, const Config* c) {
    switch (o) {
        case O_SOUNDS: return "The game's sound effects.";
        case O_MUSIC: return "The game's music.";
        case O_VOLUME: return "Loudness of sounds and music together. The handheld's own volume still applies.";
        case O_FPS: return c->fps >= FPS_MAX ? "50 is the original, full speed. Lower numbers slow the whole game down."
                                             : "Slower than the original: the whole game slows, and busy places keep up more easily.";
        case O_SCENERY: return "Background in the first cave and Lake Asgath. Fewer layers draw a little faster.";
        case O_QUALITY: return "Light mixing leaves more time for the game and loses a little brightness.";
        case O_RESET: return "Erase the saved game and all progress, to play as if for the first time.";
        default: return "";
    }
}

static void option_value(int o, const Config* c, char* out, size_t n) {
    static const char* const scenery[3] = { "Full", "Fewer", "Sky only" };
    out[0] = 0;
    switch (o) {
        case O_SOUNDS: snprintf(out, n, "%s", c->sounds ? "On" : "Off"); break;
        case O_MUSIC: snprintf(out, n, "%s", c->music ? "On" : "Off"); break;
        case O_VOLUME: snprintf(out, n, "%d%%", c->volume); break;
        case O_FPS: snprintf(out, n, "%d", c->fps); break;
        case O_SCENERY: snprintf(out, n, "%s", scenery[c->background]); break;
        case O_QUALITY: snprintf(out, n, "%s", c->light_music ? "Light" : "Full"); break;
        default: break;
    }
}

/* one step left (-1) or right (+1); on/off and the short lists go round, the two numbers stop at their ends */
static void option_change(int o, Config* c, int step) {
    switch (o) {
        case O_SOUNDS: c->sounds = !c->sounds; break;
        case O_MUSIC: c->music = !c->music; break;
        case O_VOLUME: c->volume += 10 * step; if (c->volume < 0) c->volume = 0; if (c->volume > 100) c->volume = 100; break;
        case O_FPS: c->fps += FPS_STEP * step; if (c->fps < FPS_MIN) c->fps = FPS_MIN; if (c->fps > FPS_MAX) c->fps = FPS_MAX; break;
        case O_SCENERY: c->background = (c->background + step + 3) % 3; break;
        case O_QUALITY: c->light_music = !c->light_music; break;
        default: break;
    }
}

/* Runs until the player chooses. 1 = play (with *c as set), 0 = leave the port. Changed settings are written to
 * config_path when the settings screen is left. */
int launcher_run(Config* c, const char* config_path, const char* save_dir) {
    static const char* const main_item[M_COUNT] = { "Play Game", "Settings", "Exit Game" };
    static const char* const option_name[O_COUNT] = { "Sound effects", "Music", "Volume", "FPS (game speed)", "Scenery", "Music mixing", "Reset save data", "Back" };
    int screen = S_MAIN, at = M_PLAY, opt = O_SOUNDS, chosen = -1, i;
    unsigned held = ~0u;                                /* whatever is down on arrival must be let go first */
    const char* notice = NULL;
    Config before = *c;
    plat_set_fps(TICK_HZ);
    for (;;) {
        unsigned pad = plat_buttons(), fresh = pad & ~held;
        int leave_settings = 0;
        held = pad;
        if (plat_quit_combo(pad)) return 0;
        if (chosen >= 0) {                              /* wait for the release, so the game does not see the press */
            if (!pad) return chosen;
        } else if (screen == S_MAIN) {
            if (fresh & B_DOWN) { at = (at + 1) % M_COUNT; notice = NULL; }
            if (fresh & B_UP) { at = (at + M_COUNT - 1) % M_COUNT; notice = NULL; }
            if ((fresh & B_A) || ((fresh & B_START) && !(pad & B_SELECT))) {     /* not half of SELECT + START */
                if (at == M_PLAY) chosen = 1;
                else if (at == M_EXIT) { fprintf(stderr, "kitty: quit: Exit Game chosen in the launcher\n"); chosen = 0; }
                else { screen = S_SETTINGS; opt = O_SOUNDS; before = *c; notice = NULL; }
            }
        } else if (screen == S_SETTINGS) {
            if (fresh & B_DOWN) { opt = (opt + 1) % O_COUNT; notice = NULL; }
            if (fresh & B_UP) { opt = (opt + O_COUNT - 1) % O_COUNT; notice = NULL; }
            if (fresh & B_LEFT) option_change(opt, c, -1);
            if (fresh & B_RIGHT) option_change(opt, c, 1);
            if (fresh & B_A) {
                if (opt == O_BACK) leave_settings = 1;
                else if (opt == O_RESET) { screen = S_CONFIRM; notice = NULL; }
                else if (opt == O_VOLUME || opt == O_FPS) { /* numbers are changed with left and right */ }
                else option_change(opt, c, 1);
            }
            if (fresh & B_B) leave_settings = 1;
        } else {                                        /* erasing asks first, and only X says yes */
            if (fresh & B_X) {
                int n = erase_saves(save_dir);
                notice = n < 0 ? "The save could not be erased." : n ? "Saved game erased." : "There was no saved game.";
                screen = S_SETTINGS;
            } else if (fresh & (B_A | B_B | B_START)) { screen = S_SETTINGS; notice = "Nothing was erased."; }
        }
        if (leave_settings) {
            screen = S_MAIN; notice = NULL;
            if (memcmp(&before, c, sizeof before) && config_save(config_path, c)) notice = "Settings could not be saved.";
        }

        if (screen == S_CONFIRM) {
            render_launcher(plat_fb(), "Reset save data?", NULL, NULL, 0, 0,
                            "Your saved game and all progress will be erased.\n\nX = erase\nA or B = keep it");
        } else if (screen == S_SETTINGS) {
            static char value[O_COUNT][16];
            const char* values[O_COUNT];
            for (i = 0; i < O_COUNT; i++) { option_value(i, c, value[i], sizeof value[i]); values[i] = value[i]; }
            render_launcher(plat_fb(), "Settings", option_name, values, O_COUNT, opt, notice ? notice : option_help(opt, c));
        } else {
            render_launcher(plat_fb(), "A Game with a Kitty", main_item, NULL, M_COUNT, at,
                            notice ? notice : "UP and DOWN to choose, A to select.");
        }
        plat_present();
    }
}
