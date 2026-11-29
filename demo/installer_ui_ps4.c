/* Controller-driven PS4 first-run installer. It uses the game's existing
 * VideoOut buffers as a temporary scanout target, with an original compact
 * bitmap font so setup works before any ROM assets are installed. */
#include "installer_ui_ps4.h"

#include <_kernel.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    UI_WIDTH = 1920,
    UI_HEIGHT = 1080,
    UI_VISIBLE_ROWS = 8,
    UI_ROW_HEIGHT = 88,
    UI_FONT_WIDTH = 5,
    UI_FONT_HEIGHT = 7,
    UI_FONT_ADVANCE = 6,
    UI_LINE_ADVANCE = 9,
    UI_FILE_CAPACITY = 512
};

typedef struct UiGlyph {
    char c;
    unsigned char row[UI_FONT_HEIGHT];
} UiGlyph;

/* Original 5x7 glyphs, drawn directly into the temporary VideoOut surface. */
static const UiGlyph g_font[] = {
    {' ', {0,0,0,0,0,0,0}},
    {'A', {14,17,17,31,17,17,17}}, {'B', {30,17,17,30,17,17,30}},
    {'C', {14,17,16,16,16,17,14}}, {'D', {30,17,17,17,17,17,30}},
    {'E', {31,16,16,30,16,16,31}}, {'F', {31,16,16,30,16,16,16}},
    {'G', {14,17,16,23,17,17,15}}, {'H', {17,17,17,31,17,17,17}},
    {'I', {14,4,4,4,4,4,14}}, {'J', {7,2,2,2,18,18,12}},
    {'K', {17,18,20,24,20,18,17}}, {'L', {16,16,16,16,16,16,31}},
    {'M', {17,27,21,21,17,17,17}}, {'N', {17,25,21,19,17,17,17}},
    {'O', {14,17,17,17,17,17,14}}, {'P', {30,17,17,30,16,16,16}},
    {'Q', {14,17,17,17,21,18,13}}, {'R', {30,17,17,30,20,18,17}},
    {'S', {15,16,16,14,1,1,30}}, {'T', {31,4,4,4,4,4,4}},
    {'U', {17,17,17,17,17,17,14}}, {'V', {17,17,17,17,17,10,4}},
    {'W', {17,17,17,21,21,21,10}}, {'X', {17,17,10,4,10,17,17}},
    {'Y', {17,17,10,4,4,4,4}}, {'Z', {31,1,2,4,8,16,31}},
    {'a', {0,0,14,1,15,17,15}}, {'b', {16,16,30,17,17,17,30}},
    {'c', {0,0,14,17,16,17,14}}, {'d', {1,1,15,17,17,17,15}},
    {'e', {0,0,14,17,31,16,14}}, {'f', {6,9,8,28,8,8,8}},
    {'g', {0,0,15,17,15,1,14}}, {'h', {16,16,30,17,17,17,17}},
    {'i', {4,0,12,4,4,4,14}}, {'j', {2,0,6,2,2,18,12}},
    {'k', {16,16,18,20,24,20,18}}, {'l', {12,4,4,4,4,4,14}},
    {'m', {0,0,26,21,21,21,21}}, {'n', {0,0,30,17,17,17,17}},
    {'o', {0,0,14,17,17,17,14}}, {'p', {0,0,30,17,30,16,16}},
    {'q', {0,0,15,17,15,1,1}}, {'r', {0,0,22,25,16,16,16}},
    {'s', {0,0,15,16,14,1,30}}, {'t', {8,8,28,8,8,9,6}},
    {'u', {0,0,17,17,17,19,13}}, {'v', {0,0,17,17,17,10,4}},
    {'w', {0,0,17,17,21,21,10}}, {'x', {0,0,17,10,4,10,17}},
    {'y', {0,0,17,17,15,1,14}}, {'z', {0,0,31,2,4,8,31}},
    {'0', {14,17,19,21,25,17,14}}, {'1', {4,12,4,4,4,4,14}},
    {'2', {14,17,1,2,4,8,31}}, {'3', {30,1,1,14,1,1,30}},
    {'4', {2,6,10,18,31,2,2}}, {'5', {31,16,16,30,1,1,30}},
    {'6', {14,16,16,30,17,17,14}}, {'7', {31,1,2,4,8,8,8}},
    {'8', {14,17,17,14,17,17,14}}, {'9', {14,17,17,15,1,1,14}},
    {'.', {0,0,0,0,0,12,12}}, {',', {0,0,0,0,4,4,8}},
    {':', {0,12,12,0,12,12,0}}, {';', {0,12,12,0,4,4,8}},
    {'-', {0,0,0,31,0,0,0}}, {'_', {0,0,0,0,0,0,31}},
    {'/', {1,2,2,4,8,8,16}}, {'\\', {16,8,8,4,2,2,1}},
    {':', {0,12,12,0,12,12,0}}, {'+', {0,4,4,31,4,4,0}},
    {'=', {0,0,31,0,31,0,0}}, {'(', {2,4,8,8,8,4,2}},
    {')', {8,4,2,2,2,4,8}}, {'[', {14,8,8,8,8,8,14}},
    {']', {14,2,2,2,2,2,14}}, {'<', {2,4,8,16,8,4,2}},
    {'>', {8,4,2,1,2,4,8}}, {'?', {14,17,1,2,4,0,4}},
    {'!', {4,4,4,4,4,0,4}}, {'#', {10,31,10,10,31,10,0}},
    {'%', {17,2,4,8,17,0,0}}, {'&', {12,18,20,8,21,18,13}},
    {'*', {0,21,14,31,14,21,0}}, {'@', {14,17,23,21,23,16,14}},
    {'\'', {4,4,8,0,0,0,0}}, {'"', {10,10,20,0,0,0,0}},
    {'|', {4,4,4,4,4,4,4}}, {'~', {0,0,9,22,0,0,0}}
};

typedef struct UiCanvas {
    uint32_t *pixels;
    uint32_t pitch;
} UiCanvas;

typedef struct UiEvent {
    int move;
    int cross;
    int circle;
    int square;
    int triangle;
    int left_shoulder;
    int right_shoulder;
} UiEvent;

typedef enum InstallerState {
    INSTALLER_PLATFORM_INITIALIZATION,
    INSTALLER_STORAGE_DISCOVERY,
    INSTALLER_GAME_SELECTION,
    INSTALLER_FILE_BROWSING,
    INSTALLER_FILE_SELECTION,
    INSTALLER_CONFIRMATION,
    INSTALLER_ROM_VERIFICATION,
    INSTALLER_COMPATIBILITY_CHECK,
    INSTALLER_STORAGE_CHECK,
    INSTALLER_EXTRACTION,
    INSTALLER_DATA_VALIDATION,
    INSTALLER_FINALIZATION,
    INSTALLER_SUCCESS,
    INSTALLER_RECOVERABLE_ERROR,
    INSTALLER_CANCELLATION,
    INSTALLER_GAME_STARTUP,
    INSTALLER_EXIT
} InstallerState;

