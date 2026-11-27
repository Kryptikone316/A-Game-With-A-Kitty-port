/* A Game with a Kitty - port runtime.
 * Usage: kitty [gamedata folder] [save folder] */
#include "game.h"
#include "plat.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static void show_error(const char* msg) {
    unsigned armed = 0, b;
    int i;
    fprintf(stderr, "kitty: %s\n", msg);
    for (i = 0; i < TICK_HZ * 120; i++) {
        b = plat_buttons();
        if (!b) armed = 1;
        else if (armed) break;
        render_message(plat_fb(), SCR_W, SCR_H, SCR_W, msg);
        plat_present();
    }
}

static void new_game(void) {
    memset(G.global, 0, sizeof G.global);
    G.lives = A.lives;
    arr_clear();
    music_stop();
    frame_start(0);
}

int main(int argc, char** argv) {
    const char* dir = argc > 1 ? argv[1] : "gamedata";
    char savedir[900], err[256];
    int scenery = 0, use_launcher = 1;
    Config config;
    const char* config_path = "config.txt";
    static const char* const scenery_name[3] = { "full", "one layer less", "sky only" };
    if (argc > 2) snprintf(savedir, sizeof savedir, "%s", argv[2]);
    else snprintf(savedir, sizeof savedir, "%.880s/save", dir);
    srand((unsigned)time(NULL));
#if defined(KITTY_TEST) || defined(KITTY_TRAIN)
    if (getenv("KITTY_SEED")) srand((unsigned)atoi(getenv("KITTY_SEED")));
#endif
    if (plat_init()) return 1;
    plat_set_fps(TICK_HZ);
    if (app_load(dir, err, sizeof err)) { show_error(err); plat_quit(1); }
    save_set_dir(savedir);
    audio_init();
#if defined(KITTY_TEST) || defined(KITTY_TRAIN)
    if (getenv("KITTY_CONFIG")) config_path = getenv("KITTY_CONFIG");
#endif
    config_load(config_path, &config);
#ifdef KITTY_TEST
    use_launcher = getenv("KITTY_LAUNCHER") != NULL;            /* the scripted tests start in the game */
#elif defined(KITTY_TRAIN)
    use_launcher = 0;
#endif
    /* Leaving is in steps. Each time round: the launcher, then a game from its very start. The game's own ways out
     * (Exit on its title menu, SELECT there) come back to the launcher; SELECT + START leaves the port from
     * anywhere, and so does the launcher's Exit Game. */
    for (;;) {
        int paused = 0, start_was = 1, area = -1, scenery_was = 1, notice = 0, leave_port = 0;
        if (use_launcher) {
            plat_perf_area("Launcher");
            if (!launcher_run(&config, config_path, savedir)) break;
        }
        plat_set_fps(config.fps);
        audio_set(config.sounds, config.music, config.volume);
        scenery = config.background;
        render_set_scenery(scenery);
        music_set_light(config.light_music);
        fprintf(stderr, "kitty: settings: background %s, music %s (mixing %s), sounds %s, volume %d, fps %d\n", config.background == 0 ? "full" : config.background == 1 ? "fewer" : "sky",
                config.music ? "on" : "off", config.light_music ? "light" : "full", config.sounds ? "on" : "off", config.volume, config.fps);
        G.quit = 0; G.restart_app = 0;
        input_reset();
        new_game();
#if defined(KITTY_TEST) || defined(KITTY_TRAIN)
        if (getenv("KITTY_FRAME")) { if (getenv("KITTY_ARRAY")) { arr_load(getenv("KITTY_ARRAY")); G.global[0] = 2; /* "a save was loaded": the level places the player */ } frame_start(atoi(getenv("KITTY_FRAME"))); }
#endif
        while (!G.quit) {
            unsigned pad = plat_buttons();
            double t0 = plat_now_ms();
            int start = (pad & B_START) != 0 && !(pad & B_SELECT);
            if (plat_quit_combo(pad)) { leave_port = 1; break; }
            if (config.background_button) {   /* L2 steps through the background settings of the heavy screens */
                int l2 = (pad & B_L2) != 0;
                if (l2 && !scenery_was && !paused) { scenery = (scenery + 1) % 3; render_set_scenery(scenery); notice = 2 * TICK_HZ; area = -1; }
                scenery_was = l2;
            }
            if (G.frame != area) {
                char title[64];
                area = G.frame;
                snprintf(title, sizeof title, "%.40s, background %s", A.frame[area].name, scenery_name[scenery]);
                plat_perf_area(title);                    /* the timing report says which setting it measured */
            }
            if (notice) notice--;
            if (start && !start_was && G.frame > 0) paused = !paused;
            start_was = start;
            if (paused) {
                input_update(0);
                render_frame(plat_fb(), SCR_W, SCR_H, SCR_W);
                render_pause(plat_fb(), SCR_W, SCR_H, SCR_W);
                plat_present();
                continue;
            }
            {
                int leave = 0;
                pad = menu_filter(pad, &leave);                  /* the title menu's "Exit" */
                if (leave) { fprintf(stderr, "kitty: Exit chosen on the title menu\n"); break; }
            }
            input_update(pad);
            /* one tick, in the original's order: objects move and animate, the picture's sprites are fixed, then the
             * events run; the view scrolls and removed objects go at the end */
            frame_update();
            frame_snapshot();
            {
                int vx = G.view_x, vy = G.view_y;
                events_run();
                /* when the view has moved, the original repaints everything, with the sprites where the events left them */
                if (G.view_x != vx || G.view_y != vy) frame_snapshot();
            }
            if (G.quit) break;
            if (G.restart_app) { G.restart_app = 0; new_game(); continue; }
            if (G.next_frame >= 0) { frame_start(G.next_frame); continue; }
            frame_sweep();
            G.tick++;
#ifdef KITTY_TEST
            {   /* test hook KITTY_LOAD=n: every n ticks, what is alive and how many wall checks run */
                static int every = -1; static unsigned long calls0, pixels0;
                if (every < 0) every = getenv("KITTY_LOAD") ? atoi(getenv("KITTY_LOAD")) : 0;
                if (every > 0 && G.tick % (unsigned)every == 0) {
                    int k, best[6] = {0}, i;
                    fprintf(stderr, "load tick %u: alive %d view %d,%d backdrop-checks/tick %lu screens/picture %.2f |", G.tick, G.ndraw, G.view_x, G.view_y, (g_backdrop_checks - calls0) / (unsigned)every, (double)(g_pixels - pixels0) / every / (SCR_W * SCR_H));
                    calls0 = g_backdrop_checks; pixels0 = g_pixels;
                    for (k = 0; k < 6; k++) {
                        int m = -1, j;
                        for (i = 0; i < MAX_OBJECTS; i++) { for (j = 0; j < k && best[j] != i; j++) {} if (j == k && (m < 0 || G.by_obj[i].n > G.by_obj[m].n)) m = i; }
                        best[k] = m;
                        fprintf(stderr, " %s#%d x%d;", A.obj[m].name, m, G.by_obj[m].n);
                    }
                    fprintf(stderr, "\n");
                }
            }
            if (getenv("KITTY_TRACE") && G.tick % (unsigned)atoi(getenv("KITTY_TRACE")) == 0) {
                const char* names = getenv("KITTY_TRACEOBJ");
                int i;
                for (i = 0; i < G.ndraw; i++) {
                    const Inst* in = G.draw[i];
                    char key[16];
                    snprintf(key, sizeof key, ",%d,", in->o->id);
                    if (names && strstr(names, key))
                        fprintf(stderr, "t %u f %u obj %d \"%s\" x %.0f y %.0f anim %d frame %d img %d vis %d flags %x alt %d %d %d dir %d view %d %d forced %d speed %d moving %d shown %d at %d %d img %d z %d dead %d\n", plat_frame(), G.tick, in->o->id, in->o->name, in->x, in->y, in->cur_anim, in->frame, in->image, in->visible, in->flags, in->alt[0], in->alt[1], in->alt[2], in->dir, G.view_x, G.view_y, in->forced_anim, in->speed, in->moving, in->shown, in->shown_x, in->shown_y, in->shown_image, i, in->dead);
                }
            }
#endif
            if (!plat_behind()) {
                double t1 = plat_now_ms();
                render_frame(plat_fb(), SCR_W, SCR_H, SCR_W);
                if (notice) {
                    char msg[48];
                    snprintf(msg, sizeof msg, "Background: %s", scenery_name[scenery]);
                    render_notice(plat_fb(), SCR_W, SCR_H, SCR_W, msg);
                }
                plat_perf_work(t1 - t0, plat_now_ms() - t1);
                plat_present();
            } else {
                plat_perf_work(plat_now_ms() - t0, -1);
                plat_skip_frame();
            }
        }
        music_stop();
        if (!use_launcher || leave_port) break;
        fprintf(stderr, "kitty: back to the launcher\n");
    }
    music_stop();
    if (g_unknown_ops) fprintf(stderr, "kitty: %u uses of unsupported operations\n", g_unknown_ops);
    plat_quit(0);
}
