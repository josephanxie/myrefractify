#include "OverlayWindow.h"
#include <QGuiApplication>
#include <QScreen>
#include <Windows.h>
#include <iostream>

#ifndef WDA_EXCLUDEFROMCAPTURE
#define WDA_EXCLUDEFROMCAPTURE 0x00000011
#endif
#ifndef WDA_NONE
#define WDA_NONE 0x00000000
#endif

OverlayWindow::OverlayWindow(QWidget *parent)
    : QOpenGLWidget(parent), m_glTextureId(0), m_hInteropHandle(nullptr),
      m_currentD3DTexture(nullptr) {
  setWindowFlags(Qt::FramelessWindowHint | Qt::WindowStaysOnTopHint | Qt::Tool |
                 Qt::WindowTransparentForInput);
  setAttribute(Qt::WA_TranslucentBackground);
  setAttribute(Qt::WA_NoSystemBackground);
  setAttribute(Qt::WA_AlwaysStackOnTop);
  setStyleSheet("background: transparent;");

  m_logic = std::make_unique<RefractifyLogic>();

  m_diagInch = 24.0;
  m_distCm = 50.0;
  m_pupilMm = 6.5;
  m_strength = 0.0; // Default off until slider moves

  m_timer = new QTimer(this);
  connect(m_timer, &QTimer::timeout, this, &OverlayWindow::updateLoop);
}

OverlayWindow::~OverlayWindow() {
  makeCurrent();
  cleanupInterop();
  if (m_glTextureId)
    glDeleteTextures(1, &m_glTextureId);
  m_shaders.reset();
  m_capture.reset();
  m_interop.reset();
  m_fbo.reset();
}

void OverlayWindow::SetDiag(float diagInch) { m_diagInch = diagInch; }
void OverlayWindow::SetDistance(float distCm) { m_distCm = distCm; }
void OverlayWindow::SetPupil(float pupilMm) { m_pupilMm = pupilMm; }
void OverlayWindow::SetStrength(float strength) { m_strength = strength; }
void OverlayWindow::SetFPS(int fps) {
  if (m_timer)
    m_timer->setInterval(1000 / std::max(1, fps));
}

void OverlayWindow::SetExcludeFromCapture(bool exclude) {
  HWND hwnd = (HWND)winId();
  DWORD affinity = exclude ? WDA_EXCLUDEFROMCAPTURE : WDA_NONE;
  if (SetWindowDisplayAffinity(hwnd, affinity)) {
    std::cout << "SetWindowDisplayAffinity(" << exclude << ") Success."
              << std::endl;
  } else {
    std::cerr << "SetWindowDisplayAffinity Failed." << std::endl;
  }
}

void OverlayWindow::showEvent(QShowEvent *event) {
  QOpenGLWidget::showEvent(event);

  // Start capture timer immediately
  if (m_timer)
    m_timer->start(33);

  // Set display affinity after short delay - AFTER first frame is captured
  // This allows DDA to get an initial frame before we exclude ourselves
  QTimer::singleShot(500, this, [this]() {
    SetExcludeFromCapture(true);
    std::cout << "Affinity set after capture started" << std::endl;
  });
}

void OverlayWindow::initializeGL() {
  initializeOpenGLFunctions();

  m_capture = std::make_unique<D3DCapture>();
  if (!m_capture->Initialize(0)) {
    m_capture.reset();
  }

  m_interop = std::make_unique<GLInterop>();
  ID3D11Device *device = m_capture ? m_capture->GetDevice() : nullptr;
  if (device)
    m_interop->Initialize(device);

  m_shaders = std::make_unique<ShaderManager>();
  m_shaders->Initialize();

  glGenTextures(1, &m_glTextureId);
  glBindTexture(GL_TEXTURE_2D, m_glTextureId);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
  glBindTexture(GL_TEXTURE_2D, 0);
}

void OverlayWindow::resizeGL(int w, int h) {
  std::cout << "resizeGL called: w=" << w << ", h=" << h << std::endl;
  float dpr = devicePixelRatioF();
  std::cout << "Device pixel ratio: " << dpr << std::endl;

  // CRITICAL: OpenGL viewport needs PHYSICAL pixels, not logical pixels
  int physical_w = static_cast<int>(w * dpr);
  int physical_h = static_cast<int>(h * dpr);

  std::cout << "Setting viewport to physical pixels: " << physical_w << "x"
            << physical_h << std::endl;

  glViewport(0, 0, physical_w, physical_h);
  if (m_shaders)
    m_shaders->SetResolution(physical_w, physical_h);
  // Recreate FBO with physical pixel dimensions
  m_fbo = std::make_unique<QOpenGLFramebufferObject>(
      physical_w, physical_h, QOpenGLFramebufferObject::CombinedDepthStencil);
}

void OverlayWindow::cleanupInterop() {
  if (m_hInteropHandle) {
    if (m_interop) {
      m_interop->Unlock(m_hInteropHandle);
      m_interop->UnregisterObject(m_hInteropHandle);
    }
    m_hInteropHandle = nullptr;
  }
}

void OverlayWindow::updateLoop() {
  static int callCount = 0;
  if (callCount % 60 == 0) {
    std::cout << "updateLoop called, count=" << callCount << std::endl;
  }
  callCount++;

  if (!m_capture) {
    std::cout << "No capture object!" << std::endl;
    update();
    return;
  }

  ID3D11Texture2D *d3dTex = m_capture->AcquireNextFrame(0);
  if (!d3dTex) {
    if (callCount % 60 == 0) {
      std::cout << "AcquireNextFrame returned nullptr" << std::endl;
    }
    cleanupInterop();
    m_currentD3DTexture = nullptr;
    update();
    return;
  }

  if (callCount % 60 == 0) {
    std::cout << "Got D3D texture: " << (void *)d3dTex << std::endl;
  }

  if (m_currentD3DTexture != d3dTex) {
    std::cout << "New texture detected, cleaning up interop" << std::endl;
    cleanupInterop();
    m_currentD3DTexture = d3dTex;
  }
  update();
}

