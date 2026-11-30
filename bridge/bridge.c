#define UNICODE
#define _UNICODE
#include <windows.h>
#include <commctrl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static FILE *out;
static LRESULT sm(HWND h, UINT m, WPARAM w, LPARAM l) { DWORD_PTR r = 0; if (!SendMessageTimeoutW(h, m, w, l, SMTO_ABORTIFHUNG, 1000, &r)) return 0; return (LRESULT)r; }
static void js(const WCHAR *w) {
    char u[4096]; int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, u, sizeof u - 1, 0, 0); if (n <= 0) u[0] = 0;
    fputc('"', out);
    for (char *p = u; *p; p++) { unsigned char c = *p;
        if (c == '"' || c == '\\') fprintf(out, "\\%c", c); else if (c == '\n') fputs("\\n", out); else if (c == '\r') fputs("\\r", out); else if (c == '\t') fputs("\\t", out); else if (c < 0x20) fputc(' ', out); else fputc(c, out); }
    fputc('"', out);
}
static void items(HWND h, UINT mcount, UINT mlen, UINT mget, UINT msel) {
    int n = (int)sm(h, mcount, 0, 0), sel = (int)sm(h, msel, 0, 0);
    fprintf(out, ",\"sel\":%d,\"items\":[", sel);
    for (int i = 0; i < n && i < 300; i++) { WCHAR b[1024] = {0}; if ((int)sm(h, mlen, i, 0) < 1000) sm(h, mget, i, (LPARAM)b); if (i) fputc(',', out); js(b); }
    fputc(']', out);
}
static void dump(HWND h, int depth) {
    WCHAR cls[128] = {0}, txt[2048] = {0}; RECT r; GetClassNameW(h, cls, 127); sm(h, WM_GETTEXT, 2047, (LPARAM)txt); GetWindowRect(h, &r);
    for (int i = 0; i < depth * 2; i++) fputc(' ', out);
    fprintf(out, "{\"h\":\"%lX\",\"p\":\"%lX\",\"id\":%d,\"cls\":", (unsigned long)(UINT_PTR)h, (unsigned long)(UINT_PTR)GetParent(h), GetDlgCtrlID(h)); js(cls);
    fputs(",\"text\":", out); js(txt);
    fprintf(out, ",\"vis\":%d,\"en\":%d,\"style\":\"%08lX\",\"rect\":[%ld,%ld,%ld,%ld]", IsWindowVisible(h) ? 1 : 0, IsWindowEnabled(h) ? 1 : 0, (unsigned long)GetWindowLongW(h, GWL_STYLE), r.left, r.top, r.right - r.left, r.bottom - r.top);
    if (!lstrcmpiW(cls, L"ComboBox")) items(h, CB_GETCOUNT, CB_GETLBTEXTLEN, CB_GETLBTEXT, CB_GETCURSEL);
    else if (!lstrcmpiW(cls, L"ListBox")) items(h, LB_GETCOUNT, LB_GETTEXTLEN, LB_GETTEXT, LB_GETCURSEL);
    else if (!lstrcmpiW(cls, L"Button")) fprintf(out, ",\"check\":%d", (int)sm(h, BM_GETCHECK, 0, 0));
    else if (!lstrcmpiW(cls, L"SysTabControl32")) fprintf(out, ",\"tabs\":%d,\"sel\":%d", (int)sm(h, TCM_GETITEMCOUNT, 0, 0), (int)sm(h, TCM_GETCURSEL, 0, 0));
    else if (!lstrcmpiW(cls, L"SysListView32")) fprintf(out, ",\"count\":%d", (int)sm(h, LVM_GETITEMCOUNT, 0, 0));
    else if (!lstrcmpiW(cls, L"SysIPAddress32")) { DWORD ip = 0; sm(h, IPM_GETADDRESS, 0, (LPARAM)&ip); fprintf(out, ",\"ip\":\"%lu.%lu.%lu.%lu\"", (ip >> 24) & 255, (ip >> 16) & 255, (ip >> 8) & 255, ip & 255); }
    fputs("}\n", out); fflush(out);
}
static void walk(HWND p, int d) { for (HWND h = GetWindow(p, GW_CHILD); h; h = GetWindow(h, GW_HWNDNEXT)) { dump(h, d); walk(h, d + 1); } }
static HWND H(const char *s) { return (HWND)(UINT_PTR)strtoul(s, 0, 16); }

int main(int argc, char **argv) {
    const char *cmd = argc > 1 ? argv[1] : "tree";
    out = fopen("bridge.out", "wb"); if (!out) return 2;
    if (!strcmp(cmd, "tree")) {
        DWORD me = GetCurrentProcessId();
        for (HWND t = GetTopWindow(0); t; t = GetWindow(t, GW_HWNDNEXT)) {
            DWORD pid = 0; GetWindowThreadProcessId(t, &pid); if (pid == me || !IsWindowVisible(t)) continue;
            WCHAR cls[128] = {0}; GetClassNameW(t, cls, 127);
            if (argc > 2 && atoi(argv[2]) != (int)pid) continue;
            fprintf(out, "# top pid=%lu\n", pid); dump(t, 0); walk(t, 1);
        }
    } else if (!strcmp(cmd, "click")) sm(H(argv[2]), BM_CLICK, 0, 0);
    else if (!strcmp(cmd, "pclick")) PostMessageW(H(argv[2]), BM_CLICK, 0, 0);
    else if (!strcmp(cmd, "settext")) { WCHAR w[2048]; MultiByteToWideChar(CP_UTF8, 0, argv[3], -1, w, 2048); sm(H(argv[2]), WM_SETTEXT, 0, (LPARAM)w); }
    else if (!strcmp(cmd, "combosel") || !strcmp(cmd, "listsel")) { HWND h = H(argv[2]); int cb = cmd[0] == 'c';
        sm(h, cb ? CB_SETCURSEL : LB_SETCURSEL, atoi(argv[3]), 0); sm(GetParent(h), WM_COMMAND, MAKEWPARAM(GetDlgCtrlID(h), cb ? CBN_SELCHANGE : LBN_SELCHANGE), (LPARAM)h); }
    else if (!strcmp(cmd, "tabsel")) sm(H(argv[2]), TCM_SETCURFOCUS, atoi(argv[3]), 0);
    else if (!strcmp(cmd, "close")) PostMessageW(H(argv[2]), WM_CLOSE, 0, 0);
    fclose(out); return 0;
}
