@echo off
setlocal
set ROOT=D:\repos\glon-worktrees\glon-gcs8-android\experiments\glon-gcs8-android
set SDK=C:\Users\anon_\AppData\Local\Android\Sdk
set BT=%SDK%\build-tools\36.0.0
set PLAT=%SDK%\platforms\android-37.0\android.jar
set JAVA_HOME=D:\Program Files\Android\Android Studio\jbr
set PATH=%JAVA_HOME%\bin;%PATH%
cd /d %ROOT%\build\gcs7-apk
if exist assets rmdir /s /q assets
mkdir assets
xcopy /E /I /Y %ROOT%\assets\jupyter assets\jupyter >nul || exit /b 1
mkdir assets\experiments\glon-gcs5-texture-graphs
copy /Y %ROOT%\assets\experiments\glon-gcs5-texture-graphs\host-components.glon assets\experiments\glon-gcs5-texture-graphs\host-components.glon >nul || exit /b 1
mkdir assets\scenes
copy /Y %ROOT%\assets\clean\scene.gcs assets\scenes\clean.gcs >nul || exit /b 1
copy /Y %ROOT%\assets\worn\scene.gcs assets\scenes\worn.gcs >nul || exit /b 1
copy /Y %ROOT%\assets\ai-session\scene.gcs assets\scenes\ai-session.gcs >nul || exit /b 1
if exist gen rmdir /s /q gen
mkdir gen
if exist classes rmdir /s /q classes
mkdir classes
%BT%\aapt.exe package -f -m -S %ROOT%\android\project\res -J gen -M %ROOT%\android\project\AndroidManifest.xml -I %PLAT% || exit /b 1
"%JAVA_HOME%\bin\javac.exe" -source 8 -target 8 -classpath %PLAT% -d classes gen\com\glon\gcs8\R.java %ROOT%\android\project\src\com\glon\gcs8\NativeLoader.java || exit /b 1
if exist dex rmdir /s /q dex
mkdir dex
call %BT%\d8.bat --min-api 29 --lib %PLAT% --output dex classes\com\glon\gcs8\*.class || exit /b 1
copy /Y dex\classes.dex classes.dex >nul || exit /b 1
if exist unsigned.apk del unsigned.apk
echo AAPT_PACKAGE
%BT%\aapt.exe package -f -M %ROOT%\android\project\AndroidManifest.xml -S %ROOT%\android\project\res -A assets -I %PLAT% -F unsigned.apk || exit /b 1
echo AAPT_ADD
%BT%\aapt.exe add unsigned.apk classes.dex || exit /b 1
%BT%\aapt.exe add unsigned.apk lib/x86_64/libmain.so || exit /b 1
if exist aligned.apk del aligned.apk
echo ZIPALIGN
%BT%\zipalign.exe -f 4 unsigned.apk aligned.apk || exit /b 1
if not exist debug.keystore "%JAVA_HOME%\bin\keytool.exe" -genkeypair -keystore debug.keystore -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US" || exit /b 1
if exist glon-gcs8-gcs7.apk del glon-gcs8-gcs7.apk
echo APKSIGN
call %BT%\apksigner.bat sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android --out glon-gcs8-gcs7.apk aligned.apk || exit /b 1
echo BUILT %cd%\glon-gcs8-gcs7.apk
