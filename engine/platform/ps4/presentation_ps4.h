#ifndef EIDOS_PLATFORM_PS4_PRESENTATION_H
#define EIDOS_PLATFORM_PS4_PRESENTATION_H

#include <stdint.h>

/* Native VideoOut presentation of the two DS surfaces. The touchpad click
 * cycles Top, Bottom, and Both; Both stacks the original DS screens. */
#define EIDOS_PS4_PRESENT_TOP 0u
#define EIDOS_PS4_PRESENT_BOTTOM 1u
#define EIDOS_PS4_PRESENT_BOTH 2u

typedef struct EidosPs4PresentationRect {
    uint32_t x, y, width, height;
} EidosPs4PresentationRect;

/* Each DS screen stays 4:3. In BOTH mode they are stacked in DS order and
 * centered in 16:9 scanout; each occupies 720x540, for 1080 total height. */
static inline EidosPs4PresentationRect eidos_ps4_presentation_rect(
    uint8_t mode, uint8_t screen)
{
    EidosPs4PresentationRect rect;
    if (mode == EIDOS_PS4_PRESENT_BOTH) {
        rect.x = 600u;
        rect.y = screen == 0u ? 0u : 540u;
        rect.width = 720u;
        rect.height = 540u;
    } else {
        rect.x = 240u;
        rect.y = 0u;
        rect.width = 1440u;
        rect.height = 1080u;
    }
    return rect;
}

#endif
