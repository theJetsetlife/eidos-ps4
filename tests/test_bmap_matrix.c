/* The shared battle backdrop transform must not depend on game data. */
#include <math.h>

#include "port_test.h"
#include "../engine/world/bmap.h"

static int close_float(float got, float want)
{
    return fabsf(got - want) < 0.00002f;
}

int main(void)
{
    const float eye[3] = { 0.0f, 0.0f, 5.0f };
    const float target[3] = { 0.0f, 0.0f, 0.0f };
    const float up[3] = { 0.0f, 1.0f, 0.0f };
    const float expected[4][4] = {
        { 0.43301270f, 0.0f, 0.0f, 0.0f },
        { 0.0f, 3.46410162f, 0.0f, 0.0f },
        { 0.0f, 0.0f, -1.02020202f, 3.08080808f },
        { 0.0f, 0.0f, -1.0f, 5.0f }
    };
    float matrix[4][4];
    int row, col;

    bmap_battle_view_matrix(eye, target, up, 0.5f, 0.8660254038f, 2.0f,
                            1.0f, 100.0f, 0.5f, 2.0f, matrix);
    for (row = 0; row < 4; row++) {
        for (col = 0; col < 4; col++) {
            char label[64];

            (void)snprintf(label, sizeof label, "matrix[%d][%d]", row, col);
            BW_CHECK_EQ(label, close_float(matrix[row][col], expected[row][col]), 1);
        }
    }
    BW_REPORT("test_bmap_matrix");
}
