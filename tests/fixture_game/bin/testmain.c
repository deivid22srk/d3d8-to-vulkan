#include <windows.h>
#include <d3d8.h>
int WINAPI WinMain(HINSTANCE h, HINSTANCE p, LPSTR c, int n) {
  (void)h; (void)p; (void)c; (void)n;
  IDirect3D8* d3d = Direct3DCreate8(D3D_SDK_VERSION);
  if (d3d) IDirect3D8_Release(d3d);
  return 0;
}
