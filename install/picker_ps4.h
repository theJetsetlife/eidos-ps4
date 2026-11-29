/* Bounded PS4 ROM discovery. Rendering and input live in the native
 * installer UI; this module only examines application-readable paths. */
#ifndef EIDOS_INSTALL_PICKER_PS4_H
#define EIDOS_INSTALL_PICKER_PS4_H

#include <stddef.h>

#include "install.h"

#define BW_PS4_ROM_PATH_MAX 1024
#define BW_PS4_ROM_NAME_MAX 256
#define BW_PS4_ROM_SOURCE_MAX 32
#define BW_PS4_SCAN_ROOT_MAX 12

typedef struct BwPs4RomEntry {
    char path[BW_PS4_ROM_PATH_MAX];
    char name[BW_PS4_ROM_NAME_MAX];
    char source[BW_PS4_ROM_SOURCE_MAX];
    char relative[512];
    char gamecode[5];
    u64 size;
    BwGame game;
    int size_known;
    int header_readable;
} BwPs4RomEntry;

typedef enum BwPs4RootStatus {
    BW_PS4_ROOT_MISSING = 0,
    BW_PS4_ROOT_ACCESSIBLE,
    BW_PS4_ROOT_EMPTY,
    BW_PS4_ROOT_NO_COMPATIBLE_ROMS,
    BW_PS4_ROOT_PERMISSION_DENIED,
    BW_PS4_ROOT_UNSUPPORTED_FILESYSTEM,
    BW_PS4_ROOT_IO_FAILURE,
    BW_PS4_ROOT_REMOVED,
    BW_PS4_ROOT_ENUMERATION_FAILED
} BwPs4RootStatus;

typedef struct BwPs4RootResult {
    char path[BW_PS4_ROM_PATH_MAX];
    char source[BW_PS4_ROM_SOURCE_MAX];
    int is_usb;
    int status;
    int error;
    unsigned entries;
    unsigned roms;
    unsigned recognized;
} BwPs4RootResult;

typedef struct BwPs4ScanRootSpec {
    const char *path;
    const char *source;
    int is_usb;
} BwPs4ScanRootSpec;

typedef struct BwPs4ScanSummary {
    BwPs4RootResult roots[BW_PS4_SCAN_ROOT_MAX];
    size_t root_count;
    size_t count;
    unsigned directories_visited;
    unsigned errors;
    unsigned entry_errors;
    unsigned usb_probed;
    unsigned usb_accessible;
    unsigned usb_missing_or_hidden;
    unsigned usb_enumeration_failed;
    unsigned usb_empty;
    unsigned usb_no_compatible_roms;
    unsigned usb_permission_denied;
    unsigned usb_unsupported_filesystem;
    unsigned usb_io_failure;
    unsigned usb_removed;
    unsigned internal_accessible;
    unsigned internal_errors;
    unsigned internal_empty;
    unsigned internal_no_compatible_roms;
    int truncated;
} BwPs4ScanSummary;

typedef int (*BwPs4ScanProgressFn)(void *ctx, const char *path,
                                   unsigned directories, size_t candidates);

/* Recursively scan known application-readable USB roots and both established
 * internal ROM folders. Traversal and result count are bounded. Returns
 * BW_CANCELLED if progress requests cancellation, -1 for bad arguments, else
 * 0 (individual root failures are reported in summary and do not stop peers). */
int bw_ps4_rom_scan(BwPs4RomEntry *entries, size_t capacity, size_t *count,
                    BwPs4ScanSummary *summary, BwPs4ScanProgressFn progress,
                    void *ctx);

/* Same production traversal with explicit roots. This keeps the filesystem
 * scanner testable on a host without creating PS4 mount points. */
int bw_ps4_rom_scan_roots(BwPs4RomEntry *entries, size_t capacity,
                          size_t *count, BwPs4ScanSummary *summary,
                          const BwPs4ScanRootSpec *roots, size_t root_count,
                          BwPs4ScanProgressFn progress, void *ctx);

#endif