typedef struct InstallerUi {
    EidosPs4Video *video;
    EidosPs4Input *input;
    InstallerState state;
    uint32_t previous;
    int repeat_direction;
    unsigned repeat_ticks;
    unsigned frames;
} InstallerUi;

typedef struct InstallProgress {
    InstallerUi *ui;
    const BwPs4RomEntry *entry;
    const char *destination;
    unsigned last_percent;
    int had_progress;
    int cancelled;
} InstallProgress;

#define UI_BG       0xFF111923u
#define UI_PANEL    0xFF1A2634u
#define UI_SELECTED 0xFF23476Au
#define UI_TEXT     0xFFF1F4F6u
#define UI_MUTED    0xFF9FB0BEu
#define UI_ACCENT   0xFF57B4E5u
#define UI_WARN     0xFFFFC66Du
#define UI_ERROR    0xFFFF8888u

static const UiGlyph *glyph_of(char c)
{
    size_t i;
    char upper = c >= 'a' && c <= 'z' ? (char)(c - 'a' + 'A') : c;
    for (i = 0; i < sizeof(g_font) / sizeof(g_font[0]); ++i) {
        if (g_font[i].c == c) return &g_font[i];
    }
    for (i = 0; i < sizeof(g_font) / sizeof(g_font[0]); ++i) {
        if (g_font[i].c == upper) return &g_font[i];
    }
    return NULL;
}

