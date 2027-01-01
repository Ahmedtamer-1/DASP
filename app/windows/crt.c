/* The few startup symbols Blood's Windows objects expect from Microsoft's runtime, for linking a program with
   MinGW's import libraries instead. Compiled into `vcruntime.lib` by app/build.py. */
#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
int _fltused = 0x9875;
ULONG _tls_index = 0;
/* MinGW's import library lacks this one. The processor's own remainder is exact; it is repeated until complete. */
float fmodf(float a, float b) {
  long double r = a;
  __asm__ volatile("1: fprem\n fnstsw %%ax\n testb $4, %%ah\n jnz 1b" : "+t"(r) : "u"((long double)b) : "ax", "cc");
  return (float)r;
}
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
/* A program's start. */
typedef void (*Start)(void);
__attribute__((section(".CRT$XIA"))) Start xi_a = 0;
__attribute__((section(".CRT$XIZ"))) Start xi_z = 0;
__attribute__((section(".CRT$XCA"))) Start xc_a = 0;
__attribute__((section(".CRT$XCZ"))) Start xc_z = 0;
int main(int, char **, char **);
int _configure_narrow_argv(int);
int _initialize_narrow_environment(void);
int *__p___argc(void);
char ***__p___argv(void);
void _initterm(Start *, Start *);
void exit(int);
void mainCRTStartup(void) {
  _configure_narrow_argv(1); _initialize_narrow_environment();
  _initterm(&xi_a, &xi_z); _initterm(&xc_a, &xc_z);
  exit(main(*__p___argc(), *__p___argv(), 0));
}
void WinMainCRTStartup(void) { mainCRTStartup(); }
