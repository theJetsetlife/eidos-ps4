/*
 * patches: src/game/ov172/ctvt_camera.c CTVT_CAMVIEW_Create CTVT_CAMVIEW_Delete CTVT_CAMVIEW_Update CTVT_CAMVIEW_StopCapture CTVT_CAMVIEW_IsShutterIdle CTVT_CAMVIEW_SetCameraEffect CTVT_CAMVIEW_RequestShutterSound0 CTVT_CAMVIEW_RequestShutterSound1
 * keeps declarations
 *
 * The PS4 has no DS camera or shutter DSP. Preserve C-Gear's existing
 * no-signal image behavior and remember whether this view actually owns a
 * camera/child heap. The original code inferred ownership later from mutable
 * network-idle state, which could free an uncreated heap or dereference a
 * missing camera after a state transition.
 */

#include "../version.h"
#include "../sdk_ioreg.h"
#include "ctvt_camera.h"
#include "ctvt_camera_types.h"
#include <stddef.h>
#include "comm_tvt_sys.h"
#include "camera_system.h"
#include "../arm9/gfl_heap.h"
#include "../arm9/arc_util.h"
#include "../arm9/fx_cp.h"
#include "../arm9/g2.h"
#include "../arm9/os_cache.h"
#include "../arm9/gx_load2d.h"
#include "../arm9/gx_bgcnt.h"
#include "../arm9/mi_memory.h"
#include "../arm9/app_env.h"
#include "../arm9/gf_panic.h"
#include "../arm9/gfl_use.h"
#include "../arm9/os_emulator.h"
#include "../twl/camera_api.h"

extern const char d_021C71E0[];
extern const char d_021C71F0[];
extern const char str_ja_021C7080[];
extern const char str_ja_021C7090[];

/* Keep overlay-generated declarations from falling back to `int f()`: these
 * names return native pointers or use typed callback/layout records. The
 * canonical headers below must agree with these LP64 boundary prototypes. */
extern void *ARC_UTIL_LoadHandleMember(void *narc, u32 fileID,
                                       u32 decompress, u16 heapID);
extern u32 CAMERA_I2CEffectExCore(u32 camera, u32 context, u32 effect);
extern struct ArcHandle *COMM_TVT_SYS_GetArc(struct CtvtWork *work);
extern int COMM_TVT_SYS_IsNetIdle(void);
extern void CTVT_CAMERA_AllocFrames(Camera *camera, int count, u16 heap);
extern Camera *CTVT_CAMERA_Create(int id);
extern void CTVT_CAMERA_Delete(Camera *camera);
extern int CTVT_CAMERA_IsShutterSoundIdle(Camera *camera);
extern void CTVT_CAMERA_RequestShutterSound0(Camera *camera);
extern void CTVT_CAMERA_RequestShutterSound1(Camera *camera);
extern void CTVT_CAMERA_SelectCamera(Camera *camera, u32 value);
extern void CTVT_CAMERA_SetFrameCallback(Camera *camera,
                                         void (*callback)(u32, u32), u32 arg);
extern void CTVT_CAMERA_SetSize(Camera *camera, int size);
extern void CTVT_CAMERA_StartCapture(Camera *camera);
extern void CTVT_CAMERA_StopCapture(Camera *camera);
extern void CTVT_CAMERA_UpdateShutterSound(Camera *camera);
extern void CTVT_CAMVIEW_SetWindowCurRect(CtvtCamViewWindow *win,
                                          u16 x, u16 y, u16 w, u16 h);
extern void CTVT_CAMVIEW_SetWindowTargetRect(CtvtCamViewWindow *win,
                                             u16 x, u16 y, u16 w, u16 h);
extern int CTVT_CAMVIEW_StepWindow(CtvtCamView *view,
                                  CtvtCamViewWindow *win);
extern int FX_Inv(fx32 denominator);
extern void G2x_SetBGyAffine_(uptr addr, const MtxFx22 *matrix,
                              int centerX, int centerY, int x1, int y1);
extern void *GFL_HEAP_Alloc(u32 heapId, u32 size, int clear,
                            const char *site, u16 tag);
extern void GFL_HEAP_DeleteChecked(u32 heapId);
extern u32 GFL_HEAP_Free(void *block);
extern int OS_IsRunOnTwl(void);
extern void *bw_ds_ptr(u32 addr);