void OverlayWindow::paintGL() {
  // Clear to transparent is default, but ensuring it is good practice
  // However, we draw FULL SCREEN quad, so clear isn't strictly necessary if
  // alpha blending is handled by shader + Qt

  static int frameCount = 0;
  if (frameCount % 60 == 0) {
    std::cout << "paintGL: width()=" << width() << ", height()=" << height()
              << std::endl;
  }
  frameCount++;

  if (!m_currentD3DTexture || !m_shaders) {
    // If nothing to draw, clear to transparent
    glClearColor(0.0f, 0.0f, 0.0f, 0.0f);
    glClear(GL_COLOR_BUFFER_BIT);
    return;
  }

  if (m_strength <= 0.01f) {
    // If strength 0, draw transparent
    glClearColor(0.0f, 0.0f, 0.0f, 0.0f);
    glClear(GL_COLOR_BUFFER_BIT);
    return;
  }

  // Interop - register once, not every frame
  if (!m_hInteropHandle && m_interop && m_interop->IsSupported()) {
    m_hInteropHandle =
        m_interop->RegisterTexture(m_currentD3DTexture, m_glTextureId);
    if (!m_hInteropHandle) {
      std::cout << "Failed to register interop texture!" << std::endl;
      return;
    }
  }

  if (m_hInteropHandle && !m_interop->Lock(m_hInteropHandle)) {
    std::cout << "Failed to lock interop!" << std::endl;
    return;
  }

  // DIAGNOSTIC: Save OpenGL texture as TGA
  static bool glSaved = false;
  if (!glSaved && m_hInteropHandle) {
    glSaved = true;

    glBindTexture(GL_TEXTURE_2D, m_glTextureId);
    GLint width, height;
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
    glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);

    std::vector<unsigned char> pixels(width * height * 4);
    glGetTexImage(GL_TEXTURE_2D, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());

    // Save as TGA
    FILE *file = fopen("gl_texture.tga", "wb");
    if (file) {
      unsigned char header[18] = {0};
      header[2] = 2;
      header[12] = width & 0xFF;
      header[13] = (width >> 8) & 0xFF;
      header[14] = height & 0xFF;
      header[15] = (height >> 8) & 0xFF;
      header[16] = 32;
      header[17] = 0x20;
      fwrite(header, 1, 18, file);
      fwrite(pixels.data(), 1, width * height * 4, file);
      fclose(file);
      std::cout << "[SAVED] gl_texture.tga" << std::endl;
    }
  }

  // Logic
  auto [blurB, blurG] = m_logic->calculate_blur_radii(
      width(), height(), m_diagInch, m_distCm, m_pupilMm);

  m_shaders->Bind();
  m_shaders->SetResolution(width(), height());

  // Use FBO for 2-Pass Blur if available
  if (m_fbo && m_fbo->isValid()) {
    // PASS 1: Horizontal Blur -> FBO
    m_fbo->bind();

    float dpr = devicePixelRatioF();
    int physical_w = static_cast<int>(width() * dpr);
    int physical_h = static_cast<int>(height() * dpr);

    glViewport(0, 0, physical_w, physical_h);
    glClearColor(0, 0, 0, 0);
    glClear(GL_COLOR_BUFFER_BIT);

    m_shaders->SetSigma(blurB, blurG);
    m_shaders->SetStrength(
        1.0f); // Opaque intermediate to avoid double alpha blending
    m_shaders->SetDirection(true); // Horizontal

    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, m_glTextureId);
    m_shaders->SetTexture(m_glTextureId);

    m_shaders->DrawQuad();
    m_fbo->release();

    // PASS 2: Vertical Blur -> Screen
    // makeCurrent() is implied
    // Reuse dpr, physical_w, physical_h from above
    glViewport(0, 0, physical_w, physical_h);

    // We are drawing into QOpenGLWidget's framebuffer.
    // We want to BLEND with background?
    // QOpenGLWidget handles stacking. We output vec4(color, alpha).
    // We do NOT need to glClear if we overwrite pixels?
    // But we are transparent. We overwrite with alpha.
    // So glClear is safer to remove previous frame artifacts?
    // Actually QOpenGLWidget auto-clears?
    // Let's clear to be safe.
    glClearColor(0.0f, 0.0f, 0.0f, 0.0f);
    glClear(GL_COLOR_BUFFER_BIT);

    m_shaders->SetDirection(false);     // Vertical
    m_shaders->SetStrength(m_strength); // Final Alpha

    glBindTexture(GL_TEXTURE_2D, m_fbo->texture());
    m_shaders->SetTexture(m_fbo->texture());

    m_shaders->DrawQuad();

  } else {
    // Fallback: Single Pass (Horizontal Only)
    glClearColor(0.0f, 0.0f, 0.0f, 0.0f);
    glClear(GL_COLOR_BUFFER_BIT);

    m_shaders->SetSigma(blurB, blurG);
    m_shaders->SetStrength(m_strength);
    m_shaders->SetDirection(true);
    glBindTexture(GL_TEXTURE_2D, m_glTextureId);
    m_shaders->SetTexture(m_glTextureId);
    m_shaders->DrawQuad();
  }

  m_shaders->Release();
  glBindTexture(GL_TEXTURE_2D, 0);

  if (m_hInteropHandle)
    m_interop->Unlock(m_hInteropHandle);
}
