/* PS4 ROM discovery. The native controller UI lives in demo/installer_ui_ps4.c;
 * this code only reads directory metadata and short cartridge headers. */
#include "picker.h"
#include "picker_ps4.h"
#include "setup.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    BW_PS4_SCAN_MAX_DEPTH = 12,
    BW_PS4_SCAN_MAX_DIRS = 2048,
    BW_PS4_SCAN_PROGRESS_ENTRIES = 32
};

static const BwPs4ScanRootSpec g_roots[] = {
    {"/mnt/usb0", "USB0", 1}, {"/mnt/usb1", "USB1", 1},
    {"/mnt/usb2", "USB2", 1}, {"/mnt/usb3", "USB3", 1},
    {"/mnt/usb4", "USB4", 1}, {"/mnt/usb5", "USB5", 1},
    {"/mnt/usb6", "USB6", 1}, {"/mnt/usb7", "USB7", 1},
    {"/data/eidos/rom", "INTERNAL ROM", 0},
    {"/data/eidos/roms", "INTERNAL ROMS", 0}
};

typedef struct BwPs4Scan {
    BwPs4RomEntry *entries;
    size_t capacity;
    size_t count;
    BwPs4ScanSummary *summary;
    BwPs4ScanProgressFn progress;
    void *progress_ctx;
    BwPs4RootResult *root;
    unsigned entry_ticks;
    int cancelled;
    int limit_reached;
} BwPs4Scan;

typedef struct BwPs4Walk {
    BwPs4Scan *scan;
    const char *root_path;
    const char *source;
    const char *directory;
    unsigned depth;
} BwPs4Walk;

static int is_nds(const char *name)
{
    const char *dot = strrchr(name, '.');
    if (dot == NULL || strlen(dot) != 4) {
        return 0;
    }
    return (dot[1] == 'n' || dot[1] == 'N') &&
           (dot[2] == 'd' || dot[2] == 'D') &&
           (dot[3] == 's' || dot[3] == 'S');
}

static int compare_entry(const void *left, const void *right)
{
    const BwPs4RomEntry *a = left;
    const BwPs4RomEntry *b = right;
    return strcmp(a->path, b->path);
}

static int root_error_status(int error)
{
    if (error < -1 && error > -4096) error = -error;
    if (error == EACCES || error == EPERM) return BW_PS4_ROOT_PERMISSION_DENIED;
#ifdef ENOTSUP
    if (error == ENOTSUP) return BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM;
#endif
#ifdef EOPNOTSUPP
    if (error == EOPNOTSUPP) return BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM;
#endif
    if (error == ENODEV || error == EIO) return BW_PS4_ROOT_IO_FAILURE;
    if (error == ENOENT) return BW_PS4_ROOT_MISSING;
    return BW_PS4_ROOT_ENUMERATION_FAILED;
}

static const char *root_status_name(int status)
{
    switch (status) {
    case BW_PS4_ROOT_MISSING: return "not-mounted-or-not-visible";
    case BW_PS4_ROOT_ACCESSIBLE: return "accessible";
    case BW_PS4_ROOT_EMPTY: return "empty";
    case BW_PS4_ROOT_NO_COMPATIBLE_ROMS: return "no-compatible-roms";
    case BW_PS4_ROOT_PERMISSION_DENIED: return "permission-denied";
    case BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM: return "unsupported-filesystem";
    case BW_PS4_ROOT_IO_FAILURE: return "io-failure";
    case BW_PS4_ROOT_REMOVED: return "removed-during-scan";
    case BW_PS4_ROOT_ENUMERATION_FAILED: return "enumeration-failed";
    default: return "unknown";
    }
}

static void root_log_result(const BwPs4RootResult *root)
{
    fprintf(stderr,
            "PS4 ROM scan: root=%s source=%s status=%s sdk_or_errno=%d entries=%u roms=%u recognized=%u\n",
            root->path, root->source, root_status_name(root->status),
            root->error, root->entries, root->roms, root->recognized);
}

static int scan_directory(BwPs4Scan *scan, const char *root_path,
                          const char *source, const char *directory,
                          unsigned depth);

