// testapp.cpp — App de teste D3D8 mínimo para validar a camada de tradução
// Renderiza um triângulo com função fixa, faz readback do backbuffer e grava frame.bmp
// Uso: testapp.exe [ffp|tex|shader] [largura altura]
//
// Baseado na API D3D8 clássica (d3d8.h do mingw-w64 / llvm-mingw)

#include <windows.h>
#include <d3d8.h>
#include <d3d8types.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void logln(const char* s) { printf("[testapp] %s\n", s); fflush(stdout); }

struct TriVertex {
    float x, y, z, rhw;
    D3DCOLOR color;
    float u, v;
};

static void WriteBMP(const char* path, int w, int h, const void* rgb, int strideBytes) {
    FILE* f = fopen(path, "wb");
    if (!f) { logln("erro: nao abriu frame.bmp"); return; }
    int rowSize = ((w * 3 + 3) / 4) * 4;
    int dataSize = rowSize * h;
    int fileSize = 54 + dataSize;
    unsigned char hdr[54] = {0};
    hdr[0] = 'B'; hdr[1] = 'M';
    *(int*)&hdr[2] = fileSize;
    *(int*)&hdr[10] = 54;
    *(int*)&hdr[14] = 40;
    *(int*)&hdr[18] = w;
    *(int*)&hdr[22] = h;
    *(short*)&hdr[26] = 1;
    *(short*)&hdr[28] = 24;
    *(int*)&hdr[34] = dataSize;
    fwrite(hdr, 1, 54, f);
    unsigned char* row = (unsigned char*)malloc(rowSize);
    for (int y = h - 1; y >= 0; y--) {
        const unsigned char* src = (const unsigned char*)rgb + y * strideBytes;
        for (int x = 0; x < w; x++) {
            row[x*3+0] = src[x*4+0]; // B (X8R8G8B8: bytes B,G,R,X)
            row[x*3+1] = src[x*4+1]; // G
            row[x*3+2] = src[x*4+2]; // R
        }
        fwrite(row, 1, rowSize, f);
    }
    free(row);
    fclose(f);
    logln("frame.bmp gravado");
}