static int utf8_codepoint(const unsigned char *s, size_t remain,
                          uint32_t *codepoint, size_t *length)
{
    if (remain == 0) return -1;
    if (s[0] < 0x80) {
        *codepoint = s[0]; *length = 1; return 0;
    }
    if (s[0] >= 0xC2 && s[0] <= 0xDF && remain >= 2 &&
        (s[1] & 0xC0) == 0x80) {
        *codepoint = ((uint32_t)(s[0] & 0x1F) << 6) | (s[1] & 0x3F);
        *length = 2; return 0;
    }
    if (s[0] >= 0xE0 && s[0] <= 0xEF && remain >= 3 &&
        (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80 &&
        !(s[0] == 0xE0 && s[1] < 0xA0) &&
        !(s[0] == 0xED && s[1] >= 0xA0)) {
        *codepoint = ((uint32_t)(s[0] & 0x0F) << 12) |
                     ((uint32_t)(s[1] & 0x3F) << 6) | (s[2] & 0x3F);
        *length = 3; return 0;
    }
    if (s[0] >= 0xF0 && s[0] <= 0xF4 && remain >= 4 &&
        (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80 &&
        (s[3] & 0xC0) == 0x80 &&
        !(s[0] == 0xF0 && s[1] < 0x90) &&
        !(s[0] == 0xF4 && s[1] >= 0x90)) {
        *codepoint = ((uint32_t)(s[0] & 7) << 18) |
                     ((uint32_t)(s[1] & 0x3F) << 12) |
                     ((uint32_t)(s[2] & 0x3F) << 6) | (s[3] & 0x3F);
        *length = 4; return 0;
    }
    *codepoint = s[0]; *length = 1;
    return -1;
}

/* The display font is intentionally original and compact. For names outside
 * its Latin glyph set, show an unambiguous Unicode code-point escape instead
 * of dropping or silently replacing filename bytes. */
static void utf8_ascii(const char *input, char *output, size_t capacity)
{
    const unsigned char *p = (const unsigned char *)input;
    size_t used = 0, remaining = strlen(input);

    if (capacity == 0) return;
    while (remaining > 0 && used + 1 < capacity) {
        uint32_t cp;
        size_t length;
        char escaped[16];
        size_t add, i;

        if (utf8_codepoint(p, remaining, &cp, &length) == 0 && cp < 0x80) {
            output[used++] = (char)cp;
            p += length; remaining -= length;
            continue;
        }
        if (cp <= 0xFF) {
            (void)snprintf(escaped, sizeof(escaped), "<%02X>", (unsigned)cp);
        } else if (cp <= 0xFFFF) {
            (void)snprintf(escaped, sizeof(escaped), "<U+%04X>", (unsigned)cp);
        } else {
            (void)snprintf(escaped, sizeof(escaped), "<U+%06X>", (unsigned)cp);
        }
        add = strlen(escaped);
        if (add > capacity - used - 1) break;
        for (i = 0; i < add; ++i) output[used++] = escaped[i];
        p += length; remaining -= length;
    }
    output[used] = '\0';
}

static void pixel(UiCanvas *canvas, int x, int y, uint32_t color)
{
    if (x >= 0 && x < UI_WIDTH && y >= 0 && y < UI_HEIGHT) {
        canvas->pixels[(size_t)y * canvas->pitch + (size_t)x] = color;
    }
}

static void rect(UiCanvas *canvas, int x, int y, int w, int h, uint32_t color)
{
    int row, col;
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > UI_WIDTH) w = UI_WIDTH - x;
    if (y + h > UI_HEIGHT) h = UI_HEIGHT - y;
    if (w <= 0 || h <= 0) return;
    for (row = 0; row < h; ++row) {
        uint32_t *dst = canvas->pixels + (size_t)(y + row) * canvas->pitch + x;
        for (col = 0; col < w; ++col) dst[col] = color;
    }
}

static void glyph(UiCanvas *canvas, int x, int y, char ch, int scale,
                  uint32_t color)
{
    const UiGlyph *g = glyph_of(ch);
    int row, col, sy, sx;
    if (g == NULL) g = glyph_of('?');
    for (row = 0; row < UI_FONT_HEIGHT; ++row) {
        for (col = 0; col < UI_FONT_WIDTH; ++col) {
            if ((g->row[row] & (1u << (UI_FONT_WIDTH - 1 - col))) == 0) continue;
            for (sy = 0; sy < scale; ++sy)
                for (sx = 0; sx < scale; ++sx)
                    pixel(canvas, x + col * scale + sx,
                          y + row * scale + sy, color);
        }
    }
}

static void text(UiCanvas *canvas, int x, int y, const char *s, int scale,
                 uint32_t color)
{
    char ascii[4096];
    size_t i;
    int origin = x;

    utf8_ascii(s != NULL ? s : "", ascii, sizeof(ascii));
    for (i = 0; ascii[i] != '\0'; ++i) {
        if (ascii[i] == '\n') {
            x = origin;
            y += UI_LINE_ADVANCE * scale;
        } else {
            glyph(canvas, x, y, ascii[i], scale, color);
            x += UI_FONT_ADVANCE * scale;
        }
    }
}

static int draw_begin(InstallerUi *ui, UiCanvas *canvas)
{
    void *pixels = NULL;
    int result = eidos_ps4_video_begin_frame(ui->video, &pixels, &canvas->pitch);
    if (result < 0 || pixels == NULL || canvas->pitch < UI_WIDTH) return -1;
    canvas->pixels = pixels;
    rect(canvas, 0, 0, UI_WIDTH, UI_HEIGHT, UI_BG);
    rect(canvas, 0, 0, UI_WIDTH, 132, UI_PANEL);
    rect(canvas, 0, 128, UI_WIDTH, 4, UI_ACCENT);
    return 0;
}

static int draw_end(InstallerUi *ui)
{
    return eidos_ps4_video_present(ui->video);
}

static void heading(UiCanvas *c, const char *title, const char *subtitle)
{
    text(c, 72, 34, title, 5, UI_TEXT);
    text(c, 76, 94, subtitle, 2, UI_MUTED);
}

static void footer(UiCanvas *c, const char *message, int connected)
{
    rect(c, 0, 974, UI_WIDTH, 106, UI_PANEL);
    text(c, 72, 996, message, 2, UI_TEXT);
    text(c, 72, 1036, connected ? "CONTROLLER CONNECTED" :
         "CONNECT A DUALSHOCK 4 TO CONTINUE", 2,
         connected ? UI_MUTED : UI_WARN);
}

static void draw_wrapped(UiCanvas *c, int x, int y, const char *s, int scale,
                         int max_pixels, uint32_t color)
{
    char ascii[4096];
    size_t i;
    int start_x = x;
    const int max_cols = max_pixels / (UI_FONT_ADVANCE * scale);
    int column = 0;

    utf8_ascii(s != NULL ? s : "", ascii, sizeof(ascii));
    for (i = 0; ascii[i] != '\0'; ++i) {
        if (ascii[i] == '\n' || column >= max_cols) {
            x = start_x;
            y += UI_LINE_ADVANCE * scale;
            column = 0;
            if (ascii[i] == '\n') continue;
        }
        glyph(c, x, y, ascii[i], scale, color);
        x += UI_FONT_ADVANCE * scale;
        column++;
    }
}

static void draw_row_name(UiCanvas *c, int x, int y, const char *name)
{
    char ascii[4096];
    size_t i = 0;
    int line = 0, column = 0;
    const int max_columns = 136;
    utf8_ascii(name != NULL ? name : "", ascii, sizeof(ascii));
    while (ascii[i] != '\0' && line < 2) {
        if (column == max_columns) {
            if (line == 1) {
                glyph(c, x + (max_columns - 3) * UI_FONT_ADVANCE * 2,
                      y + line * 18, '.', 2, UI_TEXT);
                glyph(c, x + (max_columns - 2) * UI_FONT_ADVANCE * 2,
                      y + line * 18, '.', 2, UI_TEXT);
                glyph(c, x + (max_columns - 1) * UI_FONT_ADVANCE * 2,
                      y + line * 18, '.', 2, UI_TEXT);
                break;
            }
            line++;
            column = 0;
        }
        glyph(c, x + column * UI_FONT_ADVANCE * 2, y + line * 18,
              ascii[i++], 2, UI_TEXT);
        column++;
    }
    if (ascii[i] != '\0' && line == 0) {
        /* The confirmation screen shows the selected candidate separately. */
        const int dot_x = x + (max_columns - 3) * UI_FONT_ADVANCE * 2;
        glyph(c, dot_x, y + line * 18, '.', 2, UI_TEXT);
        glyph(c, dot_x + 12, y + line * 18, '.', 2, UI_TEXT);
        glyph(c, dot_x + 24, y + line * 18, '.', 2, UI_TEXT);
    }
}

static void ui_poll(InstallerUi *ui, UiEvent *event)
{
    uint32_t buttons = 0, edges;
    int direction = 0;
    memset(event, 0, sizeof(*event));
    if (eidos_ps4_input_poll(ui->input, &buttons) < 0) buttons = 0;
    edges = buttons & ~ui->previous;
    event->cross = (edges & EIDOS_PAD_A) != 0;
    event->circle = (edges & EIDOS_PAD_B) != 0;
    event->triangle = (edges & EIDOS_PAD_X) != 0;
    event->square = (edges & EIDOS_PAD_Y) != 0;
    event->left_shoulder = (edges & EIDOS_PAD_L) != 0;
    event->right_shoulder = (edges & EIDOS_PAD_R) != 0;
    if (buttons & EIDOS_PAD_UP) direction = -1;
    else if (buttons & EIDOS_PAD_DOWN) direction = 1;
    if (direction == 0) {
        ui->repeat_direction = 0;
        ui->repeat_ticks = 0;
    } else if (direction != ui->repeat_direction) {
        event->move = direction;
        ui->repeat_direction = direction;
        ui->repeat_ticks = 0;
    } else {
        ui->repeat_ticks++;
        if (ui->repeat_ticks >= 24u &&
            ((ui->repeat_ticks - 24u) % 6u) == 0u) {
            event->move = direction;
        }
    }
    ui->previous = buttons;
    ui->frames++;
}

static void ui_sleep(void)
{
    (void)sceKernelUsleep(16000);
}

static const char *game_title(BwGame game)
{
    return game == BW_GAME_BLACK ? "Pokemon Black" :
           game == BW_GAME_WHITE ? "Pokemon White" : "Unknown game";
}

static const char *installer_state_name(InstallerState state)
{
    switch (state) {
    case INSTALLER_PLATFORM_INITIALIZATION: return "platform-initialization";
    case INSTALLER_STORAGE_DISCOVERY: return "storage-discovery";
    case INSTALLER_GAME_SELECTION: return "game-selection";
    case INSTALLER_FILE_BROWSING: return "file-browsing";
    case INSTALLER_FILE_SELECTION: return "file-selection";
    case INSTALLER_CONFIRMATION: return "confirmation";
    case INSTALLER_ROM_VERIFICATION: return "rom-verification";
    case INSTALLER_COMPATIBILITY_CHECK: return "compatibility-check";
    case INSTALLER_STORAGE_CHECK: return "storage-check";
    case INSTALLER_EXTRACTION: return "extraction";
    case INSTALLER_DATA_VALIDATION: return "data-validation";
    case INSTALLER_FINALIZATION: return "finalization";
    case INSTALLER_SUCCESS: return "success";
    case INSTALLER_RECOVERABLE_ERROR: return "recoverable-error";
    case INSTALLER_CANCELLATION: return "cancellation";
    case INSTALLER_GAME_STARTUP: return "game-startup";
    case INSTALLER_EXIT: return "exit";
    default: return "unknown";
    }
}

static void installer_set_state(InstallerUi *ui, InstallerState state,
                                const char *detail)
{
    if (ui->state == state) return;
    ui->state = state;
    fprintf(stderr, "PS4 installer: state=%s%s%s\n",
            installer_state_name(state),
            detail != NULL && detail[0] != '\0' ? " detail=" : "",
            detail != NULL && detail[0] != '\0' ? detail : "");
}

static void draw_game_menu(InstallerUi *ui, const BwGame *games,
                           const char *const *paths, size_t count,
                           size_t selected, const char *note)
{
    UiCanvas c;
    size_t i;
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, "EIDOS PS4", "GAME SELECTION");
    text(&c, 72, 166, "Choose an installed game, install the other version, or exit.",
         3, UI_TEXT);
    for (i = 0; i < count; ++i) {
        int y = 252 + (int)i * 82;
        rect(&c, 64, y - 8, 1792, 70, i == selected ? UI_SELECTED : UI_PANEL);
        if (games[i] == BW_GAME_UNKNOWN) {
            text(&c, 92, y + 8, "INSTALL ANOTHER GAME", 3, UI_TEXT);
        } else {
            text(&c, 92, y + 8, game_title(games[i]), 3, UI_TEXT);
            if (paths != NULL && paths[i] != NULL)
                draw_wrapped(&c, 820, y + 15, paths[i], 1, 1020, UI_MUTED);
        }
    }
    if (note != NULL && note[0] != '\0')
        draw_wrapped(&c, 72, 926, note, 2, 1760, UI_WARN);
    footer(&c, "UP/DOWN SELECT  CROSS START  SQUARE INSTALL ANOTHER  TRIANGLE EXIT",
           ui->input->connected);
    (void)draw_end(ui);
}

