#include "OrderBridge.h"
#include <iostream>

extern "C" {

// Minimal stub: replace with actual MT5 Manager API / ZeroMQ / Named Pipe I/O
OrderResult send_order(const OrderRequest* req) {
    OrderResult res{};
    if (!req) { res.success = false; res.retcode = -1; return res; }
    std::cout << "[C++ Bridge] " << req->action << " " << req->symbol
              << " vol=" << req->volume << " sl=" << req->sl
              << " tp=" << req->tp << std::endl;
    // TODO: forward to MT5 via named pipe / broker FIX API
    res.success = true;
    res.retcode = 10009;   // TRADE_RETCODE_DONE
    res.ticket = 0;
    return res;
}

} // extern "C"