static int scan_entry(void *opaque, const char *name, int kind)
{
    BwPs4Walk *walk = opaque;
    BwPs4Scan *scan = walk->scan;
    char path[BW_PS4_ROM_PATH_MAX];
    int written;

    if (scan->cancelled || scan->limit_reached) {
        return 1;
    }
    scan->root->entries++;
    if (kind == BW_PATH_NONE) {
        scan->summary->errors++;
        scan->summary->entry_errors++;
        return 0; /* retain readable siblings */
    }
    if (scan->progress != NULL &&
        (++scan->entry_ticks % BW_PS4_SCAN_PROGRESS_ENTRIES) == 0u &&
        scan->progress(scan->progress_ctx, walk->directory,
                       scan->summary->directories_visited, scan->count) != 0) {
        scan->cancelled = 1;
        return 1;
    }
    written = snprintf(path, sizeof(path), "%s/%s", walk->directory, name);
    if (written < 0 || (size_t)written >= sizeof(path)) {
        scan->summary->errors++;
        scan->summary->entry_errors++;
        fprintf(stderr, "PS4 ROM scan: path too long below %s\n", walk->directory);
        return 0;
    }
    if (kind == BW_PATH_DIR) {
        if (walk->depth >= BW_PS4_SCAN_MAX_DEPTH) {
            scan->summary->truncated = 1;
            return 0;
        }
        return scan_directory(scan, walk->root_path, walk->source, path,
                              walk->depth + 1u);
    }
    if (kind != BW_PATH_FILE || !is_nds(name)) {
        return 0;
    }
    {
        BwPs4RomEntry candidate;
        BwPs4RomEntry *entry = &candidate;
        FILE *fp;
        size_t replace = 0;

        scan->root->roms++;
        memset(entry, 0, sizeof(*entry));
        if (snprintf(entry->path, sizeof(entry->path), "%s", path) >=
                (int)sizeof(entry->path) ||
            snprintf(entry->name, sizeof(entry->name), "%s", name) >=
                (int)sizeof(entry->name) ||
            snprintf(entry->source, sizeof(entry->source), "%s", walk->source) >=
                (int)sizeof(entry->source)) {
            scan->summary->errors++;
            scan->summary->entry_errors++;
            fprintf(stderr, "PS4 ROM scan: metadata path exceeded a candidate buffer: %s\n",
                    path);
            return 0;
        }
        {
            size_t root_len = strlen(walk->root_path);
            const char *relative = path + root_len;
            if (*relative == '/') ++relative;
            (void)snprintf(entry->relative, sizeof(entry->relative), "%s", relative);
        }
        fp = bw_fopen_utf8(path, "rb");
        if (fp != NULL) {
            entry->size_known = bw_file_size(fp, &entry->size) == 0;
            fclose(fp);
        }
        if (bw_rom_peek_code(path, entry->gamecode) == 0) {
            entry->game = bw_setup_game_of_code(entry->gamecode);
            entry->header_readable = 1;
            if (entry->game != BW_GAME_UNKNOWN) scan->root->recognized++;
        }
        if (scan->count < scan->capacity) {
            scan->entries[scan->count++] = candidate;
        } else {
            size_t i;
            scan->summary->truncated = 1;
            for (i = 1; i < scan->count; ++i) {
                if (strcmp(scan->entries[i].path,
                           scan->entries[replace].path) > 0) {
                    replace = i;
                }
            }
            if (strcmp(candidate.path, scan->entries[replace].path) < 0) {
                scan->entries[replace] = candidate;
            }
        }
    }
    return 0;
}

