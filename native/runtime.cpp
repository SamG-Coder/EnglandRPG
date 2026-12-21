// Read version resources as data. This check never loads or executes a DLL.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wintrust.h>
#include <softpub.h>
#include <wincrypt.h>
#include <vector>
#include <cwchar>
#include <cstdint>
#include <winver.h>

extern "C" bool er_nvidia_signed(const wchar_t* path) {
    WINTRUST_FILE_INFO file{};
    file.cbStruct = sizeof(file);
    file.pcwszFilePath = path;
    WINTRUST_DATA trust{};
    trust.cbStruct = sizeof(trust);
    trust.dwUIChoice = WTD_UI_NONE;
    trust.fdwRevocationChecks = WTD_REVOKE_NONE;
    trust.dwUnionChoice = WTD_CHOICE_FILE;
    trust.pFile = &file;
    trust.dwStateAction = WTD_STATEACTION_VERIFY;
    trust.dwProvFlags = WTD_CACHE_ONLY_URL_RETRIEVAL | WTD_REVOCATION_CHECK_NONE;
    GUID action = WINTRUST_ACTION_GENERIC_VERIFY_V2;
    bool valid = false;
    if (WinVerifyTrust(nullptr, &action, &trust) == ERROR_SUCCESS) {
        auto data = WTHelperProvDataFromStateData(trust.hWVTStateData);
        auto signer = data ? WTHelperGetProvSignerFromChain(data, 0, FALSE, 0) : nullptr;
        auto cert = signer ? WTHelperGetProvCertFromChain(signer, 0) : nullptr;
        wchar_t name[256]{};
        if (cert && cert->pCert && CertGetNameStringW(cert->pCert, CERT_NAME_SIMPLE_DISPLAY_TYPE,
                                                      0, nullptr, name, 256)) {
            valid = std::wcscmp(name, L"NVIDIA Corporation") == 0;
        }
    }
    trust.dwStateAction = WTD_STATEACTION_CLOSE;
    WinVerifyTrust(nullptr, &action, &trust);
    return valid;
}

extern "C" bool er_nvidia_version(const wchar_t* path, uint16_t* result) {
    if (!er_nvidia_signed(path)) return false;
    DWORD size = GetFileVersionInfoSizeW(path, nullptr);
    if (!size || size > (16u << 20)) return false;
    std::vector<unsigned char> bytes(size);
    VS_FIXEDFILEINFO* info = nullptr;
    UINT len = 0;
    if (!GetFileVersionInfoW(path, 0, size, bytes.data()) ||
        !VerQueryValueW(bytes.data(), L"\\", reinterpret_cast<void**>(&info), &len) ||
        len < sizeof(*info) || info->dwSignature != VS_FFI_SIGNATURE) return false;
    result[0] = HIWORD(info->dwFileVersionMS);
    result[1] = LOWORD(info->dwFileVersionMS);
    result[2] = HIWORD(info->dwFileVersionLS);
    result[3] = LOWORD(info->dwFileVersionLS);
    return true;
}
