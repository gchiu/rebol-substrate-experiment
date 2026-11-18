@echo off
setlocal
set ROOT=D:\repos\glon-worktrees\glon-gcs8-android\experiments\glon-gcs8-android
set NDK=C:\Users\anon_\AppData\Local\Android\Sdk\ndk\30.0.16248370
set BIN=%NDK%\toolchains\llvm\prebuilt\windows-x86_64\bin
set CLANG=%BIN%\clang.exe
set CXX=%BIN%\clang++.exe
set AR=%BIN%\llvm-ar.exe
set TARGET=--target=x86_64-linux-android29
set RAYSRC=%ROOT%\build\raylib-src
set RAYLIB=%ROOT%\build\raylib-x86_64\libraylib.a
set CFLAGS=-O2 -fPIC -DANDROID -DPLATFORM_ANDROID -I%ROOT%\android -I%ROOT%\android\core -I%RAYSRC% -I%NDK%\sources\android\native_app_glue
set CXXFLAGS=-O2 -fPIC -DANDROID -DPLATFORM_ANDROID -fwrapv -I%ROOT%\android -I%ROOT%\android\core -I%RAYSRC%

echo === minimal native ===
if not exist %ROOT%\build\minimal-x86_64 mkdir %ROOT%\build\minimal-x86_64
if not exist %ROOT%\build\minimal-apk\lib\x86_64 mkdir %ROOT%\build\minimal-apk\lib\x86_64
cd /d %ROOT%\build\minimal-x86_64
%CLANG% %TARGET% -std=c17 %CFLAGS% -c %ROOT%\android\minimal\minimal.c -o minimal.o || exit /b 1
%AR% x %RAYLIB% android_native_app_glue.o || exit /b 1
%CXX% %TARGET% -shared -o libmain.so minimal.o android_native_app_glue.o %RAYLIB% -Wl,-soname,libmain.so -Wl,--no-undefined -Wl,--exclude-libs,ALL -Wl,--build-id -Wl,-z,noexecstack -Wl,-z,relro -Wl,-z,now -u ANativeActivity_onCreate -llog -landroid -lEGL -lGLESv2 -lOpenSLES -ldl -lm -lc -static-libstdc++ || exit /b 1
copy /Y libmain.so %ROOT%\build\minimal-apk\lib\x86_64\libmain.so >nul || exit /b 1

echo === GCS-7 native ===
if not exist %ROOT%\build\gcs7-x86_64 mkdir %ROOT%\build\gcs7-x86_64
if not exist %ROOT%\build\gcs7-apk\lib\x86_64 mkdir %ROOT%\build\gcs7-apk\lib\x86_64
cd /d %ROOT%\build\gcs7-x86_64
for %%f in (glon_raylib_host bridge) do (
    echo CC %%f
    %CLANG% %TARGET% -std=c17 %CFLAGS% -c %ROOT%\android\%%f.c -o %%f.o || exit /b 1
)
for %%f in (r0_s1_session r0_s1_runtime r0_s1_g1a_live r0_s1_g1a r0_s1_show s1) do (
    echo CC core\%%f
    %CLANG% %TARGET% -std=c17 %CFLAGS% -c %ROOT%\android\core\%%f.c -o %%f.o || exit /b 1
)
for %%f in (oktg_adapter gentexture) do (
    echo CXX %%f
    %CXX% %TARGET% -std=c++11 %CXXFLAGS% -c %ROOT%\android\%%f.cpp -o %%f.o || exit /b 1
)
%AR% x %RAYLIB% android_native_app_glue.o || exit /b 1
%CXX% %TARGET% -shared -o libmain.so glon_raylib_host.o bridge.o r0_s1_session.o r0_s1_runtime.o r0_s1_g1a_live.o r0_s1_g1a.o r0_s1_show.o s1.o oktg_adapter.o gentexture.o android_native_app_glue.o %RAYLIB% -Wl,-soname,libmain.so -Wl,--no-undefined -Wl,--exclude-libs,ALL -Wl,--build-id -Wl,-z,noexecstack -Wl,-z,relro -Wl,-z,now -u ANativeActivity_onCreate -llog -landroid -lEGL -lGLESv2 -lOpenSLES -ldl -lm -lc -static-libstdc++ || exit /b 1
copy /Y libmain.so %ROOT%\build\gcs7-apk\lib\x86_64\libmain.so >nul || exit /b 1

echo === package minimal APK ===
call %ROOT%\build\minimal-apk\build.bat || exit /b 1
echo === package GCS-7 APK ===
call %ROOT%\build\gcs7-apk\build.bat || exit /b 1
echo DONE
