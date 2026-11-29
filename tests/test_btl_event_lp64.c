/*
 * Runtime regression for the native ov093 battle-event state shared by the
 * game translation unit and its dispatcher patch.
 *
 * The test is compiled with the generated ov093 forced-include headers so
 * its calls use the same overlay symbol aliases as the production objects.
 */
#include "btl_event.h"
#include "btl_field.h"
#include "btl_pokeparam.h"
#include "btl_server_flow.h"

#include <stdio.h>

static int g_handler_calls;
static int g_ratio = 0x2000;

void MI_CpuFill8(void *dest, u8 value, u32 size)
{
    unsigned char *bytes = (unsigned char *)dest;
    unsigned int i;
    for (i = 0; i < size; i++) bytes[i] = (unsigned char)value;
}

void bw_bh_enter(int type, int id, int handler)
{
    (void)type;
    (void)id;
    (void)handler;
}

void bw_bh_leave(void) {}

int bw_bh_row_end(int type, int id, int row)
{
    (void)type;
    (void)id;
    return row + 1;
}

int bw_bh_ratio(int ratio)
{
    (void)ratio;
    return g_ratio;
}

struct BtlPokeParam *BTL_SERVER_FLOW_GetPokeParam(BtlServerFlow *flow,
                                                   int pokeId)
{
    (void)flow;
    (void)pokeId;
    return NULL;
}

int BTL_POKEPARAM_HasSick(struct BtlPokeParam *param, int sickIndex)
{
    (void)param;
    (void)sickIndex;
    return 0;
}

int BTL_POKEPARAM_TestTurnFlag(struct BtlPokeParam *param, u32 flag)
{
    (void)param;
    (void)flag;
    return 0;
}

int BTL_FIELD_IsStaticSlotInUse(int arg)
{
    (void)arg;
    return 0;
}

static void handler(struct BtlEventFactor *factor, void *context, u8 ownerId,
                    void *work)
{
    (void)factor;
    (void)context;
    (void)ownerId;
    (void)work;
    g_handler_calls++;
}

static int fail(const char *reason)
{
    fprintf(stderr, "test_btl_event_lp64: %s\n", reason);
    return 1;
}

int main(void)
{
    static const BtlEventHandler handlers[] = {
        {0x345, handler},
    };
    struct BtlEventFactor *factor;
    int value;

    BTL_EVENT_InitFactorList();
    factor = BTL_EVENT_AddFactor(1, 0x1234, 0, 0, 2, handlers, 1);
    if (factor == NULL) return fail("AddFactor did not register the event");
    BTL_EVENT_DispatchEvent(NULL, 0x345);
    if (g_handler_calls != 1)
        return fail("dispatcher did not invoke the registered handler");

    BTL_EVENT_SetVarRanged(0x456, 100, 0, 1000);
    BTL_EVENT_MultiplyVar(0x456, 0x1000);
    if (!BTL_EVENT_TryGetVar(0x456, &value) || value != 200)
        return fail("MultiplyVar did not update the shared native var stack");

    puts("test_btl_event_lp64: passed");
    return 0;
}
