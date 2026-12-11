#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <string>
#include <vector>

namespace {
int error(const std::wstring& message) {
    MessageBoxW(nullptr, message.c_str(), L"World Conquest", MB_OK | MB_ICONERROR);
    return 1;
}

bool file_exists(const std::wstring& path) {
    const DWORD attributes = GetFileAttributesW(path.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
}
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR arguments, int) {
    std::vector<wchar_t> filename(1024);
    DWORD length = 0;
    for (;;) {
        length = GetModuleFileNameW(nullptr, filename.data(), static_cast<DWORD>(filename.size()));
        if (!length) return error(L"Windows could not locate the launcher. Please extract the entire game ZIP and try again.");
        if (length < filename.size()) break;
        if (filename.size() >= 32768) return error(L"The launcher path is too long. Extract the game to a shorter folder path.");
        filename.resize(filename.size() * 2);
    }
    const std::wstring executable(filename.data(), length);
    const std::wstring game = executable.substr(0, executable.find_last_of(L"\\/") + 1) + L"game";
    const std::wstring engine = game + L"\\engine\\Godot.exe";
    for (const auto& relative : {L"project.godot", L"engine\\Godot.exe", L"bin\\world_conquest.dll"}) {
        if (!file_exists(game + L"\\" + relative)) {
            return error(L"The game is not completely extracted.\n\nExtract the entire ZIP into one folder, then start this launcher. Keep the game folder beside the launcher.\n\nMissing file:\n" + game + L"\\" + relative);
        }
    }
    wchar_t system[MAX_PATH]{};
    if (!GetSystemDirectoryW(system, MAX_PATH)) return error(L"Cannot locate Windows PowerShell for the asset check.");
    const std::wstring powershell = std::wstring(system) + L"\\WindowsPowerShell\\v1.0\\powershell.exe";
    std::wstring prepare = L"\"" + powershell + L"\" -NoProfile -ExecutionPolicy Bypass -File \"" + game + L"\\tools\\prepare_assets.ps1\" -ProductRoot \"" + game + L"\" -Engine \"" + engine + L"\"";
    STARTUPINFOW check_start{}; check_start.cb = sizeof(check_start);
    PROCESS_INFORMATION check_process{};
    if (!CreateProcessW(powershell.c_str(), prepare.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, game.c_str(), &check_start, &check_process))
        return error(L"Cannot run the game asset check. See game/tools/prepare_assets.ps1.");
    WaitForSingleObject(check_process.hProcess, INFINITE);
    DWORD check_code = 1; GetExitCodeProcess(check_process.hProcess, &check_code);
    CloseHandle(check_process.hThread); CloseHandle(check_process.hProcess);
    if (check_code != 0) return error(L"The asset check failed. See game/reports/godot-import.log.");
    std::wstring command = L"\"" + engine + L"\" --path \"" + game + L"\"";
    if (arguments && *arguments) command += L" " + std::wstring(arguments);
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(engine.c_str(), command.data(), nullptr, nullptr, FALSE,
                        CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW, nullptr, game.c_str(), &startup, &process)) {
        const DWORD code = GetLastError();
        wchar_t reason[1024]{};
        FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, code, 0,
                       reason, static_cast<DWORD>(sizeof(reason) / sizeof(*reason)), nullptr);
        return error(L"Windows could not start the game engine.\n\n" + engine + L"\n\nError " + std::to_wstring(code) + L": " + reason);
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
