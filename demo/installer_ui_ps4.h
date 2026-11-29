#ifndef EIDOS_INSTALLER_UI_PS4_H
#define EIDOS_INSTALLER_UI_PS4_H

#include <stddef.h>

#include "input_ps4.h"
#include "picker_ps4.h"
#include "setup.h"
#include "video_ps4.h"

/* Runs the first-run/game-selection state machine. Returns 0 with a playable
 * data root selected, 1 only after the player explicitly exits, or -1 when
 * native UI services are unavailable. */
int eidos_ps4_installer_run(EidosPs4Video *video, EidosPs4Input *input,
                            const BwSetupRequest *request,
                            char *data_root, size_t data_root_size);

#endif
