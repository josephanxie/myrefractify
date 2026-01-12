#pragma once
#include <d3d11.h>
#include <dxgi1_2.h>
#include <wrl/client.h>

using Microsoft::WRL::ComPtr;

class D3DCapture {
public:
  D3DCapture();
  ~D3DCapture();

  bool Initialize(int outputIndex);
  ID3D11Texture2D *AcquireNextFrame(int timeoutMs);
  ID3D11Device *GetDevice() { return m_device.Get(); }

private:
  ComPtr<ID3D11Device> m_device;
  ComPtr<ID3D11DeviceContext> m_context;
  ComPtr<IDXGIOutputDuplication> m_duplication;

  ComPtr<ID3D11Texture2D> m_acquiredTexture;
  ComPtr<ID3D11Texture2D> m_sharedTexture;

  DXGI_OUTDUPL_FRAME_INFO m_frameInfo;
  int m_outputIndex;

  // Track if we hold a frame from duplication
  bool m_frameLocked = false;

  void ReleaseFrame();
};
