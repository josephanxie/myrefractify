#include "D3DCapture.h"
#include <iostream>
#include <vector>

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")

using Microsoft::WRL::ComPtr;

// Helper to save BGRA texture as TGA
static void SaveBGRAasTGA(const char *filename, int width, int height,
                          const unsigned char *data, int pitch) {
  FILE *file = fopen(filename, "wb");
  if (!file)
    return;

  unsigned char header[18] = {0};
  header[2] = 2;
  header[12] = width & 0xFF;
  header[13] = (width >> 8) & 0xFF;
  header[14] = height & 0xFF;
  header[15] = (height >> 8) & 0xFF;
  header[16] = 32;
  header[17] = 0x20;
  fwrite(header, 1, 18, file);

  for (int y = 0; y < height; y++) {
    const unsigned char *row = data + y * pitch;
    for (int x = 0; x < width; x++) {
      unsigned char p[4] = {row[x * 4 + 2], row[x * 4 + 1], row[x * 4],
                            row[x * 4 + 3]};
      fwrite(p, 1, 4, file);
    }
  }
  fclose(file);
  std::cout << "[SAVED] " << filename << std::endl;
}

D3DCapture::D3DCapture() : m_outputIndex(0) {
  memset(&m_frameInfo, 0, sizeof(m_frameInfo));
}

D3DCapture::~D3DCapture() { ReleaseFrame(); }

bool D3DCapture::Initialize(int outputIndex) {
  std::cout << "D3DCapture::Initialize(" << outputIndex << ")" << std::endl;
  m_outputIndex = outputIndex;

  ComPtr<IDXGIFactory1> factory;
  HRESULT hr = CreateDXGIFactory1(__uuidof(IDXGIFactory1), &factory);
  if (FAILED(hr))
    return false;

  ComPtr<IDXGIAdapter1> adapter;
  for (UINT i = 0; factory->EnumAdapters1(i, &adapter) != DXGI_ERROR_NOT_FOUND;
       ++i) {
    DXGI_ADAPTER_DESC1 desc;
    adapter->GetDesc1(&desc);
    std::wcout << L"Checking Adapter " << i << L": " << desc.Description
               << std::endl;

    D3D_FEATURE_LEVEL featureLevels[] = {D3D_FEATURE_LEVEL_11_1,
                                         D3D_FEATURE_LEVEL_11_0};
    D3D_FEATURE_LEVEL actualLevel;
    ComPtr<ID3D11Device> testDevice;
    ComPtr<ID3D11DeviceContext> testContext;

    hr = D3D11CreateDevice(adapter.Get(), D3D_DRIVER_TYPE_UNKNOWN, nullptr,
                           D3D11_CREATE_DEVICE_BGRA_SUPPORT, featureLevels,
                           ARRAYSIZE(featureLevels), D3D11_SDK_VERSION,
                           &testDevice, &actualLevel, &testContext);

    if (FAILED(hr))
      continue;

    ComPtr<IDXGIOutput> output;
    hr = adapter->EnumOutputs(m_outputIndex, &output);
    if (FAILED(hr))
      continue;

    ComPtr<IDXGIOutput1> output1;
    hr = output.As(&output1);
    if (FAILED(hr))
      continue;

    ComPtr<IDXGIOutputDuplication> testDuplication;
    hr = output1->DuplicateOutput(testDevice.Get(), &testDuplication);
    if (SUCCEEDED(hr)) {
      m_device = testDevice;
      m_context = testContext;
      m_duplication = testDuplication;
      std::cout << "Success! Capture initialized on Adapter " << i << std::endl;
      return true;
    }
  }

  std::cerr << "Failed to find working adapter." << std::endl;
  return false;
}

