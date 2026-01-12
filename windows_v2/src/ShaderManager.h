#pragma once

#include <QOpenGLBuffer>
#include <QOpenGLFunctions>
#include <QOpenGLShaderProgram>
#include <QOpenGLTexture>
#include <QOpenGLVertexArrayObject>
#include <memory>

class ShaderManager : protected QOpenGLFunctions {
public:
  ShaderManager();
  ~ShaderManager();

  bool Initialize();
  bool Bind();
  void Release();

  // Set uniforms
  void SetSigma(float blue, float green);
  void SetResolution(int width, int height);
  void SetTexture(GLuint textureId);
  void SetDirection(bool horizontal);
  void SetStrength(float strength);

  void DrawQuad();

private:
  std::unique_ptr<QOpenGLShaderProgram> m_program;
  QOpenGLBuffer m_vbo;
  QOpenGLVertexArrayObject m_vao;

  int m_locSigmaBlue;
  int m_locSigmaGreen;
  int m_locHorizontal;
  int m_locPixelWidth;
  int m_locPixelHeight;
  int m_locTexture; // Matches C++ implementation usage (renamed from
                    // locScreenTexture)
  int m_locStrength;

  void InitGeometry();
};
