#version 330 core

layout(location = 0) in vec3 vertexPosition;
layout(location = 1) in vec2 vertexTexCoord;

out vec2 UV;

void main() {
    // CRITICAL FIX: QOpenGLWidget framebuffer is upside-down relative to Qt widgets
    // Flip Y position to match Qt's top-left origin coordinate system
    gl_Position = vec4(vertexPosition.x, -vertexPosition.y, vertexPosition.z, 1.0);
    UV = vertexTexCoord;
}
