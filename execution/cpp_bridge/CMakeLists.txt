cmake_minimum_required(VERSION 3.16)
project(OrderBridge LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(orderbridge SHARED
    src/OrderBridge.cpp
    src/NamedPipeServer.cpp
    src/RiskGuard.cpp
    src/Exports.cpp
)

target_include_directories(orderbridge PRIVATE include)

if(WIN32)
    target_link_libraries(orderbridge PRIVATE ws2_32)
endif()