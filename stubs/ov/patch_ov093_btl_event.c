/*
 * patches: src/game/ov093/btl_event.c BTL_EVENT_DispatchToFactors BTL_EVENT_MultiplyVar
 *
 * The battle tells sdk/battle_handlers.c which move, ability or item a
 * running handler belongs to (the factor's type and key, and the
 * handler's row in its table), around each handler call, so a mod's
 * numbers for that id (eidos/tables/*_handlers.txt) reach the places the
 * handler uses a number.  Calls nest: a handler's command can dispatch
 * more events.  BTL_EVENT_MultiplyVar is one such place (`ratio`).
 * The game runs the first row of a factor that answers an event; a
 * factor of several bases (`165 = 22 + 2`) runs the first row of each
 * base, in line order (bw_bh_row_end).
 * Otherwise both functions are the game's own.
 *
 * symbols:
 *   gBtlEventFactorList  0x021F3CB0  data  a4
 *   gBtlEventVarStack    0x021F3ECC  data  a4
 */

#include "btl_event_types.h"

#if __SIZEOF_POINTER__ > 4
#undef gBtlEventFactorList
#undef gBtlEventVarStack
extern struct BtlEventFactorList bw_native_ov093_gBtlEventFactorList;
extern struct BtlEventVarStack bw_native_ov093_gBtlEventVarStack;
#define gBtlEventFactorList bw_native_ov093_gBtlEventFactorList
#define gBtlEventVarStack bw_native_ov093_gBtlEventVarStack
_Static_assert(sizeof(struct BtlEventFactorList) == 0x438, "LP64 BtlEventFactorList layout");
_Static_assert(__builtin_offsetof(struct BtlEventFactorList, head) == 0x08, "LP64 BtlEventFactorList.head");
_Static_assert(__builtin_offsetof(struct BtlEventFactorList, usedCount) == 0x10, "LP64 BtlEventFactorList.usedCount");
_Static_assert(__builtin_offsetof(struct BtlEventFactorList, freePool) == 0x18, "LP64 BtlEventFactorList.freePool");
#endif

struct BtlServerFlow;

#if __SIZEOF_POINTER__ > 4
_Static_assert(__builtin_offsetof(struct BtlEventFactorList, dispatchDepth) == 0x00, "LP64 BtlEventFactorList.dispatchDepth");
_Static_assert(sizeof(struct BtlEventVarStack) == 0x728, "LP64 BtlEventVarStack layout");
_Static_assert(__builtin_offsetof(struct BtlEventVarStack, keys) == 0x04, "LP64 BtlEventVarStack.keys");
_Static_assert(__builtin_offsetof(struct BtlEventVarStack, values) == 0xC8, "LP64 BtlEventVarStack.values");
_Static_assert(__builtin_offsetof(struct BtlEventVarStack, maxValues) == 0x3C8, "LP64 BtlEventVarStack.maxValues");
_Static_assert(__builtin_offsetof(struct BtlEventVarStack, minValues) == 0x548, "LP64 BtlEventVarStack.minValues");
_Static_assert(__builtin_offsetof(struct BtlEventVarStack, modes) == 0x6C8, "LP64 BtlEventVarStack.modes");
#endif

int BTL_EVENT_IsEventBlocked(struct BtlServerFlow *context, struct BtlEventFactor *target, int eventId);
void BTL_EVENT_RemoveFactor(struct BtlEventFactor *factor);
int BTL_EVENT_FindVar(struct BtlEventVarStack *stack, int key);
int BTL_EVENT_ClampVar(struct BtlEventVarStack *stack, int index, int value);

/* sdk/battle_handlers.c */
extern void bw_bh_enter(int type, int id, int handler);
extern void bw_bh_leave(void);
extern int bw_bh_row_end(int type, int id, int row);
extern int bw_bh_ratio(int ratio);

void BTL_EVENT_DispatchToFactors(struct BtlServerFlow *context, int eventId, int factorType, int checkSkip)
{
    struct BtlEventFactor *factor;
    struct BtlEventFactor *next;
    BtlEventHandler *handler;
    const BtlEventHandler *handlers;
    u32 i;
    int count;
    int typeMismatch;
    u32 ownerId;
    int end;
    for (factor = gBtlEventFactorList.head; factor != 0; ) {
        next = factor->next;
        if (factor->running && !factor->keepRunning) goto advance;
        if (factor->suspended || factor->disabled) goto advance;
        typeMismatch = (factorType != BTL_EVENT_TYPE_ANY) && (factor->factorType != factorType);
        if (typeMismatch) goto advance;
        if (factor->addDepth != 0 && factor->addDepth >= gBtlEventFactorList.dispatchDepth) goto advance;
        if (!factor->active) goto advance;
        if (eventId == 0x73 && !factor->answersSpecial) goto advance;
        count = factor->handlerCount;
        handlers = factor->handlers;
        i = 0;
        for (; i < count; i++) {
            handler = (BtlEventHandler *)&handlers[i];
            if (eventId != handler->eventId) continue;
            if (checkSkip && BTL_EVENT_IsEventBlocked(context, factor, eventId)) break;
            factor->running = 1;
            ownerId = factor->ownerId;
            bw_bh_enter(factor->factorType, factor->key, (int)i);
            handler->handler(factor, context, ownerId, factor->work);
            bw_bh_leave();
            if (factor->keepRunning) factor->keepRunning = 0;
            else factor->running = 0;
            if (factor->removePending) {
                if (next != 0 && !next->active) next = factor->next;
                BTL_EVENT_RemoveFactor(factor);
                break;
            }
            /* (a joined table: the next base's rows; otherwise the game's stop) */
            end = bw_bh_row_end(factor->factorType, factor->key, (int)i);
            if (end <= (int)i) break;
            i = (u32)end - 1;
        }
advance:
        if (next == 0) break;
        if (next->active) factor = next;
        else factor = factor->next;
    }
}

void BTL_EVENT_MultiplyVar(int key, s32 multiplier)
{
    struct BtlEventVarStack *stack = &gBtlEventVarStack;
    int i = BTL_EVENT_FindVar(stack, key);

    multiplier = bw_bh_ratio(multiplier);   /* (a mod's `ratio` for the running id) */
    if (i >= 0 && stack->modes[i] == 3) {
        s32 value = stack->values[i];
        s64 product = (s64)value * (s64)multiplier;
        stack->values[i] = BTL_EVENT_ClampVar(stack, i, (s32)((product + 0x800) >> 12));
    }
}