ID3D11Texture2D *D3DCapture::AcquireNextFrame(int timeoutMs) {
  static int callCount = 0;
  static int successCount = 0;
  static int timeoutCount = 0;

  if (!m_duplication) {
    std::cout
        << "[D3D] Duplication reset detected, attempting re-initialization..."
        << std::endl;
    // Try to reinitialize
    if (!Initialize(m_outputIndex)) {
      std::cerr << "[D3D] Re-initialization failed!" << std::endl;
      return nullptr;
    }
    std::cout << "[D3D] Re-initialization successful!" << std::endl;
  }

  // CRITICAL: Must release previous frame BEFORE acquiring new one
  if (m_frameLocked) {
    if (callCount % 60 == 0) {
      std::cout << "[D3D] Releasing previous frame before new acquire"
                << std::endl;
    }
    ReleaseFrame();
  }

  ComPtr<IDXGIResource> desktopResource;
  HRESULT hr = m_duplication->AcquireNextFrame(timeoutMs, &m_frameInfo,
                                               &desktopResource);

  callCount++;

  if (hr == DXGI_ERROR_WAIT_TIMEOUT) {
    timeoutCount++;
    if (callCount % 60 == 0) {
      std::cout << "[D3D] AcquireNextFrame TIMEOUT (" << timeoutCount << "/"
                << callCount << ")" << std::endl;
    }
    // On timeout, copy current desktop to shared texture and return it
    if (m_acquiredTexture && m_sharedTexture) {
      m_context->CopyResource(m_sharedTexture.Get(), m_acquiredTexture.Get());
      if (callCount % 60 == 0) {
        std::cout << "[D3D] Copied from m_acquiredTexture to m_sharedTexture"
                  << std::endl;
      }
      return m_sharedTexture.Get();
    }
    if (m_sharedTexture) {
      if (callCount % 60 == 0) {
        std::cout << "[D3D] Returning cached m_sharedTexture" << std::endl;
      }
      return m_sharedTexture.Get();
    }
    return nullptr;
  }

  if (FAILED(hr)) {
    std::cerr << "[D3D] AcquireNextFrame FAILED with hr=" << std::hex << hr
              << std::dec << std::endl;

    // CRITICAL: DXGI_ERROR_INVALID_CALL (0x887a0001) means duplication is in
    // bad state
    if (hr == 0x887a0001) {
      std::cerr << "[D3D] INVALID_CALL detected - need to recreate duplication!"
                << std::endl;
      m_duplication.Reset();
      m_frameLocked = false;
      // Try to re-initialize on next call
      return m_sharedTexture ? m_sharedTexture.Get() : nullptr;
    }

    if (hr == DXGI_ERROR_ACCESS_LOST) {
      std::cerr << "[D3D] ACCESS_LOST - resetting duplication" << std::endl;
      m_duplication.Reset();
    }
    if (m_sharedTexture)
      return m_sharedTexture.Get();
    return nullptr;
  }

  // SUCCESS!
  successCount++;
  if (callCount % 60 == 0) {
    std::cout << "[D3D] AcquireNextFrame SUCCESS (" << successCount << "/"
              << callCount << ") FrameInfo.LastPresentTime="
              << m_frameInfo.LastPresentTime.QuadPart << std::endl;
  }

  // We successfully acquired a frame (or pointer update)
  m_frameLocked = true;

  hr = desktopResource.As(&m_acquiredTexture);
  if (FAILED(hr)) {
    // This happens if it was only a pointer update (resource is null)
    // We MUST still have m_frameLocked = true, so ReleaseFrame() will call
    // duplication->ReleaseFrame() next time. Return cached texture
    if (m_sharedTexture)
      return m_sharedTexture.Get();
    // If no cached texture yet, return nullptr
    // But we still hold the frame lock! ReleaseFrame() must be called next
    // cycle. Wait, if we return here, we might want to release immediately? No,
    // AcquireNextFrame contract says "ReleaseFrame before calling
    // AcquireAgain". So holding it is valid. BUT we usually release before
    // acquire. If we return Cached, caller will Display Cached. Next loop ->
    // ReleaseFrame(). Handles lock.
    return nullptr;
  }

  D3D11_TEXTURE2D_DESC desc;
  m_acquiredTexture->GetDesc(&desc);

  if (!m_sharedTexture) {
    std::cout << "[D3D] Creating shared texture: " << desc.Width << "x"
              << desc.Height << std::endl;
    D3D11_TEXTURE2D_DESC sharedDesc = desc;
    sharedDesc.BindFlags =
        D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
    sharedDesc.MiscFlags = 0;
    sharedDesc.Usage = D3D11_USAGE_DEFAULT;
    sharedDesc.CPUAccessFlags = 0;

    hr = m_device->CreateTexture2D(&sharedDesc, nullptr, &m_sharedTexture);
    if (FAILED(hr)) {
      std::cerr << "[D3D] Failed to create shared texture!" << std::endl;
      ReleaseFrame();
      return nullptr;
    }
  }

  if (callCount % 60 == 0) {
    std::cout << "[D3D] CopyResource from acquiredTexture to sharedTexture"
              << std::endl;
  }
  m_context->CopyResource(m_sharedTexture.Get(), m_acquiredTexture.Get());

  // DIAGNOSTIC: Save first frame to check D3D texture orientation
  static bool saved = false;
  if (!saved) {
    saved = true;
    std::cout << "[DIAGNOSTIC] Saving D3D texture..." << std::endl;

    D3D11_TEXTURE2D_DESC desc;
    m_sharedTexture->GetDesc(&desc);
    std::cout << "[DIAGNOSTIC] D3D Texture size: " << desc.Width << "x"
              << desc.Height << std::endl;

    // Diagnostic saving removed
  }

  return m_sharedTexture.Get();
}

void D3DCapture::ReleaseFrame() {
  m_acquiredTexture.Reset();
  if (m_frameLocked && m_duplication) {
    m_duplication->ReleaseFrame();
    m_frameLocked = false;
  }
}
