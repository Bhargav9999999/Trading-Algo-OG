#include <atomic>

// Thread-safe kill switch
static std::atomic<bool> g_kill_switch{false};

extern "C" {

void set_kill_switch(bool value) {
    g_kill_switch.store(value);
}

bool is_kill_switch_active() {
    return g_kill_switch.load();
}

} // extern "C"