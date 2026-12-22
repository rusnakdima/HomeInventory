@echo off
rem homeinventory.cmd - the Windows entry point of the HomeInventory zip.
rem
rem Seeds the packaged content into %LOCALAPPDATA%\com.tcs.homeinventory once
rem per packaged version, then runs the thin shell. Collected user data is
rem never overwritten: definitions are refreshed, seed rows are copied only
rem when the user has no file yet.
setlocal EnableExtensions

set "APP_DATA=%LOCALAPPDATA%\com.tcs.homeinventory"
set "SHARE=%~dp0share\homeinventory"

rem The deployment hub is deployment-owned: replace it when the package
rem carries one, remove a stale credential otherwise. hub.json is untouched.
if exist "%SHARE%\hub.env" (
  if not exist "%APP_DATA%" mkdir "%APP_DATA%"
  copy /Y "%SHARE%\hub.env" "%APP_DATA%\hub.env" >nul
) else (
  if exist "%APP_DATA%\hub.env" del /Q "%APP_DATA%\hub.env"
)

rem A content-free package (content_mode: hub) pulls its tree on first run.
if not exist "%SHARE%\schemas_db\homeinventory\manifest.json" (
  "%~dp0homeinventory.exe" %*
  exit /b %errorlevel%
)

set "VERSION=unknown"
if exist "%SHARE%\content-version" set /p VERSION=<"%SHARE%\content-version"
set "CURRENT="
if exist "%APP_DATA%\content-version" set /p CURRENT=<"%APP_DATA%\content-version"

if not "%VERSION%"=="%CURRENT%" call :seed

"%~dp0homeinventory.exe" %*
exit /b %errorlevel%

:seed
if not exist "%APP_DATA%\schemas_db\homeinventory" mkdir "%APP_DATA%\schemas_db\homeinventory"
for /d %%D in ("%SHARE%\schemas_db\homeinventory\*") do (
  if /I not "%%~nxD"=="data" (
    robocopy "%SHARE%\schemas_db\homeinventory\%%~nxD" "%APP_DATA%\schemas_db\homeinventory\%%~nxD" /E /NFL /NDL /NJH /NJS /NP >nul
  )
)
if exist "%SHARE%\schemas_db\homeinventory\manifest.json" (
  copy /Y "%SHARE%\schemas_db\homeinventory\manifest.json" "%APP_DATA%\schemas_db\homeinventory\manifest.json" >nul
)
if exist "%SHARE%\schemas_db\forge" (
  robocopy "%SHARE%\schemas_db\forge" "%APP_DATA%\schemas_db\forge" /E /NFL /NDL /NJH /NJS /NP >nul
)
if not exist "%APP_DATA%\schemas_db\homeinventory\data" (
  if exist "%SHARE%\schemas_db\homeinventory\data" (
    xcopy /E /I /Y /Q "%SHARE%\schemas_db\homeinventory\data" "%APP_DATA%\schemas_db\homeinventory\data" >nul
  )
)
>"%APP_DATA%\content-version" echo %VERSION%
exit /b 0
