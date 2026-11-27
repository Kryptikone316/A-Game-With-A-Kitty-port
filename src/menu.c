/* A third entry on the title menu: "Exit". The original ran in a window and could be closed there; the handheld
 * has no such thing. New and Load stay the game's own: it keeps the cursor on one of the two with flag 0 of the
 * cursor object and moves it on Up and Down. On the title screen the port takes Up and Down itself, steps through
 * the three entries, sets that flag for the first two, and keeps the jump keys from the game while the cursor is
 * on Exit. render.c draws the extra entry and makes room for it. */
#include "game.h"
#include "plat.h"

#define TITLE_FRAME 0
#define MENU_READY_GLOBAL 5       /* the game sets it to 1 when the title has faded in and the menu takes keys */

static int on_exit_entry;
static unsigned held;

int menu_on_exit(void) { return G.frame == TITLE_FRAME && on_exit_entry; }

static Inst* cursor(void) {
    const InstList* l = &G.by_obj[MENU_CURSOR_OBJECT];
    return l->n ? l->v[0] : NULL;
}

/* Takes the pad as read; returns what the game may see. *leave is set when Exit is chosen. */
unsigned menu_filter(unsigned pad, int* leave) {
    unsigned fresh = pad & ~held;
    Inst* c;
    int at;
    held = pad;
    c = G.frame == TITLE_FRAME ? cursor() : NULL;
    if (!c || G.global[MENU_READY_GLOBAL] != 1) { on_exit_entry = 0; return pad; }
    at = on_exit_entry ? 2 : (int)(c->flags & 1);
    if (fresh & B_DOWN) at = (at + 1) % 3;
    if (fresh & B_UP) at = (at + 2) % 3;
    on_exit_entry = at == 2;
    c->flags = (c->flags & ~1u) | (at == 1);
    pad &= ~(unsigned)(B_UP | B_DOWN);
    if (on_exit_entry) {
        if (fresh & (B_A | B_B)) *leave = 1;
        pad &= ~(unsigned)(B_A | B_B);
    }
    return pad;
}
