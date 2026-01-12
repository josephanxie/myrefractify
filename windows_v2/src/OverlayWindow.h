#ifndef OVERLAYWINDOW_H
#define OVERLAYWINDOW_H

#include "D3DCapture.h"
#include "GLInterop.h"
#include "RefractifyLogic.h"
#include "ShaderManager.h"
#include <QOpenGLFramebufferObject>
#include <QOpenGLFunctions>
#include <QOpenGLWidget>
#include <QTimer>
#include <memory>

class OverlayWindow : public QOpenGLWidget, protected QOpenGLFunctions {
  Q_OBJECT

public:
  explicit OverlayWindow(QWidget *parent = nullptr);
  ~OverlayWindow() override;

  void SetDiag(float diagInch);
  void SetDistance(float distCm);
  void SetPupil(float pupilMm);
  void SetStrength(float strength);
  void SetFPS(int fps);

protected:
  void initializeGL() override;
  void resizeGL(int w, int h) override;
  void paintGL() override;
  void showEvent(QShowEvent *event) override;

private slots:
  void updateLoop();

private:
  void SetExcludeFromCapture(bool exclude);
  void cleanupInterop();

  std::unique_ptr<RefractifyLogic> m_logic;
  std::unique_ptr<D3DCapture> m_capture;
  std::unique_ptr<GLInterop> m_interop;
  std::unique_ptr<ShaderManager> m_shaders;
  std::unique_ptr<QOpenGLFramebufferObject> m_fbo;

  float m_diagInch = 24.0f;
  float m_distCm = 50.0f;
  float m_pupilMm = 6.5f;
  float m_strength = 0.3f;

  int m_viewportW = 0;
  int m_viewportH = 0;

  GLuint m_glTextureId;
  HANDLE m_hInteropHandle;
  ID3D11Texture2D *m_currentD3DTexture;

  QTimer *m_timer;
};

#endif // OVERLAYWINDOW_H
