#include "GLInterop.h"
#include <iostream>

// Missing wglext definitions if not provided by Qt headers
#ifndef WGL_ACCESS_READ_WRITE_NV
#define WGL_ACCESS_READ_WRITE_NV 0x0001
#endif
#ifndef WGL_ACCESS_READ_ONLY_NV
#define WGL_ACCESS_READ_ONLY_NV 0x0000
#endif

GLInterop::GLInterop()
    : m_hInteropDevice(nullptr), m_initialized(false),
      wglDXOpenDeviceNV(nullptr), wglDXCloseDeviceNV(nullptr),
      wglDXRegisterObjectNV(nullptr), wglDXUnregisterObjectNV(nullptr),
      wglDXLockObjectsNV(nullptr), wglDXUnlockObjectsNV(nullptr) {}

GLInterop::~GLInterop() {
  if (m_hInteropDevice) {
    if (wglDXCloseDeviceNV) {
      wglDXCloseDeviceNV(m_hInteropDevice);
    }
  }
}

bool GLInterop::Initialize(ID3D11Device *d3dDevice) {
  if (!LoadExtensions()) {
    std::cerr << "WGL_NV_DX_interop extension not found." << std::endl;
    return false;
  }

  m_hInteropDevice = wglDXOpenDeviceNV(d3dDevice);
  if (!m_hInteropDevice) {
    std::cerr << "wglDXOpenDeviceNV failed. Error: " << GetLastError()
              << std::endl;
    return false;
  }

  m_initialized = true;
  return true;
}

bool GLInterop::LoadExtensions() {
  // We need a current context to load extensions via wglGetProcAddress
  // QOpenGLWindow should have made context current before calling this.

  wglDXOpenDeviceNV =
      (PFNWGLDXOPENDEVICENVPROC)wglGetProcAddress("wglDXOpenDeviceNV");
  wglDXCloseDeviceNV =
      (PFNWGLDXCLOSEDEVICENVPROC)wglGetProcAddress("wglDXCloseDeviceNV");
  wglDXRegisterObjectNV =
      (PFNWGLDXREGISTEROBJECTNVPROC)wglGetProcAddress("wglDXRegisterObjectNV");
  wglDXUnregisterObjectNV = (PFNWGLDXUNREGISTEROBJECTNVPROC)wglGetProcAddress(
      "wglDXUnregisterObjectNV");
  wglDXLockObjectsNV =
      (PFNWGLDXLOCKOBJECTSNVPROC)wglGetProcAddress("wglDXLockObjectsNV");
  wglDXUnlockObjectsNV =
      (PFNWGLDXUNLOCKOBJECTSNVPROC)wglGetProcAddress("wglDXUnlockObjectsNV");

  if (!wglDXOpenDeviceNV || !wglDXCloseDeviceNV || !wglDXRegisterObjectNV ||
      !wglDXUnregisterObjectNV || !wglDXLockObjectsNV ||
      !wglDXUnlockObjectsNV) {
    return false;
  }
  return true;
}

HANDLE GLInterop::RegisterTexture(ID3D11Texture2D *d3dTexture,
                                  GLuint glTextureId) {
  if (!m_initialized || !d3dTexture)
    return nullptr;

  // GL_TEXTURE_2D is 0x0DE1
  HANDLE hHandle =
      wglDXRegisterObjectNV(m_hInteropDevice, d3dTexture, glTextureId,
                            GL_TEXTURE_2D, WGL_ACCESS_READ_ONLY_NV);

  if (!hHandle) {
    DWORD err = GetLastError();
    std::cerr << "wglDXRegisterObjectNV failed. Error: " << err << std::endl;

    // Common errors:
    // ERROR_INVALID_HANDLE (6): d3dTexture or device invalid
    // ERROR_OPEN_FAILED (110): Sharing failed?
    // GL could fail too.
  }

  return hHandle;
}

bool GLInterop::UnregisterObject(HANDLE hObject) {
  if (!m_initialized || !hObject)
    return false;
  return wglDXUnregisterObjectNV(m_hInteropDevice, hObject);
}

bool GLInterop::Lock(HANDLE hObject) {
  if (!m_initialized || !hObject)
    return false;
  return wglDXLockObjectsNV(m_hInteropDevice, 1, &hObject);
}

bool GLInterop::Unlock(HANDLE hObject) {
  if (!m_initialized || !hObject)
    return false;
  return wglDXUnlockObjectsNV(m_hInteropDevice, 1, &hObject);
}
