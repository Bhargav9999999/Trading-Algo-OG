// Placeholder for Windows named-pipe server that reads framed JSON
// and calls send_order(). Compile only on Windows.
#ifdef _WIN32
#include <windows.h>
#include <thread>
#include <iostream>

void start_pipe_server(const std::string& pipe_name) {
    std::string full = "\\\\.\\pipe\\" + pipe_name;
    HANDLE h = CreateNamedPipeA(
        full.c_str(),
        PIPE_ACCESS_DUPLEX,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
        1, 4096, 4096, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) {
        std::cerr << "CreateNamedPipe failed\n";
        return;
    }
    ConnectNamedPipe(h, nullptr);
    // TODO: read framed JSON, parse, call send_order()
    CloseHandle(h);
}
#endif