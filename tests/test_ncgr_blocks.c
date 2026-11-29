/* Regression checks for parsed NCGR data with sentinel dimensions. */

#include <string.h>

#include "g2d.h"
#include "port_test.h"

#define NCGR_HEADER_SIZE 16u
#define CHAR_HEADER_SIZE 24u
#define PAYLOAD_SIZE 128u
#define TEST_FILE_SIZE (NCGR_HEADER_SIZE + 8u + CHAR_HEADER_SIZE + PAYLOAD_SIZE)

static void put16(u8 *dst, u16 value)
{
    dst[0] = (u8)value;
    dst[1] = (u8)(value >> 8);
}

static void put32(u8 *dst, u32 value)
{
    dst[0] = (u8)value;
    dst[1] = (u8)(value >> 8);
    dst[2] = (u8)(value >> 16);
    dst[3] = (u8)(value >> 24);
}

static void make_ncgr(u8 file[TEST_FILE_SIZE], u32 pixel_fmt,
                      const u8 payload[PAYLOAD_SIZE])
{
    u8 *body = file + NCGR_HEADER_SIZE + 8u;

    memset(file, 0, TEST_FILE_SIZE);
    memcpy(file, "RGCN", 4);
    put16(file + 4, 0xFEFFu);
    put16(file + 6, 0x0100u);
    put32(file + 8, TEST_FILE_SIZE);
    put16(file + 12, NCGR_HEADER_SIZE);
    put16(file + 14, 1);
    memcpy(file + NCGR_HEADER_SIZE, "RAHC", 4);
    put32(file + NCGR_HEADER_SIZE + 4u, 8u + CHAR_HEADER_SIZE + PAYLOAD_SIZE);

    put16(body + 0, G2D_NCGR_DIM_SENTINEL);
    put16(body + 2, G2D_NCGR_DIM_SENTINEL);
    put32(body + 4, pixel_fmt);
    put32(body + 8, 0);
    put32(body + 12, 0);
    put32(body + 16, PAYLOAD_SIZE);
    put32(body + 20, CHAR_HEADER_SIZE);
    memcpy(body + CHAR_HEADER_SIZE, payload, PAYLOAD_SIZE);
}

static int check_starter_archive(void)
{
    BwArcFile arc;
    unsigned slot;

    if (!bw_data_exists("a/0/0/0") && !bw_data_exists("a/2/0/5")) {
        puts("SKIPPED: starter resources require extracted Black or White data");
        return 77;
    }
    BW_REQUIRE("open original starter archive", bw_arc_open(&arc, "a/2/0/5") == 0);
    for (slot = 0; slot < 3; slot++) {
        G2dNcgr character;
        u8 data[8192];
        long size = bw_arc_read_member(&arc, 12 + slot, data, sizeof data);
        u16 indices = 0, opaque;
        u32 tile;
        unsigned variant;

        /* PSEL's affine actors use character members 12..14 and the
         * selected/unselected palette pairs 0/1, 2/3, and 4/5. */
        BW_REQUIRE("parse original starter tiles",
                   size > 0 && g2d_ncgr_parse(&character, data, (u32)size) == 0);
        BW_CHECK_EQ("starter uses tiled 4bpp", character.pixel_fmt, G2D_NCGR_FMT_4BPP);
        BW_CHECK_EQ("starter tile organization", character.char_format, 0);
        if (character.bytes_per_tile != 0) {
            for (tile = 0; tile < character.tile_data_size / character.bytes_per_tile; tile++) {
                u8 pixels[64];
                unsigned p;
                g2d_ncgr_block(&character, tile, pixels);
                for (p = 0; p < sizeof pixels; p++) {
                    if (pixels[p] < 16)
                        indices |= 1u << pixels[p];
                }
            }
        }
        opaque = indices >> 1;
        BW_CHECK_EQ("starter tiles contain transparency", indices & 1u, 1);
        BW_CHECK_EQ("starter tiles contain more than one opaque index",
                    (opaque & (opaque - 1u)) != 0, 1);
        g2d_ncgr_free(&character);

        for (variant = 0; variant < 2; variant++) {
            G2dPalette palette = {0};
            unsigned color, peak = 0;
            size = bw_arc_read_member(&arc, 2 * slot + variant, data, sizeof data);
            BW_REQUIRE("parse original starter palette",
                       size > 0 && g2d_palette_append_nclr(&palette, data, (u32)size) == 0);
            /* PSEL copies the first sixteen colors into one OBJ bank. */
            BW_CHECK_EQ("starter palette contains one complete OBJ bank", palette.count >= 16, 1);
            for (color = 1; color < 16 && color < palette.count; color++) {
                G2dColor rgb = palette.colors[color];
                unsigned sum = rgb.r + rgb.g + rgb.b;
                if (sum > peak)
                    peak = sum;
            }
            BW_CHECK_EQ("selected palette is bright, unselected palette is dark",
                        variant == 0 ? peak > 600 : (peak > 0 && peak < 120), 1);
            g2d_palette_free(&palette);
        }
    }
    bw_arc_close(&arc);
    BW_REPORT("test_starter_resources");
}