static int scan_directory(BwPs4Scan *scan, const char *root_path,
                          const char *source, const char *directory,
                          unsigned depth)
{
    BwPs4Walk walk;
    int result;

    if (scan->summary->directories_visited >= BW_PS4_SCAN_MAX_DIRS) {
        scan->summary->truncated = 1;
        scan->limit_reached = 1;
        return 1;
    }
    scan->summary->directories_visited++;
    if (scan->progress != NULL &&
        scan->progress(scan->progress_ctx, directory,
                       scan->summary->directories_visited, scan->count) != 0) {
        scan->cancelled = 1;
        return 1;
    }
    memset(&walk, 0, sizeof(walk));
    walk.scan = scan;
    walk.root_path = root_path;
    walk.source = source;
    walk.directory = directory;
    walk.depth = depth;
    result = bw_list_dir_utf8(directory, scan_entry, &walk);
    if (scan->cancelled || scan->limit_reached) {
        return 1;
    }
    if (result < 0) {
        scan->summary->errors++;
        scan->root->error = result;
        fprintf(stderr, "PS4 ROM scan: cannot enumerate %s (result %d)\n",
                directory, result);
        return 0; /* preserve other siblings and roots */
    }
    return 0;
}

int bw_ps4_rom_scan_roots(BwPs4RomEntry *entries, size_t capacity,
                          size_t *count, BwPs4ScanSummary *summary,
                          const BwPs4ScanRootSpec *roots, size_t root_count,
                          BwPs4ScanProgressFn progress, void *ctx)
{
    BwPs4Scan scan;
    size_t i;

    if (entries == NULL || capacity == 0 || count == NULL || summary == NULL ||
        roots == NULL || root_count == 0 || root_count > BW_PS4_SCAN_ROOT_MAX) {
        return -1;
    }
    *count = 0;
    memset(summary, 0, sizeof(*summary));
    memset(&scan, 0, sizeof(scan));
    scan.entries = entries;
    scan.capacity = capacity;
    scan.summary = summary;
    scan.progress = progress;
    scan.progress_ctx = ctx;

    for (i = 0; i < root_count; ++i) {
        BwPs4RootResult *root = &summary->roots[summary->root_count++];
        int kind;

        if (roots[i].path == NULL || roots[i].source == NULL ||
            roots[i].path[0] == '\0' || roots[i].source[0] == '\0') {
            return -1;
        }

        memset(root, 0, sizeof(*root));
        (void)snprintf(root->path, sizeof(root->path), "%s", roots[i].path);
        (void)snprintf(root->source, sizeof(root->source), "%s", roots[i].source);
        root->is_usb = roots[i].is_usb;
        if (root->is_usb) summary->usb_probed++;
        scan.root = root;
        errno = 0;
        kind = bw_path_kind_utf8(root->path);
        if (kind != BW_PATH_DIR) {
            root->error = kind == BW_PATH_NONE ? (errno != 0 ? errno : EIO) : ENOTDIR;
            root->status = kind == BW_PATH_NONE ? root_error_status(root->error) :
                                                   BW_PS4_ROOT_ENUMERATION_FAILED;
            if (root->error != 0 && root->error != ENOENT) {
                summary->errors++;
                if (root->is_usb) summary->usb_enumeration_failed++;
                else summary->internal_errors++;
                fprintf(stderr, "PS4 ROM scan: storage path %s unavailable "
                        "(errno %d)\n", root->path, root->error);
            }
            if (root->is_usb && root->status == BW_PS4_ROOT_PERMISSION_DENIED)
                summary->usb_permission_denied++;
            if (root->is_usb && root->status == BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM)
                summary->usb_unsupported_filesystem++;
            if (root->is_usb && root->status == BW_PS4_ROOT_IO_FAILURE)
                summary->usb_io_failure++;
            if (root->is_usb && root->status == BW_PS4_ROOT_MISSING)
                summary->usb_missing_or_hidden++;
            root_log_result(root);
            continue;
        }
        root->status = BW_PS4_ROOT_ACCESSIBLE;
        if (root->is_usb) summary->usb_accessible++;
        else summary->internal_accessible++;
        (void)scan_directory(&scan, root->path, root->source,
                             root->path, 0u);
        if (scan.cancelled) {
            fprintf(stderr, "PS4 ROM scan: cancelled while visiting %s\n",
                    root->path);
            root_log_result(root);
            qsort(entries, scan.count, sizeof(*entries), compare_entry);
            *count = scan.count;
            summary->count = scan.count;
            return BW_CANCELLED;
        }
        if (root->error != 0) {
            int categorized = root_error_status(root->error);
            root->status = categorized == BW_PS4_ROOT_MISSING ?
                           BW_PS4_ROOT_REMOVED : categorized;
            if (root->is_usb) {
                summary->usb_enumeration_failed++;
                if (root->status == BW_PS4_ROOT_PERMISSION_DENIED)
                    summary->usb_permission_denied++;
                if (root->status == BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM)
                    summary->usb_unsupported_filesystem++;
                if (root->status == BW_PS4_ROOT_IO_FAILURE)
                    summary->usb_io_failure++;
                if (root->status == BW_PS4_ROOT_REMOVED)
                    summary->usb_removed++;
            } else {
                summary->internal_errors++;
            }
        } else if (root->entries == 0u) {
            root->status = BW_PS4_ROOT_EMPTY;
            if (root->is_usb) summary->usb_empty++;
            else summary->internal_empty++;
        } else if (root->recognized == 0u) {
            root->status = BW_PS4_ROOT_NO_COMPATIBLE_ROMS;
            if (root->is_usb) summary->usb_no_compatible_roms++;
            else summary->internal_no_compatible_roms++;
        }
        root_log_result(root);
        if (scan.limit_reached) {
            break;
        }
    }
    qsort(entries, scan.count, sizeof(*entries), compare_entry);
    *count = scan.count;
    summary->count = scan.count;
    if (progress != NULL) {
        (void)progress(ctx, "scan complete", summary->directories_visited,
                       summary->count);
    }
    return 0;
}

