/* Draws the level at the game's own 220x201 resolution into an RGB565 buffer. */
#include "game.h"
#include "plat.h"
#include "font.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint16_t* px; int w, h, pitch; } Surf;

static uint16_t rgb_ref(uint32_t c) {            /* Windows colour value: red in the lowest byte */
    unsigned r = c & 255, g = (c >> 8) & 255, b = (c >> 16) & 255;
    return (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3));
}

static void fill(Surf* s, int x, int y, int w, int h, uint16_t c) {
    int i, j;
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > s->w) w = s->w - x;
    if (y + h > s->h) h = s->h - y;
    for (j = 0; j < h; j++) {
        uint16_t* d = s->px + (size_t)(y + j) * s->pitch + x;
        for (i = 0; i < w; i++) d[i] = c;
    }
}

static uint16_t mix(uint16_t a, uint16_t b, int t) {              /* t: 0 = all a, 128 = all b */
    int ar = a >> 11, ag = (a >> 5) & 63, ab = a & 31;
    int br = b >> 11, bg = (b >> 5) & 63, bb = b & 31;
    return (uint16_t)((ar + (br - ar) * t / 128) << 11 | (ag + (bg - ag) * t / 128) << 5 | (ab + (bb - ab) * t / 128));
}

static uint16_t mix(uint16_t a, uint16_t b, int t);

/* a see-through solid colour (the drop shadows on the world map are such boxes) */
static void fill_semi(Surf* s, int x, int y, int w, int h, uint16_t c, int semi) {
    int i, j;
    if (semi <= 0) { fill(s, x, y, w, h, c); return; }
    if (semi >= 128) return;
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > s->w) w = s->w - x;
    if (y + h > s->h) h = s->h - y;
    for (j = 0; j < h; j++) {
        uint16_t* d = s->px + (size_t)(y + j) * s->pitch + x;
        for (i = 0; i < w; i++) d[i] = mix(c, d[i], semi);
    }
}

#ifdef KITTY_TEST
unsigned long g_pixels;       /* picture area handled, for the load report */
#endif

/* the part of an image from (0,0) to (cw,ch) at x,y; masked = black is see-through; semi 0..128 */
static void blit_ink(Surf* s, const Image* im, int x, int y, int cw, int ch, int masked, int semi, uint16_t flip) {
    int x0 = x < 0 ? -x : 0, y0 = y < 0 ? -y : 0, x1, y1, i, j;
    if (!im->w || semi >= 128) return;
    if (cw > im->w) cw = im->w;
    if (ch > im->h) ch = im->h;
    x1 = x + cw > s->w ? s->w - x : cw;
    y1 = y + ch > s->h ? s->h - y : ch;
#ifdef KITTY_TEST
    if (x1 > x0 && y1 > y0) g_pixels += (unsigned long)(x1 - x0) * (unsigned long)(y1 - y0);
#endif
    for (j = y0; j < y1; j++) {
        const uint16_t* p = im->px + (size_t)j * im->w;
        const uint8_t* m = im->mask + (size_t)j * im->w;
        uint16_t* d = s->px + (size_t)(y + j) * s->pitch + x;
        if (!semi && !flip) {                      /* plain pixels: copied a stretch at a time */
            uint32_t k;
            if (!masked || im->opaque) { if (x1 > x0) memcpy(d + x0, p + x0, (size_t)(x1 - x0) * 2); continue; }
            for (k = im->run_row[j]; k < im->run_row[j + 1]; k++) {
                int a = im->runs[k].x, b = a + im->runs[k].len;
                if (a >= x1) break;
                if (a < x0) a = x0;
                if (b > x1) b = x1;
                if (b - a >= 8) memcpy(d + a, p + a, (size_t)(b - a) * 2);
                else for (; a < b; a++) d[a] = p[a];
            }
            continue;
        }
        for (i = x0; i < x1; i++)
            if (!masked || m[i]) d[i] = semi ? mix(p[i] ^ flip, d[i], semi) : p[i] ^ flip;
    }
}

static void blit(Surf* s, const Image* im, int x, int y, int cw, int ch, int masked, int semi) {
    blit_ink(s, im, x, y, cw, ch, masked, semi, 0);
}

