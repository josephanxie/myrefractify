#pragma once

// Use Qt's OpenGL header which handles platform specifics correctly
#include <QOpenGLFunctions>
#include <d3d11.h>
#include <string>
// windows.h is strictly not needed if d3d11.h is included, but for HANDLE etc.
// It is already included by d3d11.h usually.
// NOMINMAX is defined in CMakeLists.txt now.

// WGL_NV_DX_interop definitions
typedef HANDLE(WINAPI *PFNWGLDXOPENDEVICENVPROC)(void *dxDevice);
typedef BOOL(WINAPI *PFNWGLDXCLOSEDEVICENVPROC)(HANDLE hDevice);
typedef HANDLE(WINAPI *PFNWGLDXREGISTEROBJECTNVPROC)(HANDLE hDevice,
                                                     void *dxObject,
                                                     GLuint name, GLenum type,
                                                     GLenum access);
typedef BOOL(WINAPI *PFNWGLDXUNREGISTEROBJECTNVPROC)(HANDLE hDevice,
                                                     HANDLE hObject);
typedef BOOL(WINAPI *PFNWGLDXLOCKOBJECTSNVPROC)(HANDLE hDevice, GLint count,
                                                HANDLE *hObjects);
typedef BOOL(WINAPI *PFNWGLDXUNLOCKOBJECTSNVPROC)(HANDLE hDevice, GLint count,
                                                  HANDLE *hObjects);

class GLInterop {
public:
  GLInterop();
  ~GLInterop();

  bool Initialize(ID3D11Device *d3dDevice);

  // Register a D3D11 texture with OpenGL. Returns a GL object handle.
  // glTextureId must be a generated GL texture name.
  HANDLE RegisterTexture(ID3D11Texture2D *d3dTexture, GLuint glTextureId);

  bool UnregisterObject(HANDLE hObject);

  bool Lock(HANDLE hObject);
  bool Unlock(HANDLE hObject);

  bool IsSupported() const { return m_initialized; }

private:
  HANDLE m_hInteropDevice;
  bool m_initialized;

  // Function Pointers
  PFNWGLDXOPENDEVICENVPROC wglDXOpenDeviceNV;
  PFNWGLDXCLOSEDEVICENVPROC wglDXCloseDeviceNV;
  PFNWGLDXREGISTEROBJECTNVPROC wglDXRegisterObjectNV;
  PFNWGLDXUNREGISTEROBJECTNVPROC wglDXUnregisterObjectNV;
  PFNWGLDXLOCKOBJECTSNVPROC wglDXLockObjectsNV;
  PFNWGLDXUNLOCKOBJECTSNVPROC wglDXUnlockObjectsNV;

  bool LoadExtensions();
};