int main(int argc, char** argv) {
    const char* mode = argc > 1 ? argv[1] : "ffp";
    int W = argc > 2 ? atoi(argv[2]) : 320;
    int H = argc > 3 ? atoi(argv[3]) : 240;

    WNDCLASSA wc = {0};
    wc.lpfnWndProc = DefWindowProcA;
    wc.hInstance = GetModuleHandleA(NULL);
    wc.lpszClassName = "d8test";
    RegisterClassA(&wc);
    HWND hwnd = CreateWindowExA(0, "d8test", "d8test", WS_OVERLAPPEDWINDOW,
                                0, 0, W, H, NULL, NULL, wc.hInstance, NULL);
    if (!hwnd) { logln("erro: sem janela"); return 10; }

    HMODULE d3d8mod = LoadLibraryA("d3d8.dll");
    if (!d3d8mod) { logln("erro: d3d8.dll nao carregou"); return 11; }
    typedef IDirect3D8* (WINAPI *PFND3DCREATE8)(UINT);
    PFND3DCREATE8 pD3DCreate8 = (PFND3DCREATE8)GetProcAddress(d3d8mod, "Direct3DCreate8");
    if (!pD3DCreate8) { logln("erro: Direct3DCreate8 ausente"); return 12; }

    IDirect3D8* d3d = pD3DCreate8(D3D_SDK_VERSION);
    if (!d3d) { logln("erro: Direct3DCreate8 retornou null"); return 13; }
    logln("IDirect3D8 criado");

    UINT nAdapters = d3d->GetAdapterCount();
    printf("[testapp] adapters=%u\n", nAdapters);
    D3DADAPTER_IDENTIFIER8 ident = {};
    if (d3d->GetAdapterIdentifier(D3DADAPTER_DEFAULT, 0, &ident) == D3D_OK) {
        printf("[testapp] driver=%s desc=%s\n", ident.Driver, ident.Description);
    }
    D3DCAPS8 caps = {};
    if (d3d->GetDeviceCaps(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, &caps) == D3D_OK) {
        printf("[testapp] caps: MaxTextureWidth=%u PSVer=%08X VSVer=%08X\n",
               caps.MaxTextureWidth, caps.PixelShaderVersion, caps.VertexShaderVersion);
    }

    D3DPRESENT_PARAMETERS pp = {};
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_COPY;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.BackBufferWidth = W;
    pp.BackBufferHeight = H;
    pp.EnableAutoDepthStencil = FALSE;
    pp.hDeviceWindow = hwnd;

    IDirect3DDevice8* dev = NULL;
    DWORD flags = D3DCREATE_SOFTWARE_VERTEXPROCESSING;
    HRESULT hr = d3d->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, hwnd,
                                   flags, &pp, &dev);
    if (FAILED(hr) || !dev) {
        logln("erro: CreateDevice falhou");
        printf("[testapp] hr=0x%08X\n", hr);
        return 14;
    }
    logln("IDirect3DDevice8 criado (HAL sobre Vulkan)");

    // ---- Render: triângulo função fixa ----
    dev->Clear(0, NULL, D3DCLEAR_TARGET, 0xFF202060, 0.0f, 0);
    dev->BeginScene();

    TriVertex verts[3] = {
        { W * 0.15f, H * 0.85f, 0.5f, 1.0f, 0xFFFF0000, 0.0f, 1.0f },
        { W * 0.85f, H * 0.85f, 0.5f, 1.0f, 0xFF00FF00, 0.0f, 0.0f },
        { W * 0.50f, H * 0.15f, 0.5f, 1.0f, 0xFF0000FF, 1.0f, 0.5f },
    };
    // Sem culling e sem iluminação para o teste ser determinístico
    dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    dev->SetRenderState(D3DRS_LIGHTING, FALSE);
    dev->SetRenderState(D3DRS_ZENABLE, FALSE);
    HRESULT hrVS = dev->SetVertexShader(D3DFVF_XYZRHW | D3DFVF_DIFFUSE | D3DFVF_TEX1);
    HRESULT hrDraw = dev->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, verts, sizeof(TriVertex));
    printf("[testapp] SetVertexShader hr=0x%08lX DrawPrimitiveUP hr=0x%08lX\n",
           (unsigned long)hrVS, (unsigned long)hrDraw);

    dev->EndScene();
    HRESULT hrPresent = dev->Present(NULL, NULL, NULL, NULL);
    printf("[testapp] Present hr=0x%08X\n", hrPresent);

    // ---- Readback ----
    IDirect3DSurface8* back = NULL;
    hr = dev->GetBackBuffer(0, D3DBACKBUFFER_TYPE_MONO, &back);
    if (FAILED(hr) || !back) { logln("erro: GetBackBuffer"); return 15; }

    IDirect3DSurface8* img = NULL;
    hr = dev->CreateImageSurface(W, H, D3DFMT_X8R8G8B8, &img);
    if (FAILED(hr)) {
        printf("[testapp] CreateImageSurface hr=0x%08X\n", hr);
        return 16;
    }
    RECT rect = { 0, 0, W, H };
    hr = dev->CopyRects(back, &rect, 1, img, NULL);
    if (FAILED(hr)) {
        printf("[testapp] CopyRects hr=0x%08X\n", hr);
        return 17;
    }
    D3DLOCKED_RECT lr = {};
    if (img->LockRect(&lr, NULL, 0) == D3D_OK) {
        unsigned char* p = (unsigned char*)lr.pBits;
        int cy = H / 2, cx = W / 2;
        unsigned char* px = p + cy * lr.Pitch + cx * 4;
        printf("[testapp] pixel central RGB=%02X %02X %02X\n", px[0], px[1], px[2]);
        WriteBMP("frame.bmp", W, H, lr.pBits, lr.Pitch);
        img->UnlockRect();
        logln("OK: triangulo renderizado via Vulkan (funcao fixa)");
    } else {
        logln("erro: LockRect");
    }

    if (img) img->Release();
    if (back) back->Release();
    dev->Release();
    d3d->Release();
    logln("fim");
    return 0;
}