static void tile(Surf* s, const Image* im, int x, int y, int w, int h, int masked, int semi) {
    int ox, oy, sx = 0, sy = 0;
    if (!im->w || !im->h) return;
    if (x + w <= 0 || y + h <= 0 || x >= s->w || y >= s->h) return;
    if (x < 0) sx = (-x / im->w) * im->w;
    if (y < 0) sy = (-y / im->h) * im->h;
    for (oy = sy; oy < h && y + oy < s->h; oy += im->h)
        for (ox = sx; ox < w && x + ox < s->w; ox += im->w)
            blit(s, im, x + ox, y + oy, w - ox, h - oy, masked, semi);
}

static void draw_backdrop(Surf* s, const Object* o, int x, int y) {
    int masked = (o->inkflags & 0x1000) != 0;
    int semi = o->ink == 1 ? (o->inkamount > 128 ? 128 : o->inkamount) : 0;
    if (o->type == OT_BACKDROP) {
        if (o->image >= 0 && o->image < MAX_IMAGES) {
            const Image* im = &A.img[o->image];
            blit(s, im, x, y, im->w, im->h, masked, semi);
        }
        return;
    }
    if (o->fill == 3) {
        if (o->image >= 0 && o->image < MAX_IMAGES) tile(s, &A.img[o->image], x, y, o->w, o->h, masked, semi);
    } else if (o->fill == 1) fill_semi(s, x, y, o->w, o->h, rgb_ref(o->color1), semi);
}

static const Glyph* glyph(int face, unsigned ch) { return &font_glyphs[face >= 0 && face < 3 ? face : 0][ch >= 32 && ch < 127 ? ch - 32 : '?' - 32]; }

static int text_width(int bold, const char* t, int n) {
    int i, w = 0;
    for (i = 0; i < n; i++) w += glyph(bold, (unsigned char)t[i])->adv;
    return w;
}

/* How wide a character counts when choosing where to break a line: as wide as it is drawn. */
static int wrap_width(int face, unsigned ch) {
#ifdef KITTY_TEST
    /* The original under Wine measures with a narrower face (regular, 10 pixels) than the bold one the dialogue is
     * drawn in, so words run past the box and get cut off. The picture comparisons can ask for the same. */
    static int wine = -1;
    if (wine < 0) wine = getenv("KITTY_WINE_WRAP") != NULL;
    if (wine) return font_wrap_adv[ch >= 32 && ch < 127 ? ch - 32 : '?' - 32];
#endif
    return glyph(face, ch)->adv;
}

/* A text object: lines are broken between words so that each word stays inside the box, then drawn with the
 * object's own font and cut off at the box's sides. */
static void draw_text(Surf* s, int x, int y, int w, int h, const char* t, int face, uint16_t color) {
    int cx = 0, cy = 0, measured = 0, spaces = 0;
    while (*t) {
        int i, n = 0, word = 0;
        if (*t == '\r') { t++; continue; }
        if (*t == '\n') { cx = measured = spaces = 0; cy += FONT_H; t++; continue; }
        if (*t == ' ') { cx += glyph(face, ' ')->adv; spaces += wrap_width(face, ' '); t++; continue; }
        while (t[n] && t[n] != ' ' && t[n] != '\r' && t[n] != '\n') word += wrap_width(face, (unsigned char)t[n++]);
        if (measured > 0 && measured + spaces + word > w) { cx = measured = 0; spaces = 0; cy += FONT_H; }
        measured += spaces + word;
        spaces = 0;
        if (cy >= h) return;
        for (i = 0; i < n; i++) {
            const Glyph* g = glyph(face, (unsigned char)t[i]);
            int px, py;
            for (py = 0; py < g->h; py++)
                for (px = 0; px < g->w; px++)
                    if ((g->rows[py] >> px) & 1) {
                        int rx = cx + g->bx + px, ry = cy + g->top + py, dx = x + rx, dy = y + ry;
                        /* cut off at the box's sides only: letter tails may hang below it, as in the original */
                        if (rx < w && dx >= 0 && dy >= 0 && dx < s->w && dy < s->h) s->px[(size_t)dy * s->pitch + dx] = color;
                    }
            cx += g->adv;
        }
        t += n;
    }
}

/* A player's choice, not the original's: the see-through scenery layers of the two heaviest screens can be left
 * out to save drawing time. Only the picture changes; nothing in the game reads these objects. */