static int choose_game(InstallerUi *ui, const BwSetupRequest *request,
                       const BwGame *available,
                       const char paths[][BW_SETUP_PATH_MAX],
                       size_t available_count, BwGame *game, const char *note)
{
    BwGame options[4];
    const char *option_paths[4];
    size_t count = 0, i, selected = 0;

    if (request != NULL && request->rom != NULL && request->rom[0] != '\0')
        return 1;
    if (request != NULL && request->game != BW_GAME_UNKNOWN) {
        for (i = 0; i < available_count; ++i) {
            if (available[i] == (BwGame)request->game) {
                *game = request->game;
                return 0;
            }
        }
        return 2; /* the explicit version is not installed; import it */
    }
    for (i = 0; i < available_count; ++i) {
        options[count] = available[i];
        option_paths[count] = paths != NULL ? paths[i] : NULL;
        count++;
    }
    options[count] = BW_GAME_UNKNOWN;
    option_paths[count] = NULL;
    count++;
    options[count] = (BwGame)-1;
    option_paths[count] = NULL;
    count++;
    installer_set_state(ui, INSTALLER_GAME_SELECTION, "waiting-for-controller");
    for (;;) {
        UiEvent event;
        draw_game_menu(ui, options, option_paths, count, selected, note);
        ui_sleep();
        ui_poll(ui, &event);
        if (event.move != 0)
            selected = (size_t)((int)selected + event.move + (int)count) % count;
        if (event.triangle) {
            installer_set_state(ui, INSTALLER_EXIT,
                                "explicit-exit-from-game-selection");
            return -1;
        }
        if (event.cross) {
            if (options[selected] == (BwGame)-1) return -1;
            if (options[selected] == BW_GAME_UNKNOWN) return 1;
            *game = options[selected];
            return 0;
        }
        if (event.square) return 1;
    }
}

static void draw_scan(InstallerUi *ui, const char *path, unsigned directories,
                      size_t found)
{
    UiCanvas c;
    char line[256];
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, "SEARCHING FOR GAME FILES", "USB VOLUMES AND INTERNAL IMPORT FOLDERS");
    text(&c, 72, 224, "SCANNING", 4, UI_ACCENT);
    draw_wrapped(&c, 72, 300, path != NULL ? path : "", 3, 1740, UI_TEXT);
    (void)snprintf(line, sizeof(line), "FOLDERS VISITED: %u", directories);
    text(&c, 72, 430, line, 3, UI_MUTED);
    (void)snprintf(line, sizeof(line), "ROM FILES FOUND: %lu", (unsigned long)found);
    text(&c, 72, 490, line, 3, UI_MUTED);
    footer(&c, "CIRCLE CANCEL SCAN", ui->input->connected);
    (void)draw_end(ui);
}

static int scan_progress(void *opaque, const char *path, unsigned directories,
                         size_t candidates)
{
    InstallerUi *ui = opaque;
    UiEvent event;
    installer_set_state(ui, INSTALLER_STORAGE_DISCOVERY, path);
    ui_poll(ui, &event);
    if (event.circle) {
        installer_set_state(ui, INSTALLER_CANCELLATION,
                            "storage-scan-cancelled-by-Circle");
        return 1;
    }
    draw_scan(ui, path, directories, candidates);
    return 0;
}

static void draw_file_list(InstallerUi *ui, const BwPs4RomEntry *entries,
                           size_t count, size_t selected, size_t top,
                           const BwPs4ScanSummary *summary, const char *note)
{
    UiCanvas c;
    size_t i;
    char line[256];
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, "INSTALL GAME", "SELECT A ROM FILE - HEADER INSPECTION IS NOT FULL VERIFICATION");
    (void)snprintf(line, sizeof(line),
                   "USB PATHS ACCESSIBLE: %u/%u   EMPTY: %u   PROBE/ENUMERATION ERRORS: %u",
                   summary->usb_accessible, summary->usb_probed,
                   summary->usb_empty, summary->usb_enumeration_failed);
    text(&c, 72, 143, line, 1, UI_MUTED);
    for (i = 0; i < UI_VISIBLE_ROWS && top + i < count; ++i) {
        const size_t index = top + i;
        const BwPs4RomEntry *entry = &entries[index];
        const int y = 178 + (int)i * UI_ROW_HEIGHT;
        const char *title = entry->header_readable ? game_title(entry->game) :
                            "Unrecognized or unreadable header";
        char size_text[64];

        rect(&c, 60, y, 1800, UI_ROW_HEIGHT - 7,
             index == selected ? UI_SELECTED : UI_PANEL);
        draw_row_name(&c, 82, y + 8, entry->name);
        if (entry->size_known) {
            (void)snprintf(size_text, sizeof(size_text), "SIZE %llu.%llu MiB",
                (unsigned long long)(entry->size >> 20),
                (unsigned long long)(((entry->size & 0xFFFFFu) * 10u) >> 20));
        } else {
            (void)snprintf(size_text, sizeof(size_text), "SIZE UNAVAILABLE");
        }
        (void)snprintf(line, sizeof(line), "%s   %s   %s",
                       title, entry->gamecode[0] ? entry->gamecode : "----",
                       size_text);
        text(&c, 82, y + 57, line, 1, UI_MUTED);
        (void)snprintf(line, sizeof(line), "%s: %.180s", entry->source,
                       entry->relative);
        text(&c, 1000, y + 57, line, 1, UI_ACCENT);
    }
    if (count == 0) {
        text(&c, 84, 244, "NO ROM FILES FOUND IN THE ACCESSIBLE LOCATIONS", 3, UI_WARN);
        text(&c, 84, 316, "COPY A .NDS FILE TO /DATA/EIDOS/ROM/ OR /DATA/EIDOS/ROMS/.",
             2, UI_TEXT);
        (void)snprintf(line, sizeof(line),
                       "USB: %u accessible, %u not visible, %u empty, %u without ROMs, denied %u, unsupported %u, I/O %u, removed %u, root failures %u, entry errors %u.",
                       summary->usb_accessible, summary->usb_missing_or_hidden,
                       summary->usb_empty,
                       summary->usb_no_compatible_roms,
                       summary->usb_permission_denied,
                       summary->usb_unsupported_filesystem,
                       summary->usb_io_failure, summary->usb_removed,
                       summary->usb_enumeration_failed, summary->entry_errors);
        text(&c, 84, 368, line, 1, UI_MUTED);
        (void)snprintf(line, sizeof(line),
                       "Internal roots: %u accessible, %u empty, %u with no compatible ROM, %u errors.",
                       summary->internal_accessible, summary->internal_empty,
                       summary->internal_no_compatible_roms,
                       summary->internal_errors);
        text(&c, 84, 390, line, 1, UI_MUTED);
        draw_wrapped(&c, 84, 426,
                     "A missing USB mount cannot distinguish an unplugged drive from a mount hidden by the PS4 application sandbox. Try /data/eidos/rom or the app import folder.",
                     2, 1720, UI_WARN);
    }
    if (note != NULL && note[0] != '\0')
        draw_wrapped(&c, 70, 902, note, 2, 1760, UI_WARN);
    footer(&c, "UP/DOWN SELECT  CROSS DETAILS  SQUARE RESCAN  L1/R1 PAGE  CIRCLE GAMES  TRIANGLE EXIT",
           ui->input->connected);
    (void)draw_end(ui);
}

