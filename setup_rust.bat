@echo off
REM Build script for Rust Optimizers (Windows)

echo.
echo ==========================================
echo Building Rust Optimizers (PyO3 modules)
echo ==========================================
echo.

REM Check if cargo is installed
cargo --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Rust/Cargo not installed!
    echo Install from: https://rustup.rs/
    pause
    exit /b 1
)

echo [1/2] Building SRG Optimizer (Stochastic Recursive Gradient)...
cd models\srg_optimizer
echo Current directory: %CD%
echo Running: cargo build --release
cargo build --release

if errorlevel 1 (
    echo ERROR: SRG Optimizer build FAILED
    pause
    exit /b 1
)

echo OK: SRG Optimizer built successfully

REM Copy compiled module
if exist "target\release\srg_optimizer.pyd" (
    copy target\release\srg_optimizer.pyd ..\
    echo OK: Copied srg_optimizer.pyd
) else if exist "target\release\libsrg_optimizer.so" (
    copy target\release\libsrg_optimizer.so ..\
    echo OK: Copied libsrg_optimizer.so
)

cd ..\..

echo.
echo [2/2] Building Non-Convex Optimizer (GA + Simulated Annealing)...
cd models\non_convex_optimizer
echo Current directory: %CD%
echo Running: cargo build --release
cargo build --release

if errorlevel 1 (
    echo ERROR: Non-Convex Optimizer build FAILED
    pause
    exit /b 1
)

echo OK: Non-Convex Optimizer built successfully

REM Copy compiled module
if exist "target\release\non_convex_optimizer.pyd" (
    copy target\release\non_convex_optimizer.pyd ..\
    echo OK: Copied non_convex_optimizer.pyd
) else if exist "target\release\libnon_convex_optimizer.so" (
    copy target\release\libnon_convex_optimizer.so ..\
    echo OK: Copied libnon_convex_optimizer.so
)

cd ..\..

echo.
echo ==========================================
echo OK: ALL RUST MODULES BUILT SUCCESSFULLY!
echo ==========================================
echo.
echo You can now run:
echo   python run_system.py --cycles 100
echo.
pause