static int scenery_level;

void render_set_scenery(int level) { scenery_level = level; }

static int scenery_left_out(int id) {
    if (!scenery_level) return 0;
    if (G.frame == 5) return id == 444 || (id == 443 && scenery_level == 2);     /* first cave: the two trunk layers */
    if (G.frame == 8) return id == 506;                                          /* the lake: its trunk layer */
    return 0;
}

/* The title menu with its third entry. To fit it between the logo and the grass the whole menu sits a little
 * higher than in the original, and its box (level scenery, 20 pixel tiles) is one row taller. */
#define MENU_LIFT 7
#define MENU_ROW 13

static int menu_box_tile(const Placed* p) { return G.frame == 0 && p->obj >= 43 && p->obj <= 49 && p->x >= 70 && p->x <= 130 && (p->y == 131 || p->y == 151); }

/* "Exit", drawn for the port in the manner of the menu's own lettering: white, two pixel strokes, with the same
 * dark edge. Nothing here is taken from the game. */
static void draw_exit_entry(Surf* s, int x, int y) {
    static const char* const art[9] = {
        "oooooo..........oo......",
        "oo..............oo..oo..",
        "oo..................oo..",
        "oo......oo..oo..oo..oooo",
        "ooooo...oo..oo..oo..oo..",
        "oo.......oooo...oo..oo..",
        "oo........oo....oo..oo..",
        "oo.......oooo...oo..oo..",
        "oooooo..oo..oo..oo...ooo",
    };
    int px, py, dx, dy, w = 24;
    for (py = -1; py <= 9; py++)
        for (px = -1; px <= w; px++) {
            int white = py >= 0 && py < 9 && px >= 0 && px < w && art[py][px] == 'o', edge = 0, ox = x + px, oy = y + py;
            if (!white)
                for (dy = -1; dy <= 1; dy++)
                    for (dx = -1; dx <= 1; dx++)
                        if (py + dy >= 0 && py + dy < 9 && px + dx >= 0 && px + dx < w && art[py + dy][px + dx] == 'o') edge = 1;
            if ((white || edge) && ox >= 0 && oy >= 0 && ox < s->w && oy < s->h) s->px[(size_t)oy * s->pitch + ox] = white ? 0xffff : 0x0800;
        }
}

static void draw_inst(Surf* s, const Inst* in) {
    const Object* o = in->o;
    /* the background boxes are not sprites: like a counter's value, they show where they are now (checked on
     * the rising bubbles of the lake level) */
    int live = in->o->ext == EXT_BOX;
    int sx = (live ? ifloor(in->x) : in->shown_x) - G.view_x, sy = (live ? ifloor(in->y) : in->shown_y) - G.view_y;
    if (!in->shown) return;                      /* created during this tick's events: seen from the next one */
    if (live && scenery_left_out(o->id)) return;
    if (G.frame == 0 && (o->id == MENU_TEXT_OBJECT || o->id == MENU_CURSOR_OBJECT)) {
        sy -= MENU_LIFT;
        if (o->id == MENU_CURSOR_OBJECT && menu_on_exit()) sy += 2 * MENU_ROW;     /* the game left it on "New" */
        if (o->id == MENU_TEXT_OBJECT && in->visible) draw_exit_entry(s, sx + 4, sy + 28);
    }
    if (!in->visible || (in->flash_ms > 0 && in->flash_on)) return;
    if (o->type == OT_ACTIVE) {
        if (in->shown_image >= 0) {
            const Image* im = &A.img[in->shown_image];
            /* ink 2 is "invert": the death animation flashes with it */
            blit_ink(s, im, sx - im->hx, sy - im->hy, im->w, im->h, 1, in->semi, in->ink == 2 ? 0xffff : 0);
        }
    } else if (o->type == OT_STRING) {
        if (in->text_shown) draw_text(s, sx, sy, o->w > 0 ? o->w : s->w, o->h > 0 ? o->h : FONT_H, in->text,
                                      o->text_font >= 0 && o->text_font < MAX_FONTS ? A.font_face[o->text_font] : 0, rgb_ref(o->text_color));
    } else if (o->type == OT_COUNTER) {
        /* digit pictures 0-9, minus; the object's position is the bottom right corner */
        if (o->display == 1 && o->ndigits >= 10) {
            char num[16];
            int i, n = snprintf(num, sizeof num, "%d", in->value), x = sx;
            for (i = n - 1; i >= 0; i--) {
                int g = num[i] == '-' ? 10 : num[i] - '0';
                const Image* im;
                if (g >= o->ndigits || o->digits[g] >= MAX_IMAGES) continue;
                im = &A.img[o->digits[g]];
                x -= im->w;
                blit(s, im, x, sy - im->h, im->w, im->h, 1, in->semi);
            }
        } else if ((o->display == 2 || o->display == 3) && in->maxv > in->minv) {
            /* a bar: its position is the top left corner */
            int len = o->display == 3 ? o->w : o->h;
            int fill_len = (int)((long long)len * (in->value - in->minv) / (in->maxv - in->minv));
            if (o->display == 3) fill(s, sx + (o->bar_reverse ? len - fill_len : 0), sy, fill_len, o->h, rgb_ref(o->bar_color));
            else fill(s, sx, sy + (o->bar_reverse ? 0 : len - fill_len), o->w, fill_len, rgb_ref(o->bar_color));
        }
    } else if (o->type == OT_LIVES) {
        if (o->display == 4 && o->ndigits >= 1 && o->digits[0] < MAX_IMAGES) {
            const Image* im = &A.img[o->digits[0]];
            int i, n = G.lives > 20 ? 20 : G.lives;
            /* one picture per life, its top left corner at the position (the picture's own offset is not used) */
            for (i = 0; i < n; i++) blit(s, im, sx + i * im->w, sy, im->w, im->h, 1, in->semi);
        }
    } else if (o->ext == EXT_BOX) {
        if (o->box_image >= 0 && o->box_image < MAX_IMAGES) tile(s, &A.img[o->box_image], sx, sy, o->box_w, o->box_h, 1, in->semi);
    }
}

