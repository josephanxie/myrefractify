cmake_minimum_required(VERSION 3.16)
project(RefractifyWindows)

# Ensure Windows 10+
add_definitions(-D_WIN32_WINNT=0x0A00)
add_definitions(-DNOMINMAX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

# Find Qt
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets OpenGL OpenGLWidgets)

# Include directories
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/src)

# Source files
set(SOURCES
    src/main.cpp
    src/OverlayWindow.cpp
    src/OverlayWindow.h
    src/ControlWindow.cpp
    src/ControlWindow.h
    src/RefractifyLogic.cpp
    src/RefractifyLogic.h
    src/D3DCapture.cpp
    src/D3DCapture.h
    src/GLInterop.cpp
    src/GLInterop.h
    src/ShaderManager.cpp
    src/ShaderManager.h
    src/shaders.qrc
)

# Executable
add_executable(RefractifyWindows ${SOURCES})

# Libraries
target_link_libraries(RefractifyWindows PRIVATE 
    Qt6::Core 
    Qt6::Gui 
    Qt6::Widgets 
    Qt6::OpenGL 
    Qt6::OpenGLWidgets
    d3d11
    dxgi
    dxguid
    opengl32
)
