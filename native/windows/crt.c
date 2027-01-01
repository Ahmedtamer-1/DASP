/* The few startup symbols Blood's Windows objects expect from Microsoft's runtime, for linking with MinGW's
   import libraries instead. Built by native/build.py. */
#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
int _fltused = 0x9875;
ULONG _tls_index = 0;
#pragma section(".tls", read, write)
__attribute__((section(".tls"))) char _tls_start = 0;
__attribute__((section(".tls$ZZZ"))) char _tls_end = 0;
__attribute__((section(".CRT$XLA"))) PIMAGE_TLS_CALLBACK tls_first = 0;
__attribute__((section(".CRT$XLZ"))) PIMAGE_TLS_CALLBACK tls_last = 0;
__attribute__((section(".rdata$T"), used)) const IMAGE_TLS_DIRECTORY64 _tls_used = {
  (ULONGLONG)&_tls_start, (ULONGLONG)&_tls_end, (ULONGLONG)&_tls_index, (ULONGLONG)(&tls_first + 1), 0, 0 };
BOOL WINAPI _DllMainCRTStartup(HINSTANCE h, DWORD why, LPVOID p) { (void)h; (void)why; (void)p; return TRUE; }
/* Touches each page of a large stack frame, whose size is in rax. Changes no register. */
__asm__(".globl __chkstk\n__chkstk:\n push %rcx\n push %rax\n cmp $0x1000,%rax\n lea 24(%rsp),%rcx\n jb 2f\n"
        "1: sub $0x1000,%rcx\n orq $0,(%rcx)\n sub $0x1000,%rax\n cmp $0x1000,%rax\n ja 1b\n"
        "2: sub %rax,%rcx\n orq $0,(%rcx)\n pop %rax\n pop %rcx\n ret\n");
/* A frame of 0 makes longjmp restore the registers without unwinding, which is all Blood's traps need. */
__asm__(".globl _setjmp\n_setjmp:\n xor %edx,%edx\n jmp *__imp___intrinsic_setjmp(%rip)\n");
