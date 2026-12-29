/* Appended only to the private v8 local multiplayer page. The version
 * counter covers this steering hint and the associated pose together. */
typedef struct {
    uint32_t tick,serial;
    float aim[3],remaining;
    uint16_t yaw;
    uint32_t frames;
    float origin[3];
} TrekHint;
static TrekHint trek_hint(uint32_t en,uint32_t info,uint32_t sample);
