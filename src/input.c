/* The pad, seen by the game as the keyboard it was written for. */
#include "game.h"
#include "plat.h"
#include <string.h>

static uint8_t now[256], before[256];
static int sel_down, sel_spoiled;

void input_reset(void) {                          /* a new game: nothing is held, nothing was */
    memset(now, 0, sizeof now); memset(before, 0, sizeof before);
    sel_down = sel_spoiled = 0;
}

void input_update(unsigned pad) {
    memcpy(before, now, sizeof now);
    memset(now, 0, sizeof now);
    if (pad & B_LEFT) now[0x25] = 1;
    if (pad & B_UP) now[0x26] = 1;
    if (pad & B_RIGHT) now[0x27] = 1;
    if (pad & B_DOWN) now[0x28] = 1;
    if (pad & (B_A | B_B)) now[0x10] = 1;                        /* Shift: jump, confirm */
    if (pad & (B_X | B_Y | B_L1 | B_R1)) now[0x11] = 1;          /* Control: run, charge */
    /* Escape (back to the menu / leave) acts when SELECT is let go, so that SELECT+START does not trigger it */
    if (pad & B_SELECT) {
        if (!sel_down) { sel_down = 1; sel_spoiled = 0; }
        if (pad & B_START) sel_spoiled = 1;
    } else {
        if (sel_down && !sel_spoiled) now[0x1B] = 1;
        sel_down = 0;
    }
}

int key_down(int vk) { return vk >= 0 && vk < 256 && now[vk]; }
int key_pressed(int vk) { return vk >= 0 && vk < 256 && now[vk] && !before[vk]; }
