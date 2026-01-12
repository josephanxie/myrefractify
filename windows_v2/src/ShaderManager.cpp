#include "ShaderManager.h"
#include <iostream>

ShaderManager::ShaderManager()
    : m_program(nullptr), m_locSigmaBlue(0), m_locSigmaGreen(0),
      m_locHorizontal(0), m_locPixelWidth(0), m_locPixelHeight(0),
      m_locTexture(0), m_locStrength(0) {}

ShaderManager::~ShaderManager() {
  // unique_ptr handles deletion
}

bool ShaderManager::Initialize() {
  initializeOpenGLFunctions();

  m_program = std::make_unique<QOpenGLShaderProgram>();

  // Load shaders from resources
  if (!m_program->addShaderFromSourceFile(QOpenGLShader::Vertex,
                                          ":/shaders/blur.vert")) {
    std::cerr << "Vertex shader compilation failed!" << std::endl;
    std::cerr << m_program->log().toStdString() << std::endl;
    return false;
  }
  if (!m_program->addShaderFromSourceFile(QOpenGLShader::Fragment,
                                          ":/shaders/blur.frag")) {
    std::cerr << "Fragment shader compilation failed!" << std::endl;
    std::cerr << m_program->log().toStdString() << std::endl;
    return false;
  }

  if (!m_program->link()) {
    std::cerr << "Shader link failed!" << std::endl;
    std::cerr << m_program->log().toStdString() << std::endl;
    return false;
  }

  m_locTexture = m_program->uniformLocation("screenTexture");
  m_locSigmaBlue = m_program->uniformLocation("sigmaBlue");
  m_locSigmaGreen = m_program->uniformLocation("sigmaGreen");
  m_locHorizontal = m_program->uniformLocation("horizontal");
  m_locPixelWidth = m_program->uniformLocation("pixelWidth");
  m_locPixelHeight = m_program->uniformLocation("pixelHeight");
  m_locStrength = m_program->uniformLocation("strength");

  InitGeometry();
  return true;
}

void ShaderManager::InitGeometry() {
  // Vertices for Quad (TRIANGLE_FAN)
  // Logic:
  // TGA shows D3D Texture is UPRIGHT (Top is Top).
  // Screen output is UPSIDE DOWN (Top is Bottom).
  // We need to draw the texture Upside Down to correct it.

  // To draw Upside Down:
  // Top Screen Row (Y=1) should map to Bottom Texture Row (V=0).
  // Bottom Screen Row (Y=-1) should map to Top Texture Row (V=1).

  float vertices[] = {// Position (x,y,z)     // TexCoord (u,v)
                      // Standard Mapping logic:
                      // UV(0,0) is Image Bottom (based on previous test).
                      // UV(0,1) is Image Top.
                      // We want Screen Top (TL/TR) to show Image Top (UV v=1).

                      // 0. TL Screen (-1, 1) -> UV (0, 1)
                      -1.0f, 1.0f, 0.0f, 0.0f, 1.0f,

                      // 1. TR Screen ( 1, 1) -> UV (1, 1)
                      1.0f, 1.0f, 0.0f, 1.0f, 1.0f,

                      // 2. BR Screen ( 1,-1) -> UV (1, 0)
                      1.0f, -1.0f, 0.0f, 1.0f, 0.0f,

                      // 3. BL Screen (-1,-1) -> UV (0, 0)
                      -1.0f, -1.0f, 0.0f, 0.0f, 0.0f};

  m_vao.create();
  m_vao.bind();

  m_vbo.create();
  m_vbo.bind();
  m_vbo.allocate(vertices, sizeof(vertices));

  // Attribute 0: Position (3 floats)
  m_program->enableAttributeArray(0);
  m_program->setAttributeBuffer(0, GL_FLOAT, 0, 3, 5 * sizeof(float));

  // Attribute 1: TexCoord (2 floats)
  m_program->enableAttributeArray(1);
  m_program->setAttributeBuffer(1, GL_FLOAT, 3 * sizeof(float), 2,
                                5 * sizeof(float));

  m_vao.release();
  m_vbo.release();
}

bool ShaderManager::Bind() {
  if (m_program)
    return m_program->bind();
  return false;
}

void ShaderManager::Release() {
  if (m_program)
    m_program->release();
}

void ShaderManager::SetResolution(int width, int height) {
  if (m_program) {
    m_program->setUniformValue(m_locPixelWidth, 1.0f / (float)width);
    m_program->setUniformValue(m_locPixelHeight, 1.0f / (float)height);
  }
}

void ShaderManager::SetSigma(float blue, float green) {
  if (m_program) {
    m_program->setUniformValue(m_locSigmaBlue, blue);
    m_program->setUniformValue(m_locSigmaGreen, green);
  }
}

void ShaderManager::SetDirection(bool horizontal) {
  if (m_program)
    m_program->setUniformValue(m_locHorizontal, horizontal);
}

void ShaderManager::SetStrength(float strength) {
  if (m_program)
    m_program->setUniformValue(m_locStrength, strength);
}

void ShaderManager::SetTexture(GLuint textureId) {
  if (m_program) {
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, textureId);
    m_program->setUniformValue(m_locTexture, 0);
  }
}

void ShaderManager::DrawQuad() {
  if (m_vao.isCreated()) {
    QOpenGLVertexArrayObject::Binder binder(&m_vao);
    glDrawArrays(GL_TRIANGLE_FAN, 0, 4);
  }
}
