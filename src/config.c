/* The player's settings: config.txt beside the program (the launcher starts there). One "name = value" a line,
 * "#" starts a comment, anything not understood is ignored, and without the file everything is as normal. The
 * launcher's Settings screen rewrites the whole file, comments included. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "game.h"

static const char* const scenery_word[3] = { "full", "fewer", "sky" };

static void defaults(Config* c) {
    /* The normal settings put play first: the busiest places lose a layer of scenery and the music costs less. */
    c->background = 1; c->background_button = 0; c->light_music = 1;
    c->sounds = 1; c->music = 1; c->volume = 100; c->fps = TICK_HZ;
}

static void bad_value(const char* name, const char* value, const char* wanted) {
    fprintf(stderr, "kitty: config.txt: %s is %s, not \"%s\"\n", name, wanted, value);
}

static int on_off(const char* name, const char* value, int* out) {
    if (!strcmp(value, "on")) *out = 1;
    else if (!strcmp(value, "off")) *out = 0;
    else { bad_value(name, value, "on or off"); return 0; }
    return 1;
}

static int number(const char* name, const char* value, int lo, int hi, int* out) {
    char* end;
    long v = strtol(value, &end, 10);
    if (end == value || (*end && strcmp(end, "%"))) { bad_value(name, value, "a number"); return 0; }
    *out = v < lo ? lo : v > hi ? hi : (int)v;
    return 1;
}

void config_load(const char* path, Config* c) {
    FILE* f = fopen(path, "r");
    char line[256];
    defaults(c);
    if (!f) return;
    while (fgets(line, sizeof line, f)) {
        char name[64], value[64];
        char* p;
        if ((p = strchr(line, '#')) != NULL) *p = 0;
        for (p = line; *p; p++) *p = (char)(*p == '=' ? ' ' : tolower((unsigned char)*p));
        if (sscanf(line, "%63s %63s", name, value) != 2) continue;
        if (!strcmp(name, "background")) {
            int i;
            for (i = 0; i < 3 && strcmp(value, scenery_word[i]); i++) {}
            if (i < 3) c->background = i;
            else bad_value(name, value, "full, fewer or sky");
        } else if (!strcmp(name, "background_button")) on_off(name, value, &c->background_button);
        else if (!strcmp(name, "sounds")) on_off(name, value, &c->sounds);
        else if (!strcmp(name, "music")) {
            /* "light" and "full" here are what an earlier file called the mixing */
            if (!strcmp(value, "light")) c->light_music = 1;
            else if (!strcmp(value, "full")) c->light_music = 0;
            else on_off(name, value, &c->music);
        } else if (!strcmp(name, "music_mixing")) {
            if (!strcmp(value, "light")) c->light_music = 1;
            else if (!strcmp(value, "full")) c->light_music = 0;
            else bad_value(name, value, "light or full");
        } else if (!strcmp(name, "volume")) number(name, value, 0, 100, &c->volume);
        else if (!strcmp(name, "fps")) {
            int v;
            if (number(name, value, FPS_MIN, FPS_MAX, &v)) c->fps = (v + FPS_STEP / 2) / FPS_STEP * FPS_STEP;
        }
    }
    fclose(f);
}

int config_save(const char* path, const Config* c) {
    char tmp[1024];
    FILE* f;
    int ok;
    snprintf(tmp, sizeof tmp, "%.1000s.tmp", path);
    f = fopen(tmp, "w");
    if (!f) { fprintf(stderr, "kitty: cannot write %s\n", tmp); return -1; }
    fprintf(f,
        "# A Game with a Kitty: settings. The launcher's Settings screen changes these (and rewrites this file);\n"
        "# they can also be edited by hand. Delete the file to get the normal settings back.\n"
        "\n"
        "# Sound effects and music, on or off, and the loudness of both together, 0 to 100.\n"
        "sounds = %s\n"
        "music = %s\n"
        "volume = %d\n"
        "\n"
        "# Game steps (and pictures) a second: %d to %d, in fives. %d is the original, full speed. This is the speed of\n"
        "# the whole game: lower numbers play slower and are easier on the busy places.\n"
        "fps = %d\n"
        "\n"
        "# Scenery behind the first cave and Lake Asgath, the two heaviest places. Only the picture changes.\n"
        "#   full   all of it, as in the original\n"
        "#   fewer  one see-through layer less (normal)\n"
        "#   sky    as little as possible\n"
        "background = %s\n"
        "\n"
        "# The handheld's single processor core mixes the music while it runs the game.\n"
        "#   light  half the work; the music loses a little of its brightness (normal)\n"
        "#   full   mixed at full quality\n"
        "music_mixing = %s\n"
        "\n"
        "# For testing: \"on\" lets L2 step through the three background settings while playing.\n"
        "background_button = %s\n",
        c->sounds ? "on" : "off", c->music ? "on" : "off", c->volume, FPS_MIN, FPS_MAX, TICK_HZ, c->fps,
        scenery_word[c->background], c->light_music ? "light" : "full", c->background_button ? "on" : "off");
    ok = fflush(f) == 0;
    if (ok) fsync(fileno(f));                   /* the handheld may be switched off right afterwards */
    ok = fclose(f) == 0 && ok;
    if (ok) ok = rename(tmp, path) == 0;
    fprintf(stderr, "kitty: settings %s\n", ok ? "saved" : "NOT saved");
    return ok ? 0 : -1;
}
