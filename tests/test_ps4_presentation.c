#include <stdio.h>

#include "../engine/platform/ps4/presentation_ps4.h"
#include "port_test.h"

int main(void)
{
    const EidosPs4PresentationRect top =
        eidos_ps4_presentation_rect(EIDOS_PS4_PRESENT_BOTH, 0u);
    const EidosPs4PresentationRect bottom =
        eidos_ps4_presentation_rect(EIDOS_PS4_PRESENT_BOTH, 1u);
    const EidosPs4PresentationRect selected =
        eidos_ps4_presentation_rect(EIDOS_PS4_PRESENT_TOP, 0u);

    printf("PS4 DS screen layout: vertical 4:3 screens in 16:9 scanout\n");
    BW_CHECK_EQ("top screen is centered", top.x, 600u);
    BW_CHECK_EQ("top screen begins at scanout top", top.y, 0u);
    BW_CHECK_EQ("top screen width", top.width, 720u);
    BW_CHECK_EQ("top screen height", top.height, 540u);
    BW_CHECK_EQ("top screen keeps 4:3", top.width * 3u, top.height * 4u);
    BW_CHECK_EQ("bottom screen shares the same 4:3 size", bottom.width, top.width);
    BW_CHECK_EQ("bottom screen follows the top screen", bottom.y, top.y + top.height);
    BW_CHECK_EQ("both screens fit the 1080-line scanout", bottom.y + bottom.height, 1080u);
    BW_CHECK_EQ("single-screen mode remains centered", selected.x, 240u);
    BW_CHECK_EQ("single-screen mode remains 4:3", selected.width * 3u,
                selected.height * 4u);

    BW_REPORT("test_ps4_presentation");
}
