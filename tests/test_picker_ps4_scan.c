#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "port_test.h"
#include "picker_ps4.h"

static int make_dir(const char *path)
{
    return mkdir(path, 0700) == 0 ? 0 : -1;
}

static int make_rom(const char *path, const char *code, size_t size)
{
    unsigned char buffer[1024];
    FILE *fp;
    size_t written;
    int close_result;

    if (size > sizeof(buffer)) return -1;
    memset(buffer, 0, sizeof(buffer));
    if (code != NULL) memcpy(buffer + 0x0C, code, 4);
    fp = fopen(path, "wb");
    if (fp == NULL) return -1;
    written = fwrite(buffer, 1, size, fp);
    close_result = fclose(fp);
    return written == size && close_result == 0 ? 0 : -1;
}

static int cancel_scan(void *ctx, const char *path, unsigned directories,
                       size_t candidates)
{
    (void)ctx;
    (void)path;
    (void)directories;
    (void)candidates;
    return 1;
}

int main(void)
{
    char base[] = "/tmp/eidos_ps4_scan_XXXXXX";
    char usb0[128], usb1[128], nested[256], empty[128], invalid[128];
    char absent[512];
    char black[768], white[768], bad[768], long_path[768], text[768];
    char internal_text[768];
    char long_name[256];
    BwPs4ScanRootSpec roots[5];
    BwPs4ScanRootSpec no_usb = {"", "USB", 1};
    BwPs4RomEntry entries[8], repeated[8], one[1];
    BwPs4ScanSummary summary, again, truncated;
    size_t count = 0, again_count = 0, one_count = 0, i;
    int found_black = 0, found_white = 0, found_bad = 0, found_long = 0;

    printf("PS4 production ROM scanner: roots, nesting, ordering, metadata, cancellation\n");
    BW_REQUIRE("temporary root", mkdtemp(base) != NULL);
    snprintf(usb0, sizeof(usb0), "%s/usb0", base);
    snprintf(usb1, sizeof(usb1), "%s/usb1", base);
    snprintf(nested, sizeof(nested), "%s/nested", usb0);
    snprintf(empty, sizeof(empty), "%s/empty", base);
    snprintf(invalid, sizeof(invalid), "%s/invalid", base);
    snprintf(absent, sizeof(absent), "%s/absent-usb", base);
    BW_REQUIRE("USB root directories", make_dir(usb0) == 0 && make_dir(usb1) == 0);
    BW_REQUIRE("nested ROM directory", make_dir(nested) == 0);
    BW_REQUIRE("empty root", make_dir(empty) == 0);
    BW_REQUIRE("invalid-header root", make_dir(invalid) == 0);

    snprintf(black, sizeof(black), "%s/Black.nds", usb0);
    snprintf(white, sizeof(white), "%s/Pokemon ", nested);
    strncat(white, "\xE7\x99\xbd (USA).NDS", sizeof(white) - strlen(white) - 1);
    snprintf(bad, sizeof(bad), "%s/bad.NdS", usb1);
    snprintf(text, sizeof(text), "%s/readme.txt", usb0);
    snprintf(internal_text, sizeof(internal_text), "%s/readme.txt", invalid);
    memset(long_name, 'x', 240);
    memcpy(long_name + 240, ".nds", 5);
    snprintf(long_path, sizeof(long_path), "%s/%s", usb0, long_name);
    BW_REQUIRE("Black ROM fixture", make_rom(black, "IRBO", 512) == 0);
    BW_REQUIRE("White Unicode ROM fixture", make_rom(white, "IRAO", 768) == 0);
    BW_REQUIRE("truncated header fixture", make_rom(bad, NULL, 8) == 0);
    BW_REQUIRE("long filename fixture", make_rom(long_path, "IRBO", 640) == 0);
    BW_REQUIRE("non-ROM file fixture", make_rom(text, NULL, 32) == 0);
    BW_REQUIRE("internal non-ROM fixture", make_rom(internal_text, NULL, 32) == 0);

    roots[0] = (BwPs4ScanRootSpec){usb0, "USB0", 1};
    roots[1] = (BwPs4ScanRootSpec){usb1, "USB1", 1};
    roots[2] = (BwPs4ScanRootSpec){absent, "USB2", 1};
    roots[3] = (BwPs4ScanRootSpec){empty, "INTERNAL EMPTY", 0};
    roots[4] = (BwPs4ScanRootSpec){invalid, "INTERNAL INVALID", 0};
    no_usb.path = absent;

    BW_CHECK_EQ("scan succeeds across roots",
                bw_ps4_rom_scan_roots(entries, 8, &count, &summary,
                                      roots, 5, NULL, NULL), 0);
    BW_CHECK_EQ("four .nds candidates found", count, 4);
    BW_CHECK_EQ("USB roots all probed", summary.usb_probed, 3);
    BW_CHECK_EQ("two USB roots accessible", summary.usb_accessible, 2);
    BW_CHECK_EQ("one USB path not mounted or visible", summary.usb_missing_or_hidden, 1);
    BW_CHECK_EQ("USB with invalid header has no compatible ROM", summary.usb_no_compatible_roms, 1);
    BW_CHECK_EQ("empty internal root distinguished", summary.internal_empty, 1);
    BW_CHECK_EQ("invalid internal root distinguished", summary.internal_no_compatible_roms, 1);
    BW_CHECK_EQ("results sorted by absolute path",
                strcmp(entries[0].path, entries[1].path) < 0, 1);

    for (i = 0; i < count; ++i) {
        if (strcmp(entries[i].name, "Black.nds") == 0) {
            found_black = 1;
            BW_CHECK_EQ("Black header identification", entries[i].game, BW_GAME_BLACK);
            BW_CHECK_EQ("Black code", strcmp(entries[i].gamecode, "IRBO"), 0);
            BW_CHECK_EQ("Black exact size", entries[i].size, 512);
            BW_CHECK_EQ("USB source preserved", strcmp(entries[i].source, "USB0"), 0);
        } else if (strcmp(entries[i].name, "Pokemon \xE7\x99\xbd (USA).NDS") == 0) {
            found_white = 1;
            BW_CHECK_EQ("nested relative location", strcmp(entries[i].relative,
                        "nested/Pokemon \xE7\x99\xbd (USA).NDS"), 0);
            BW_CHECK_EQ("White header identification", entries[i].game, BW_GAME_WHITE);
            BW_CHECK_EQ("White size", entries[i].size, 768);
        } else if (strcmp(entries[i].name, "bad.NdS") == 0) {
            found_bad = 1;
            BW_CHECK_EQ("invalid header is shown as candidate", entries[i].header_readable, 0);
            BW_CHECK_EQ("truncated file size is retained", entries[i].size, 8);
        } else if (strcmp(entries[i].name, long_name) == 0) {
            found_long = 1;
            BW_CHECK_EQ("long filename preserved", strlen(entries[i].name), 244);
        }
    }
    BW_CHECK_EQ("Black entry present", found_black, 1);
    BW_CHECK_EQ("Unicode White entry present", found_white, 1);
    BW_CHECK_EQ("invalid candidate present", found_bad, 1);
    BW_CHECK_EQ("long filename present", found_long, 1);

    BW_CHECK_EQ("same roots yield same sorted candidates",
                bw_ps4_rom_scan_roots(repeated, 8, &again_count, &again,
                                      roots, 5, NULL, NULL), 0);
    BW_CHECK_EQ("repeat count", again_count, count);
    for (i = 0; i < count; ++i)
        BW_CHECK_EQ("repeat ordering stable", strcmp(entries[i].path, repeated[i].path), 0);

    BW_CHECK_EQ("capacity limit remains successful and visible",
                bw_ps4_rom_scan_roots(one, 1, &one_count, &truncated,
                                      roots, 5, NULL, NULL), 0);
    BW_CHECK_EQ("capacity is respected", one_count, 1);
    BW_CHECK_EQ("capacity limit reported", truncated.truncated, 1);
    BW_CHECK_EQ("capacity keeps the lexically first path regardless of directory order",
                strcmp(one[0].path, black), 0);
    BW_CHECK_EQ("progress callback cancels scan",
                bw_ps4_rom_scan_roots(entries, 8, &count, &summary,
                                      roots, 5, cancel_scan, NULL), BW_CANCELLED);

    BW_CHECK_EQ("no accessible USB scan succeeds with diagnostics",
                bw_ps4_rom_scan_roots(entries, 8, &count, &summary,
                                      &no_usb, 1, NULL, NULL), 0);
    BW_CHECK_EQ("one missing USB mount was probed", summary.usb_probed, 1);
    BW_CHECK_EQ("no USB volume accessible", summary.usb_accessible, 0);
    BW_CHECK_EQ("missing mount is not reported as an empty volume",
                summary.usb_empty, 0);
    BW_CHECK_EQ("missing mount remains distinguishable", summary.usb_missing_or_hidden, 1);

    BW_CHECK_EQ("test-owned temporary tree cleanup", bw_remove_tree_utf8(base), 0);

    BW_REPORT("test_picker_ps4_scan");
}