#if __SIZEOF_POINTER__ > 4
_Static_assert(offsetof(CtvtCamView, pad2) == 0x02,
               "CtvtCamView camera ownership byte offset");
#endif

static int eidos_ctvt_camera_owned(const CtvtCamView *view)
{
    return view->pad2[0] != 0;
}

CtvtCamView *CTVT_CAMVIEW_Create(void *work, u16 heapId)
{
    CtvtCamView *view;
    void *arcHandle;
    void *halfPicture;
    u8 i;

    view = GFL_HEAP_Alloc(heapId, sizeof(CtvtCamView), 1,
                          PM_LANG_JA(d_021C71E0, str_ja_021C7080), 0x67);
    view->pad2[0] = 0;
    arcHandle = COMM_TVT_SYS_GetArc(work);
    if (COMM_TVT_SYS_IsNetIdle() == 1) {
#if defined(EIDOS_PLATFORM_PS4)
        /* Keep placeholders in the caller's heap; no camera heap is created. */
        view->heapId = heapId;
        view->camera = 0;
        view->spareBufA = 0;
        view->spareBufB = 0;
        view->cropBuf = 0;
        view->noSignalFull = ARC_UTIL_LoadHandleMember(arcHandle, 0x19, 0, heapId);
        halfPicture = ARC_UTIL_LoadHandleMember(arcHandle, 0x1A, 0, heapId);
#else
        view->pad2[0] = 1;
        view->heapId = 0x6E;
        GFL_HEAP_CreateChildHeap(1, 0x6E, 0x80000);
        view->camera = CTVT_CAMERA_Create(view->heapId);
        CTVT_CAMERA_SetSize(view->camera, 5);
        CTVT_CAMERA_SelectCamera(view->camera, 1);
        CTVT_CAMERA_AllocFrames(view->camera, 2,
                                (u16)((view->heapId & 0x7FFF) | 0x8000));
        CTVT_CAMERA_SetFrameCallback(view->camera,
                                     (void (*)(u32, u32))((void *)CTVT_CAMVIEW_OnCameraFrame),
                                     (uptr)work);
        CTVT_CAMERA_StartCapture(view->camera);
        view->spareBufA = GFL_HEAP_Alloc((u16)((view->heapId & 0x7FFF) | 0x8000),
                                         0xC000, 1, PM_LANG_JA(d_021C71E0, str_ja_021C7080), 0x76);
        view->spareBufB = GFL_HEAP_Alloc((u16)((view->heapId & 0x7FFF) | 0x8000),
                                         0xC000, 1, PM_LANG_JA(d_021C71E0, str_ja_021C7080), 0x77);
        view->cropBuf = GFL_HEAP_Alloc((u16)((view->heapId & 0x7FFF) | 0x8000),
                                       0xC000, 1, PM_LANG_JA(d_021C71E0, str_ja_021C7080), 0x78);
        view->noSignalFull = ARC_UTIL_LoadHandleMember(arcHandle, 0x19, 0, view->heapId);
        halfPicture = ARC_UTIL_LoadHandleMember(arcHandle, 0x1A, 0, view->heapId);
#endif
    } else {
        view->heapId = heapId;
        view->camera = 0;
        view->spareBufA = 0;
        view->spareBufB = 0;
        view->cropBuf = 0;
        view->noSignalFull = ARC_UTIL_LoadHandleMember(arcHandle, 0x19, 0, heapId);
        halfPicture = ARC_UTIL_LoadHandleMember(arcHandle, 0x1A, 0, heapId);
    }
    view->noSignalHalf = halfPicture;
    view->dirtyMask = 0;
    view->settleCount = 0;
    view->layoutDirty = 0;
    view->revealY = 0xC0;
    view->revealPending = 0;
    view->clearPending = 0;
    view->halfRes = 0;
    view->revealing = 0;
    view->shutterReq0 = 0;
    view->shutterReq1 = 0;
    view->screenBuf = GFL_HEAP_Alloc((u16)((heapId & 0x7FFF) | 0x8000),
                                     0x18000, 1, PM_LANG_JA(d_021C71E0, str_ja_021C7080), 0x8C);
    for (i = 0; i < 4; i++) {
        CTVT_CAMVIEW_SetWindowCurRect(&view->window[i], 0, 0, 0, 0);
        CTVT_CAMVIEW_SetWindowTargetRect(&view->window[i], 0, 0, 0, 0);
        view->window[i].moving = 0;
        view->window[i].animate = 1;
        view->window[i].seOnArrive = 1;
    }
    return view;
}