int bw_ps4_rom_scan(BwPs4RomEntry *entries, size_t capacity, size_t *count,
                    BwPs4ScanSummary *summary, BwPs4ScanProgressFn progress,
                    void *ctx)
{
    BwPs4ScanRootSpec roots[BW_PS4_SCAN_ROOT_MAX];
    char internal_paths[2][BW_PS4_ROM_PATH_MAX] = {{0}};
    size_t root_count = sizeof(g_roots) / sizeof(g_roots[0]);
    size_t i;

    memcpy(roots, g_roots, sizeof(g_roots));
    /* Keep both historical internal import locations and the current
     * application data mount's established rom/roms folders visible. */
    {
        char home[BW_PS4_ROM_PATH_MAX];
        char candidate[BW_PS4_ROM_PATH_MAX];
        const char *suffixes[] = {"rom", "roms"};

        if (bw_setup_home(home, sizeof(home)) == 0) {
            for (i = 0; i < sizeof(suffixes) / sizeof(suffixes[0]); ++i) {
                size_t j;
                int duplicate = 0;
                int n = snprintf(candidate, sizeof(candidate), "%s/%s", home,
                                 suffixes[i]);
                if (n < 0 || (size_t)n >= sizeof(candidate)) continue;
                for (j = 0; j < root_count; ++j) {
                    if (strcmp(roots[j].path, candidate) == 0) duplicate = 1;
                }
                if (!duplicate && root_count < BW_PS4_SCAN_ROOT_MAX) {
                    (void)snprintf(internal_paths[i], sizeof(internal_paths[i]),
                                   "%s", candidate);
                    roots[root_count].path = internal_paths[i];
                    roots[root_count].source = i == 0 ? "APP ROM" : "APP ROMS";
                    roots[root_count].is_usb = 0;
                    root_count++;
                }
            }
        }
    }
    return bw_ps4_rom_scan_roots(entries, capacity, count, summary, roots,
                                 root_count, progress, ctx);
}

/* The generic modal picker is deliberately unavailable on PS4. The boot
 * executable uses the stateful controller-driven installer UI instead. */
#ifndef EIDOS_PS4_PICKER_SCAN_ONLY
int bw_pick_rom(void *parent, const char *title, char *out, size_t n)
{
    (void)parent;
    (void)title;
    if (out != NULL && n != 0) {
        (void)snprintf(out, n,
                       "The PS4 ROM picker must run through the native installer.");
    }
    return BW_PICK_UNAVAILABLE;
}
#endif
