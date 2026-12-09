#pragma once
#include <string>
#include <cstdint>

struct OrderRequest {
    std::string symbol;
    std::string action;   // BUY / SELL / CLOSE
    double volume;
    double sl;
    double tp;
};

struct OrderResult {
    bool success;
    int  retcode;
    uint64_t ticket;
};