static int choose_rom(InstallerUi *ui, BwPs4RomEntry *entries,
                      size_t capacity, BwPs4RomEntry *choice,
                      const char *initial_preserve)
{
    BwPs4ScanSummary summary;
    size_t count = 0, selected = 0, top = 0;
    char preserve[BW_PS4_ROM_PATH_MAX] = "";
    char note[256] = "";
    int need_scan = 1;

    if (initial_preserve != NULL && initial_preserve[0] != '\0')
        (void)snprintf(preserve, sizeof(preserve), "%s", initial_preserve);

    for (;;) {
        if (need_scan) {
            size_t i;
            int rc = bw_ps4_rom_scan(entries, capacity, &count, &summary,
                                     scan_progress, ui);
            if (rc == BW_CANCELLED) {
                (void)snprintf(note, sizeof(note), "Scan cancelled; showing %lu found file(s).",
                               (unsigned long)count);
            } else if (rc != 0) {
                (void)snprintf(note, sizeof(note), "ROM discovery failed (%d).", rc);
                count = 0;
            } else {
                note[0] = '\0';
            }
            if (summary.truncated && note[0] == '\0') {
                (void)snprintf(note, sizeof(note),
                    "The scan reached a safety limit; narrow the source and rescan.");
            }
            selected = 0;
            if (preserve[0] != '\0') {
                for (i = 0; i < count; ++i) {
                    if (strcmp(entries[i].path, preserve) == 0) {
                        selected = i;
                        break;
                    }
                }
                preserve[0] = '\0';
            }
            top = selected >= UI_VISIBLE_ROWS ? selected - UI_VISIBLE_ROWS + 1 : 0;
            need_scan = 0;
        }
        {
            UiEvent event;
            installer_set_state(ui, INSTALLER_FILE_BROWSING,
                                count != 0 ? "rom-list-ready" : "no-candidates");
            draw_file_list(ui, entries, count, selected, top, &summary, note);
            ui_sleep();
            ui_poll(ui, &event);
            if (event.triangle) {
                installer_set_state(ui, INSTALLER_EXIT,
                                    "explicit-exit-from-file-selection");
                return -1;
            }
            if (event.circle) return 0;
            if (event.square) {
                if (count > 0) (void)snprintf(preserve, sizeof(preserve),
                                              "%s", entries[selected].path);
                need_scan = 1;
                continue;
            }
            if (count == 0) continue;
            if (event.move != 0) {
                int next = (int)selected + event.move;
                if (next < 0) next = (int)count - 1;
                if ((size_t)next >= count) next = 0;
                selected = (size_t)next;
            }
            if (event.left_shoulder) {
                selected = selected > UI_VISIBLE_ROWS ? selected - UI_VISIBLE_ROWS : 0;
            }
            if (event.right_shoulder) {
                selected += UI_VISIBLE_ROWS;
                if (selected >= count) selected = count - 1;
            }
            if (selected < top) top = selected;
            if (selected >= top + UI_VISIBLE_ROWS)
                top = selected - UI_VISIBLE_ROWS + 1;
            if (event.cross) {
                *choice = entries[selected];
                installer_set_state(ui, INSTALLER_FILE_SELECTION, choice->path);
                return 1;
            }
        }
    }
}

static void draw_confirm(InstallerUi *ui, const BwPs4RomEntry *entry,
                         const char *destination, u64 required,
                         int requirement_known, int free_known,
                         u64 free_bytes, int replacing)
{
    UiCanvas c;
    char line[256];
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, "CONFIRM INSTALLATION", "NO FILES ARE WRITTEN UNTIL YOU CONFIRM");
    text(&c, 72, 172, "FILE", 2, UI_ACCENT);
    draw_wrapped(&c, 72, 212, entry->name, 1, 1740, UI_TEXT);
    (void)snprintf(line, sizeof(line), "GAME: %s    CARTRIDGE CODE: %s",
                   entry->header_readable ? game_title(entry->game) : "UNKNOWN",
                   entry->gamecode[0] ? entry->gamecode : "unreadable");
    text(&c, 72, 346, line, 2, UI_TEXT);
    (void)snprintf(line, sizeof(line), "SOURCE: %s", entry->source);
    text(&c, 72, 402, line, 2, UI_TEXT);
    draw_wrapped(&c, 72, 458, destination, 2, 1740, UI_TEXT);
    if (entry->size_known) {
        (void)snprintf(line, sizeof(line), "ROM SIZE: %llu.%llu MiB",
            (unsigned long long)(entry->size >> 20),
            (unsigned long long)(((entry->size & 0xFFFFFu) * 10u) >> 20));
        text(&c, 72, 530, line, 2, UI_TEXT);
    } else {
        text(&c, 72, 530, "ROM SIZE: unavailable", 2, UI_WARN);
    }
    if (requirement_known) {
        (void)snprintf(line, sizeof(line), "ESTIMATED SPACE: %llu MiB",
                       (unsigned long long)((required + (1024u * 1024u - 1u)) >> 20));
    } else {
        (void)snprintf(line, sizeof(line), "ESTIMATED SPACE: unavailable until ROM size can be read");
    }
    text(&c, 72, 586, line, 2, UI_TEXT);
    if (free_known) {
        (void)snprintf(line, sizeof(line), "AVAILABLE SPACE: %llu MiB",
                       (unsigned long long)(free_bytes >> 20));
    } else {
        (void)snprintf(line, sizeof(line), "AVAILABLE SPACE: unavailable from this storage provider");
    }
    text(&c, 72, 642, line, 2, free_known && free_bytes < required ? UI_ERROR : UI_TEXT);
    text(&c, 72, 698, replacing ?
         "THIS REPLACES THE EXISTING EXTRACTION FOR THIS GAME VERSION." :
         "THE OTHER GAME VERSION AND ITS SAVE FILES ARE KEPT.",
         2, replacing ? UI_WARN : UI_TEXT);
    text(&c, 72, 766, "HEADER CHECK PASSED; FULL ROM SHA AND COMPATIBILITY CHECK RUN AFTER CONFIRM.",
         2, UI_MUTED);
    footer(&c, "CROSS VERIFY AND INSTALL  CIRCLE BACK TO FILE LIST", ui->input->connected);
    (void)draw_end(ui);
}