void render_frame(uint16_t* fb, int w, int h, int pitch) {
    Surf s = { fb, w, h, pitch };
    const Frame* f = &A.frame[G.frame];
    int i;
    fill(&s, 0, 0, w, h, rgb_ref(f->bg));
    /* The background layer, in placement order: the level's tiles and the scrolling "background system boxes"
     * (the skies), which belong to that layer even though events move them. */
    {
        static const Inst* box_at[20000];
        for (i = 0; i < G.ndraw; i++)
            if (G.draw[i]->o->ext == EXT_BOX && G.draw[i]->placed >= 0 && G.draw[i]->placed < 20000)
                box_at[G.draw[i]->placed] = G.draw[i];
        for (i = 0; i < f->nplaced && i < 20000; i++) {
            const Placed* p = &f->placed[i];
            const Object* o = &A.obj[p->obj];
            int bw, bh;
            if (!o->used || p->link) continue;
            if (o->ext == EXT_BOX) {
                if (box_at[i] && !box_at[i]->dead) draw_inst(&s, box_at[i]);
                box_at[i] = NULL;
                continue;
            }
            if (o->type > OT_BACKDROP) continue;
            if (o->type == OT_QUICKBACK) { bw = o->w; bh = o->h; }
            else { bw = o->image < MAX_IMAGES ? A.img[o->image].w : 0; bh = o->image < MAX_IMAGES ? A.img[o->image].h : 0; }
            if (p->x - G.view_x >= w || p->y - G.view_y >= h || p->x - G.view_x + bw <= 0 || p->y - G.view_y + bh <= 0) continue;
            draw_backdrop(&s, o, p->x - G.view_x, p->y - G.view_y);
        }
    }
    for (i = 0; i < G.ndraw; i++) if (!G.draw[i]->dead && G.draw[i]->o->ext != EXT_BOX) draw_inst(&s, G.draw[i]);
}

static void centered(Surf* s, const char* line, int len, int y, uint16_t color) {
    char buf[96];
    snprintf(buf, sizeof buf, "%.*s", len, line);
    /* the box is made wide enough that the line is never broken */
    draw_text(s, (s->w - text_width(0, buf, (int)strlen(buf))) / 2, y, 4 * s->w, FONT_H, buf, 0, color);
}

