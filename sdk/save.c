/*
 * sdk/save.c -- the save folder and the atomic whole-file write
 * (sdk/save.h says why both exist).  Everything OS-specific is in
 * sdk/plat_save.c.
 */

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "plat_save.h"
#include "save.h"

#define BW_SAVE_PATH_MAX 1024

static struct {
    int  set;                       /* bw_set_save_dir was given a path    */
    char dir[BW_SAVE_PATH_MAX];     /* what it was given                    */
    char resolved[BW_SAVE_PATH_MAX];
    BwSaveGame game;                /* defaults to the historical Black    */
} g_save;

void bw_save_set_game(BwSaveGame game)
{
    if (game == BW_SAVE_GAME_BLACK || game == BW_SAVE_GAME_WHITE) {
        g_save.game = game;
    }
}

const char *bw_save_slot1_name(void)
{
    return g_save.game == BW_SAVE_GAME_WHITE ? "pokewhite.sav" : "pokeblack.sav";
}

void bw_set_save_dir(const char *path)
{
    if (path == NULL || strlen(path) >= sizeof g_save.dir) {
        g_save.set = 0;
        g_save.dir[0] = '\0';
        return;
    }
    strcpy(g_save.dir, path);
    g_save.set = 1;
}

const char *bw_save_dir(void)
{
    const char *env;

    if (g_save.set)
        return g_save.dir;
    env = getenv("BW_SAVE_DIR");
    if (env != NULL && env[0] != '\0' && strlen(env) < sizeof g_save.resolved) {
        strcpy(g_save.resolved, env);
        return g_save.resolved;
    }
    if (bw_plat_default_save_dir(g_save.resolved, sizeof g_save.resolved) != 0)
        g_save.resolved[0] = '\0';
    return g_save.resolved;
}

int bw_save_path(char *out, size_t out_size, const char *name)
{
    const char *dir = bw_save_dir();
    size_t ld = strlen(dir), ln = strlen(name);

    if (ld == 0 || ld + 1 + ln + 1 > out_size)
        return -1;
    memcpy(out, dir, ld);
    out[ld] = '/';
    memcpy(out + ld + 1, name, ln + 1);
    return 0;
}

int bw_save_migrate_legacy_white(void)
{
    char from[BW_SAVE_PATH_MAX], to[BW_SAVE_PATH_MAX];
    char tmp[BW_SAVE_PATH_MAX + 32], tmp_write[BW_SAVE_PATH_MAX + 40];
    FILE *in, *probe;
    long length;
    u8 *data;
    size_t got;
    int tmp_n, tmp_write_n, moved;

    if (g_save.game != BW_SAVE_GAME_WHITE) {
        return 0;
    }
    if (bw_save_dir()[0] == '\0') {
        return 0;                   /* no persistent save folder in this run */
    }
    if (bw_save_path(from, sizeof from, "pokeblack.sav") != 0
        || bw_save_path(to, sizeof to, "pokewhite.sav") != 0) {
        return -1;
    }
    probe = fopen(to, "rb");
    if (probe != NULL) {
        fclose(probe);
        return 0;
    }
    in = fopen(from, "rb");
    if (in == NULL) {
        return 0;
    }
    if (fseek(in, 0, SEEK_END) != 0 || (length = ftell(in)) <= 0
        || (unsigned long)length > 16u * 1024u * 1024u
        || fseek(in, 0, SEEK_SET) != 0) {
        fclose(in);
        return -1;
    }
    data = (u8 *)malloc((size_t)length);
    if (data == NULL) {
        fclose(in);
        return -1;
    }
    got = fread(data, 1, (size_t)length, in);
    {
        int bad = ferror(in) || got != (size_t)length;

        if (fclose(in) != 0) {
            bad = 1;
        }
        if (bad) {
            free(data);
            return -1;
        }
    }
    tmp_n = snprintf(tmp, sizeof tmp, "%s.migrate.tmp", to);
    if (tmp_n < 0 || (size_t)tmp_n >= sizeof tmp) {
        free(data);
        return -1;
    }
    tmp_write_n = snprintf(tmp_write, sizeof tmp_write, "%s.tmp", tmp);
    if (tmp_write_n < 0 || (size_t)tmp_write_n >= sizeof tmp_write) {
        free(data);
        return -1;
    }
    probe = fopen(tmp, "rb");
    if (probe != NULL) {
        fclose(probe);
        free(data);
        return -1;
    }
    probe = fopen(tmp_write, "rb");
    if (probe != NULL) {
        fclose(probe);
        free(data);
        return -1;
    }
    if (bw_save_write_atomic(tmp, data, (u32)length) != 0) {
        free(data);
        return -1;
    }
    free(data);
    moved = bw_plat_move_new(tmp, to);
    (void)remove(tmp);
    return moved == 0 ? 1 : moved == 1 ? 0 : -1;
}

long bw_save_read(const char *path, u8 *buf, u32 size)
{
    FILE *f;
    long length;
    size_t want;

    if (path == NULL || path[0] == '\0')
        return -1;
    f = fopen(path, "rb");
    if (f == NULL)
        return -1;
    if (fseek(f, 0, SEEK_END) != 0 || (length = ftell(f)) < 0
        || fseek(f, 0, SEEK_SET) != 0) {
        fclose(f);
        return -1;
    }
    want = (size_t)length < (size_t)size ? (size_t)length : (size_t)size;
    if (want > 0 && fread(buf, 1, want, f) != want) {
        fclose(f);
        return -1;
    }
    fclose(f);
    return length;
}

/* The folder part of `path`, for creating it.                              */
static void parent_of(char *out, size_t out_size, const char *path)
{
    const char *a = strrchr(path, '/');
    const char *b = strrchr(path, '\\');
    const char *cut = (a == NULL || (b != NULL && b > a)) ? b : a;
    size_t n = cut == NULL ? 0 : (size_t)(cut - path);

    if (n >= out_size)
        n = 0;
    memcpy(out, path, n);
    out[n] = '\0';
}

int bw_save_write_atomic(const char *path, const void *data, u32 size)
{
    char tmp[BW_SAVE_PATH_MAX + 8];
    char dir[BW_SAVE_PATH_MAX];
    FILE *f;
    int ok;

    if (path == NULL || path[0] == '\0' || strlen(path) >= BW_SAVE_PATH_MAX)
        return -1;
    parent_of(dir, sizeof dir, path);
    if (dir[0] != '\0' && bw_plat_mkdirs(dir) != 0)
        return -1;
    sprintf(tmp, "%s.tmp", path);
    f = fopen(tmp, "wb");
    if (f == NULL) {
        fprintf(stderr, "eidos: save: cannot create %s (errno %d)\n", tmp, errno);
        return -1;
    }
    ok = (size == 0 || fwrite(data, 1, size, f) == size);
    if (!ok)
        fprintf(stderr, "eidos: save: write of %s failed (errno %d)\n", tmp, errno);
    if (ok && bw_plat_sync_file(f) != 0) {
#if defined(__ORBIS__)
        /* fsync is refused in the application sandbox on some volumes; the
         * data is written and the rename below still replaces atomically */
        fprintf(stderr, "eidos: save: sync of %s refused (errno %d); continuing\n", tmp, errno);
#else
        ok = 0;
#endif
    }
    ok = (fclose(f) == 0) && ok;
    if (!ok || bw_plat_replace_file(tmp, path) != 0) {
        fprintf(stderr, "eidos: save: replacing %s failed (errno %d)\n", path, errno);
        remove(tmp);
        return -1;
    }
    return 0;
}