int main(int argc, char **argv)
{
    G2dNcgr ncgr;
    u8 file[TEST_FILE_SIZE], packed4[PAYLOAD_SIZE], pixels8[PAYLOAD_SIZE];
    u8 expected4[64], out[64], zero[64] = { 0 };
    u32 i;

    BW_TEST_SETUP(argc, argv);
    if (argc == 3 && strcmp(argv[2], "--starter") == 0)
        return check_starter_archive();
    for (i = 0; i < PAYLOAD_SIZE; i++) {
        /* Each tile has a distinct pair of literal palette indices. */
        packed4[i] = (u8)(0x21u + (i / 32u) * 0x22u);
        pixels8[i] = (u8)(i ^ 0xA5u);
    }

    make_ncgr(file, G2D_NCGR_FMT_4BPP, packed4);
    BW_CHECK_EQ("sentinel 4bpp NCGR parses", g2d_ncgr_parse(&ncgr, file, sizeof file), 0);
    BW_CHECK_EQ("sentinel 4bpp dimensions retained", ncgr.sentinel_dims, 1);
    BW_CHECK_EQ("sentinel NCGR avoids giant pixel canvas", ncgr.pixels == NULL, 1);
    for (i = 0; i < 64; i++) {
        expected4[i] = (i & 1u) ? 2u : 1u;
    }
    g2d_ncgr_block(&ncgr, 0, out);
    BW_CHECK_EQ("sentinel 4bpp low-nibble-first decode",
                memcmp(out, expected4, sizeof expected4), 0);
    g2d_ncgr_block(&ncgr, 3, out);
    for (i = 0; i < 64; i++) {
        expected4[i] = (i & 1u) ? 8u : 7u;
    }
    BW_CHECK_EQ("sentinel 4bpp tile offset", memcmp(out, expected4, sizeof expected4), 0);
    g2d_ncgr_free(&ncgr);

    make_ncgr(file, G2D_NCGR_FMT_8BPP, pixels8);
    BW_CHECK_EQ("sentinel 8bpp NCGR parses", g2d_ncgr_parse(&ncgr, file, sizeof file), 0);
    g2d_ncgr_block(&ncgr, 1, out);
    BW_CHECK_EQ("sentinel 8bpp tile offset", memcmp(out, pixels8 + 64, sizeof out), 0);
    g2d_ncgr_block(&ncgr, 2, out);
    BW_CHECK_EQ("sentinel tile past payload is transparent", memcmp(out, zero, sizeof out), 0);
    ncgr.tile_data_size = 127;
    g2d_ncgr_block(&ncgr, 1, out);
    BW_CHECK_EQ("partial trailing tile is transparent", memcmp(out, zero, sizeof out), 0);
    g2d_ncgr_free(&ncgr);

    /* Preserve the existing dimensioned-sheet path with the same payload. */
    make_ncgr(file, G2D_NCGR_FMT_4BPP, packed4);
    put16(file + 24, 2);
    put16(file + 26, 2);
    BW_CHECK_EQ("dimensioned NCGR parses", g2d_ncgr_parse(&ncgr, file, sizeof file), 0);
    g2d_ncgr_block(&ncgr, 3, out);
    BW_CHECK_EQ("dimensioned bottom-right tile preserved", memcmp(out, expected4, sizeof out), 0);
    g2d_ncgr_free(&ncgr);

    BW_REPORT("test_ncgr_blocks");
}