static void draw_install_progress(InstallerUi *ui, const BwPs4RomEntry *entry,
                                  const char *stage, const char *what,
                                  unsigned percent, int have_percent)
{
    UiCanvas c;
    char line[256];
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, "INSTALLING GAME", "THE EXISTING GAME INSTALLATION STAYS AVAILABLE UNTIL VALIDATION");
    draw_wrapped(&c, 72, 198, entry->name, 2, 1740, UI_TEXT);
    text(&c, 72, 300, stage, 4, UI_ACCENT);
    if (have_percent) {
        int width = percent > 100u ? 1600 : (int)(percent * 16u);
        rect(&c, 72, 380, 1600, 32, UI_PANEL);
        rect(&c, 72, 380, width > 1600 ? 1600 : width, 32, UI_ACCENT);
        (void)snprintf(line, sizeof(line), "%u%%", percent);
        text(&c, 1704, 378, line, 2, UI_TEXT);
    } else {
        text(&c, 72, 380, "PROGRESS UNAVAILABLE", 2, UI_MUTED);
    }
    (void)snprintf(line, sizeof(line), "CURRENT ITEM: %.180s", what != NULL ? what : "checking ROM");
    draw_wrapped(&c, 72, 472, line, 2, 1740, UI_TEXT);
    footer(&c, "CIRCLE CANCELS AT A SAFE BLOCK BOUNDARY", ui->input->connected);
    (void)draw_end(ui);
}

static int install_progress(void *opaque, u32 done, u32 total, const char *what)
{
    InstallProgress *p = opaque;
    UiEvent event;
    unsigned percent = total != 0u ? (unsigned)((u64)done * 100u / total) : 0u;
    const char *name = what != NULL ? what : "";
    const char *stage;
    InstallerState state;

    if (strcmp(name, "hashing") == 0) {
        state = INSTALLER_ROM_VERIFICATION;
        stage = "VERIFYING ROM";
    } else if (strcmp(name, "compatibility") == 0) {
        state = INSTALLER_COMPATIBILITY_CHECK;
        stage = "VERIFYING COMPATIBILITY";
    } else if (strcmp(name, "storage") == 0) {
        state = INSTALLER_STORAGE_CHECK;
        stage = "CHECKING AVAILABLE STORAGE";
    } else {
        state = INSTALLER_EXTRACTION;
        stage = "EXTRACTING GAME DATA";
    }

    installer_set_state(p->ui, state, name);
    ui_poll(p->ui, &event);
    if (event.circle) {
        p->cancelled = 1;
        installer_set_state(p->ui, INSTALLER_CANCELLATION,
                            "Circle-at-safe-progress-callback");
        return 1;
    }
    if (!p->had_progress || percent != p->last_percent) {
        draw_install_progress(p->ui, p->entry, stage, what, percent, total != 0u);
        fprintf(stderr, "PS4 installer: progress stage=%s percent=%u\n",
                stage, percent);
        p->had_progress = 1;
        p->last_percent = percent;
    }
    return 0;
}

static void draw_error_actions(InstallerUi *ui, const char *title,
                               const char *message, const char *actions)
{
    UiCanvas c;
    if (draw_begin(ui, &c) != 0) return;
    heading(&c, title, "THE INSTALLER REMAINS AVAILABLE");
    draw_wrapped(&c, 72, 220, message != NULL ? message : "Unknown error.",
                 3, 1760, UI_ERROR);
    footer(&c, actions != NULL ? actions :
           "CROSS RETRY  CIRCLE CHOOSE ANOTHER FILE  TRIANGLE EXIT",
           ui->input->connected);
    (void)draw_end(ui);
}

static void draw_error(InstallerUi *ui, const char *title, const char *message)
{
    draw_error_actions(ui, title, message, NULL);
}

static int error_choice_actions(InstallerUi *ui, const char *title,
                                const char *message, const char *actions)
{
    installer_set_state(ui, INSTALLER_RECOVERABLE_ERROR, title);
    for (;;) {
        UiEvent event;
        draw_error_actions(ui, title, message, actions);
        ui_sleep();
        ui_poll(ui, &event);
        if (event.cross) return 1;
        if (event.circle) return 0;
        if (event.triangle) {
            installer_set_state(ui, INSTALLER_EXIT, "explicit-exit-from-error");
            return -1;
        }
    }
}

static int error_choice(InstallerUi *ui, const char *title, const char *message)
{
    return error_choice_actions(ui, title, message, NULL);
}

static int read_candidate(const char *path, const char *source,
                          BwPs4RomEntry *entry)
{
    FILE *fp;
    int written;

    memset(entry, 0, sizeof(*entry));
    written = snprintf(entry->path, sizeof(entry->path), "%s", path);
    if (written < 0 || (size_t)written >= sizeof(entry->path)) return -1;
    written = snprintf(entry->source, sizeof(entry->source), "%s", source);
    if (written < 0 || (size_t)written >= sizeof(entry->source)) return -1;
    {
        const char *slash = strrchr(path, '/');
        const char *name = slash != NULL ? slash + 1 : path;
        written = snprintf(entry->name, sizeof(entry->name), "%s", name);
        if (written < 0 || (size_t)written >= sizeof(entry->name)) return -1;
    }
    fp = bw_fopen_utf8(path, "rb");
    if (fp == NULL) return -1;
    entry->size_known = bw_file_size(fp, &entry->size) == 0;
    fclose(fp);
    if (bw_rom_peek_code(path, entry->gamecode) == 0) {
        entry->header_readable = 1;
        entry->game = bw_setup_game_of_code(entry->gamecode);
    }
    return 0;
}

static int choose_file_with_recovery(InstallerUi *ui, BwPs4RomEntry *entries,
                                     BwPs4RomEntry *choice, int *use_browser,
                                     const char *direct_rom,
                                     BwPs4RomEntry *retry_entry,
                                     int *retry_selected,
                                     const char *preserve_path)
{
    int has_direct = direct_rom != NULL && direct_rom[0] != '\0';

    while (*retry_selected || (has_direct && !*use_browser)) {
        const char *path = *retry_selected ? retry_entry->path : direct_rom;
        const char *source = *retry_selected ? retry_entry->source : "COMMAND LINE";
        if (read_candidate(path, source, choice) == 0) {
            *retry_selected = 0;
            *use_browser = 0;
            return 1;
        }
        {
            int action = error_choice(ui, "ROM COULD NOT BE READ",
                "The selected ROM path is unavailable. Cross retries; Circle opens the ROM list.");
            if (action < 0) return -1;
            if (action == 1) continue;
        }
        *retry_selected = 0;
        has_direct = 0;
        *use_browser = 1;
        break;
    }
    return choose_rom(ui, entries, UI_FILE_CAPACITY, choice, preserve_path);
}

static void set_error_recovery(int action, const BwPs4RomEntry *entry,
                               BwPs4RomEntry *retry_entry,
                               int *retry_selected, int *force_browser,
                               char *preserve_path, size_t preserve_size)
{
    if (action == 1) {
        *retry_entry = *entry;
        *retry_selected = 1;
        *force_browser = 0;
        if (preserve_size != 0) preserve_path[0] = '\0';
    } else {
        *retry_selected = 0;
        *force_browser = 1;
        if (preserve_size != 0)
            (void)snprintf(preserve_path, preserve_size, "%s", entry->path);
    }
}