void render_message(uint16_t* fb, int w, int h, int pitch, const char* msg) {
    Surf s = { fb, w, h, pitch };
    int lines = 1, y;
    const char* p;
    for (p = msg; *p; p++) lines += *p == '\n';
    fill(&s, 0, 0, w, h, 0x0008);
    y = (h - (lines + 2) * (FONT_H + 2)) / 2;
    for (p = msg; *p; y += FONT_H + 2) {
        int n = (int)strcspn(p, "\n");
        centered(&s, p, n, y, 0xffff);
        p += n;
        if (*p == '\n') p++;
    }
    centered(&s, "Press any button to exit", 24, y + FONT_H, 0xffe0);
}

/* a line of text under the status bar, over the running game (clear of the floor and platforms) */
void render_notice(uint16_t* fb, int w, int h, int pitch, const char* msg) {
    Surf s = { fb, w, h, pitch };
    fill(&s, 0, 24, w, FONT_H + 4, 0x0000);
    centered(&s, msg, (int)strlen(msg), 26, 0xffff);
}

/* The launcher's screens: the title screen's own sky (from the player's data), dimmed, with a panel of lines in
 * the game's text face. items may carry values (shown on the right); text is the help or message underneath. */
void render_launcher(uint16_t* fb, const char* title, const char* const* items, const char* const* values, int n, int at, const char* text) {
    Surf s = { fb, SCR_W, SCR_H, SCR_W };
    int i, y, sky = A.obj[20].used && A.obj[20].ext == EXT_BOX ? A.obj[20].box_image : -1;
    int row = n > 4 ? 13 : 18, top = n > 4 ? 30 : 40;
    fill(&s, 0, 0, SCR_W, SCR_H, 0x19cc);
    if (sky >= 0 && sky < MAX_IMAGES) tile(&s, &A.img[sky], 0, 0, SCR_W, SCR_H, 0, 0);
    for (i = 0; i < SCR_W * SCR_H; i++) fb[i] = (uint16_t)((fb[i] >> 1) & 0x7bef);
    fill_semi(&s, 8, 8, SCR_W - 16, SCR_H - 16, 0x0008, 32);
    draw_text(&s, (SCR_W - text_width(1, title, (int)strlen(title))) / 2, 14, 4 * SCR_W, FONT_H, title, 1, 0xffe0);
    for (i = 0, y = top; i < n; i++, y += row) {
        uint16_t colour = i == at ? 0xffff : 0xbdf7;
        int bold = i == at;
        if (i == at) fill_semi(&s, 14, y - 2, SCR_W - 28, FONT_H + 3, 0x3c9f, 40);
        if (values) {
            draw_text(&s, 26, y, 4 * SCR_W, FONT_H, items[i], bold, colour);
            if (values[i][0]) draw_text(&s, SCR_W - 26 - text_width(bold, values[i], (int)strlen(values[i])), y, 4 * SCR_W, FONT_H, values[i], bold, colour);
        } else draw_text(&s, (SCR_W - text_width(bold, items[i], (int)strlen(items[i]))) / 2, y, 4 * SCR_W, FONT_H, items[i], bold, colour);
        if (i == at) draw_text(&s, 17, y, 4 * SCR_W, FONT_H, ">", 1, 0xffe0);
    }
    if (!values && items) {                          /* the first screen says whose game this is */
        static const char* const credit[3] = { "A game by Bernie", "Fallen Angel Industries", "Music by Sean Cameron" };
        for (i = 0; i < 3; i++)
            draw_text(&s, (SCR_W - text_width(0, credit[i], (int)strlen(credit[i]))) / 2, 110 + i * (FONT_H + 2), 4 * SCR_W, FONT_H, credit[i], 0, 0xff30);
    }
    if (text) draw_text(&s, 18, !n ? top + 8 : values ? SCR_H - 52 : SCR_H - 30, SCR_W - 36, n ? 4 * FONT_H : 9 * FONT_H, text, 0, n ? 0xe73c : 0xffff);
}

void render_pause(uint16_t* fb, int w, int h, int pitch) {
    Surf s = { fb, w, h, pitch };
    int i, j;
    for (j = 0; j < h; j++) for (i = 0; i < w; i++) fb[(size_t)j * pitch + i] = (uint16_t)((fb[(size_t)j * pitch + i] >> 1) & 0x7bef);
    centered(&s, "PAUSED", 6, h / 2 - 16, 0xffff);
    centered(&s, "START to continue", 17, h / 2 + 2, 0xffe0);
}