void CTVT_CAMVIEW_Delete(u8 *unused, CtvtCamView *view)
{
    int matrix[4];
    matrix[0] = FX_Inv(4096);
    matrix[3] = FX_Inv(4096);
    matrix[1] = 0;
    matrix[2] = 0;
    G2x_SetBGyAffine_(REG_BG3PA_ADDR, (union MtxFx22 *)matrix, 0, 0, 0, 0);
    GFL_HEAP_Free(view->screenBuf);
    GFL_HEAP_Free(view->noSignalHalf);
    GFL_HEAP_Free(view->noSignalFull);
    if (eidos_ctvt_camera_owned(view)) {
        GFL_HEAP_Free(view->cropBuf);
        GFL_HEAP_Free(view->spareBufA);
        GFL_HEAP_Free(view->spareBufB);
        CTVT_CAMERA_Delete(view->camera);
        GFL_HEAP_DeleteChecked(110);
    }
    GFL_HEAP_Free(view);
}

void CTVT_CAMVIEW_Update(char *unused, CtvtCamView *view)
{
    u8 i;
    if (view->layoutDirty == 0) {
        for (i = 0; i < 4; i++) {
            if (CTVT_CAMVIEW_StepWindow(view, &view->window[i]) == 1) {
                view->dirtyMask |= (u8)(1 << i);
                break;
            }
        }
    }
    if (eidos_ctvt_camera_owned(view) && COMM_TVT_SYS_IsNetIdle() == 1)
        CTVT_CAMERA_UpdateShutterSound(view->camera);
    if (view->revealY < 0xc0 && view->revealing == 0) {
        view->revealY += 8;
        *((volatile u16 *)bw_ds_ptr(REG_WIN0H_ADDR)) = 0x00ff;
        *((volatile u16 *)bw_ds_ptr(REG_WIN0V_ADDR)) = view->revealY;
        *((volatile u16 *)bw_ds_ptr(REG_WIN1H_ADDR)) = 0x8000;
        *((volatile u16 *)bw_ds_ptr(REG_WIN1V_ADDR)) = view->revealY;
    }
}

void CTVT_CAMVIEW_StopCapture(struct CtvtWork *unused, CtvtCamView *view)
{
    if (eidos_ctvt_camera_owned(view) && COMM_TVT_SYS_IsNetIdle() == 1)
        CTVT_CAMERA_StopCapture(view->camera);
}

int CTVT_CAMVIEW_IsShutterIdle(struct CtvtWork *unused, CtvtCamView *view)
{
    if (!eidos_ctvt_camera_owned(view) || COMM_TVT_SYS_IsNetIdle() != 1)
        return 1;
    return CTVT_CAMERA_IsShutterSoundIdle(view->camera);
}

void CTVT_CAMVIEW_SetCameraEffect(struct CtvtWork *unused,
                                  struct CtvtCamView *opaqueView, int effect)
{
    CtvtCamView *view = (CtvtCamView *)opaqueView;
    int r;
    if (!eidos_ctvt_camera_owned(view) || COMM_TVT_SYS_IsNetIdle() != 1)
        return;
    r = OS_IsRunOnTwl();
    if (r == 1)
        CAMERA_I2CEffectExCore(3, 3, effect);
}

void CTVT_CAMVIEW_RequestShutterSound0(int unused, CtvtCamView *view)
{
    if (!eidos_ctvt_camera_owned(view) || COMM_TVT_SYS_IsNetIdle() != 1)
        return;
    CTVT_CAMERA_RequestShutterSound0(view->camera);
    view->shutterReq0 = 1;
}

void CTVT_CAMVIEW_RequestShutterSound1(struct CtvtWork *unused, CtvtCamView *view)
{
    if (!eidos_ctvt_camera_owned(view) || COMM_TVT_SYS_IsNetIdle() != 1 ||
        view->shutterReq0 != 1 ||
        view->shutterReq1 != 0)
        return;
    CTVT_CAMERA_RequestShutterSound1(view->camera);
    view->shutterReq1 = 1;
}