static int set_data_root(const char *extract, char *out, size_t out_size)
{
    char resolved[BW_SETUP_PATH_MAX];
    char why[512];
    int written;

    if (bw_setup_check(extract, 0, why, sizeof(why)) != BW_ROOT_OK) return -1;
    bw_setup_split(extract, resolved, sizeof(resolved), out, out_size);
    written = out[0] != '\0' ? (int)strlen(out) : 0;
    return written > 0 && (size_t)written < out_size ? 0 : -1;
}

static int installed_games(BwGame games[2], char paths[2][BW_SETUP_PATH_MAX])
{
    const BwGame candidates[2] = {BW_GAME_BLACK, BW_GAME_WHITE};
    size_t i;
    int count = 0;

    for (i = 0; i < 2; ++i) {
        if (bw_setup_find_game(candidates[i], paths[count],
                               BW_SETUP_PATH_MAX) == 0 &&
            bw_setup_check(paths[count], 0, NULL, 0) == BW_ROOT_OK) {
            games[count++] = candidates[i];
        }
    }
    return count;
}

static int confirm_install(InstallerUi *ui, const BwPs4RomEntry *entry,
                           BwGame requested, char *destination,
                           size_t destination_size)
{
    u64 free_bytes = 0;
    u64 required = entry->size_known && entry->size <= 0xFFFFFFFFu ?
                   bw_setup_space_needed((u32)entry->size) : 0;
    int requirement_known = entry->size_known && entry->size <= 0xFFFFFFFFu;
    int free_known = 0, replacing = 0;
    char existing[BW_SETUP_PATH_MAX];

    if (!entry->header_readable || entry->game == BW_GAME_UNKNOWN ||
        (requested != BW_GAME_UNKNOWN && requested != entry->game)) {
        return 0;
    }
    if (bw_setup_place_for(entry->gamecode, destination,
                           destination_size) != 0) {
        return -2;
    }
    replacing = bw_setup_find_game(entry->game, existing, sizeof(existing)) == 0;
    free_known = bw_free_space_utf8(destination, &free_bytes) == 0;
    installer_set_state(ui, INSTALLER_CONFIRMATION, entry->path);
    for (;;) {
        UiEvent event;
        draw_confirm(ui, entry, destination, required, requirement_known,
                     free_known, free_bytes, replacing);
        ui_sleep();
        ui_poll(ui, &event);
        if (event.cross) return 1;
        if (event.circle) return 0;
        if (event.triangle) {
            installer_set_state(ui, INSTALLER_EXIT,
                                "explicit-exit-from-confirmation");
            return -1;
        }
    }
}

int eidos_ps4_installer_run(EidosPs4Video *video, EidosPs4Input *input,
                            const BwSetupRequest *request,
                            char *data_root, size_t data_root_size)
{
    InstallerUi ui;
    BwPs4RomEntry *entries;
    BwGame games[2];
    char game_paths[2][BW_SETUP_PATH_MAX];
    size_t game_count;
    BwGame requested = request != NULL ? (BwGame)request->game : BW_GAME_UNKNOWN;
    char pending_message[1024] = "";
    char direct[BW_SETUP_PATH_MAX] = "";
    char preserve_path[BW_PS4_ROM_PATH_MAX] = "";
    BwPs4RomEntry retry_entry;
    int retry_selected = 0;
    int force_browser = 0;

    if (video == NULL || input == NULL || data_root == NULL ||
        data_root_size == 0) return -1;
    memset(&ui, 0, sizeof(ui));
    ui.video = video;
    ui.input = input;
    ui.state = INSTALLER_EXIT;
    installer_set_state(&ui, INSTALLER_PLATFORM_INITIALIZATION,
                        "native-VideoOut-and-controller-ready");
    if (request != NULL && request->rom != NULL && request->rom[0] != '\0') {
        int n = snprintf(direct, sizeof(direct), "%s", request->rom);
        if (n < 0 || (size_t)n >= sizeof(direct)) return -1;
    }
    entries = calloc(UI_FILE_CAPACITY, sizeof(*entries));
    if (entries == NULL) {
        installer_set_state(&ui, INSTALLER_RECOVERABLE_ERROR,
                            "bounded-rom-list-allocation-failed");
        draw_error(&ui, "INSTALLER MEMORY ERROR", "Eidos could not allocate the bounded ROM list.");
        return -1;
    }
    game_count = (size_t)installed_games(games, game_paths);
    for (;;) {
        BwGame selected_game = BW_GAME_UNKNOWN;
        int decision = choose_game(&ui, request, games, game_paths,
                                   game_count, &selected_game, pending_message);
        int install_requested = decision == 1 || decision == 2;

        if (decision < 0) {
            installer_set_state(&ui, INSTALLER_EXIT,
                                "explicit-exit-from-game-selection");
            free(entries);
            return 1;
        }
        if (!install_requested) {
            char data[BW_SETUP_PATH_MAX];
            size_t selected_index;
            for (selected_index = 0; selected_index < game_count; ++selected_index)
                if (games[selected_index] == selected_game) break;
            if (selected_index < game_count &&
                set_data_root(game_paths[selected_index], data, sizeof(data)) == 0) {
                int saved = bw_setup_set_current(game_paths[selected_index]);
                while (saved != 0) {
                    int action = error_choice_actions(&ui,
                        "SETTINGS COULD NOT BE SAVED",
                        "Cross retries. Circle starts this game for this launch without changing the saved selection.",
                        "CROSS RETRY  CIRCLE CONTINUE THIS LAUNCH  TRIANGLE EXIT");
                    if (action < 0) {
                        free(entries);
                        return 1;
                    }
                    if (action == 0) break;
                    saved = bw_setup_set_current(game_paths[selected_index]);
                }
                const int written = snprintf(data_root, data_root_size, "%s", data);
                installer_set_state(&ui, INSTALLER_GAME_STARTUP,
                                    game_paths[selected_index]);
                free(entries);
                return written >= 0 && (size_t)written < data_root_size ? 0 : -1;
            }
            (void)snprintf(pending_message, sizeof(pending_message),
                           "Installed %s data did not pass validation.",
                           game_title(selected_game));
            request = NULL;
            requested = BW_GAME_UNKNOWN;
            continue;
        }

        for (;;) {
            BwPs4RomEntry entry;
            char destination[BW_SETUP_PATH_MAX];
            char message[1024] = "";
            char extract[BW_SETUP_PATH_MAX];
            BwSetupOutcome outcome;
            int browser = force_browser;
            int selected = choose_file_with_recovery(
                &ui, entries, &entry, &browser,
                force_browser ? NULL : direct,
                &retry_entry, &retry_selected, preserve_path);

            if (selected < 0) {
                installer_set_state(&ui, INSTALLER_EXIT,
                                    "explicit-exit-from-file-selection");
                free(entries);
                return 1;
            }
            if (selected == 0) {
                request = NULL;
                requested = BW_GAME_UNKNOWN;
                force_browser = 0;
                break; /* back to installed game selection */
            }
            force_browser = browser;
            preserve_path[0] = '\0';
            installer_set_state(&ui, INSTALLER_FILE_SELECTION, entry.path);
            fprintf(stderr,
                    "PS4 installer: selected path=%s source=%s game=%s code=%s size_known=%d size_bytes=%llu\n",
                    entry.path, entry.source, game_title(entry.game),
                    entry.gamecode[0] != '\0' ? entry.gamecode : "unreadable",
                    entry.size_known, (unsigned long long)entry.size);
            if (!entry.header_readable || entry.game == BW_GAME_UNKNOWN) {
                int action = error_choice(&ui, "UNSUPPORTED ROM",
                    "This file has no supported Black or White header. No files were changed.");
                if (action < 0) { free(entries); return 1; }
                set_error_recovery(action, &entry, &retry_entry,
                                   &retry_selected, &force_browser,
                                   preserve_path, sizeof(preserve_path));
                continue;
            }
            if (requested != BW_GAME_UNKNOWN && entry.game != requested) {
                int action = error_choice(&ui, "WRONG GAME VERSION",
                    "The selected ROM does not match the requested game version. Choose another file.");
                if (action < 0) { free(entries); return 1; }
                set_error_recovery(action, &entry, &retry_entry,
                                   &retry_selected, &force_browser,
                                   preserve_path, sizeof(preserve_path));
                continue;
            }
            {
                int confirmed = confirm_install(&ui, &entry, requested,
                                                destination, sizeof(destination));
                if (confirmed == -1) { free(entries); return 1; }
                if (confirmed == -2) {
                    int action = error_choice(&ui, "INSTALL DESTINATION UNAVAILABLE",
                        "Eidos could not find a safe per-version destination. No files were changed.");
                    if (action < 0) { free(entries); return 1; }
                    set_error_recovery(action, &entry, &retry_entry,
                                       &retry_selected, &force_browser,
                                       preserve_path, sizeof(preserve_path));
                    continue;
                }
                if (confirmed == 0) {
                    force_browser = 1;
                    (void)snprintf(preserve_path, sizeof(preserve_path), "%s",
                                   entry.path);
                    continue;
                }
            }
            {
                BwPs4RomEntry current;
                u64 free_bytes = 0;
                u64 required = entry.size_known && entry.size <= 0xFFFFFFFFu ?
                               bw_setup_space_needed((u32)entry.size) : 0;
                draw_install_progress(&ui, &entry, "CHECKING AVAILABLE STORAGE",
                                      destination, 0, 0);
                if (bw_free_space_utf8(destination, &free_bytes) == 0 &&
                    required != 0 && free_bytes < required) {
                    int action = error_choice(&ui, "NOT ENOUGH STORAGE",
                        "Free space changed after confirmation. Make room and retry, choose another ROM, or exit.");
                    if (action < 0) { free(entries); return 1; }
                    set_error_recovery(action, &entry, &retry_entry,
                                       &retry_selected, &force_browser,
                                       preserve_path, sizeof(preserve_path));
                    continue;
                }
                if (read_candidate(entry.path, entry.source, &current) != 0 ||
                    strcmp(current.gamecode, entry.gamecode) != 0 ||
                    (entry.size_known && current.size_known && entry.size != current.size)) {
                    int action = error_choice(&ui, "ROM CHANGED OR DISAPPEARED",
                        "The selected file no longer matches the inspected candidate. Rescan storage and select it again.");
                    if (action < 0) { free(entries); return 1; }
                    set_error_recovery(action, &entry, &retry_entry,
                                       &retry_selected, &force_browser,
                                       preserve_path, sizeof(preserve_path));
                    continue;
                }
                entry = current;
            }
            memset(&outcome, 0, sizeof(outcome));
            {
                InstallProgress progress;
                int rc;
                memset(&progress, 0, sizeof(progress));
                progress.ui = &ui;
                progress.entry = &entry;
                progress.destination = destination;
                installer_set_state(&ui, INSTALLER_ROM_VERIFICATION,
                                    "full-image-SHA-1");
                draw_install_progress(&ui, &entry, "CHECKING ROM HEADER",
                                      "header and cartridge code", 0, 0);
                rc = bw_setup_install_game(entry.path, entry.game, 0, 0,
                    install_progress, &progress, &outcome,
                    extract, sizeof(extract), message, sizeof(message));
                if (rc != 0) {
                    fprintf(stderr,
                            "PS4 installer: install failed code=%d message=%s\n",
                            rc, message[0] != '\0' ? message : "no detail");
                    int action = error_choice(&ui,
                        rc == BW_CANCELLED ? "INSTALLATION CANCELLED" :
                                             "INSTALLATION FAILED",
                        message[0] != '\0' ? message :
                        "The ROM could not be verified or extracted.");
                    if (action < 0) { free(entries); return 1; }
                    set_error_recovery(action, &entry, &retry_entry,
                                       &retry_selected, &force_browser,
                                       preserve_path, sizeof(preserve_path));
                    continue;
                }
            }
            installer_set_state(&ui, INSTALLER_DATA_VALIDATION, extract);
            draw_install_progress(&ui, &entry, "VALIDATING EXTRACTED DATA",
                                  extract, 0, 0);
            if (set_data_root(extract, data_root, data_root_size) != 0) {
                int action = error_choice(&ui, "INSTALL VALIDATION FAILED",
                    "The extraction is not complete and playable. The previous version remains untouched.");
                if (action < 0) { free(entries); return 1; }
                set_error_recovery(action, &entry, &retry_entry,
                                   &retry_selected, &force_browser,
                                   preserve_path, sizeof(preserve_path));
                continue;
            }
            {
                int remembered = 0;
                installer_set_state(&ui, INSTALLER_FINALIZATION,
                                    "recording-selected-game-and-ROM");
                for (;;) {
                    installer_set_state(&ui, INSTALLER_FINALIZATION,
                                        "recording-selected-game-and-ROM");
                    draw_install_progress(&ui, &entry, "FINALIZING INSTALLATION",
                                          "saving the selected Black or White version", 0, 0);
                    if (bw_setup_remember_game(extract, entry.path) == 0) {
                        remembered = 1;
                        break;
                    }
                    remembered = error_choice(&ui, "SETTINGS COULD NOT BE SAVED",
                        "The verified game files are ready, but the selected version could not be recorded. Cross retries; Circle returns to game selection; Triangle exits.");
                    if (remembered < 0) { free(entries); return 1; }
                    if (remembered == 0) {
                        request = NULL;
                        requested = BW_GAME_UNKNOWN;
                        game_count = (size_t)installed_games(games, game_paths);
                        break;
                    }
                }
                if (remembered == 0) continue;
            }
            installer_set_state(&ui, INSTALLER_SUCCESS, entry.path);
            installer_set_state(&ui, INSTALLER_GAME_STARTUP, extract);
            free(entries);
            return 0;
        }
        game_count = (size_t)installed_games(games, game_paths);
        pending_message[0] = '\0';
    }
}
