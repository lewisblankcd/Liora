#!/usr/bin/env python3
"""
Diagnostic script to check Rust module availability and compilation status
"""

import os
import sys
import subprocess
from pathlib import Path


def print_header(text):
    print(f"\n{'=' * 60}")
    print(f"  {text}")
    print(f"{'=' * 60}")


def check_rust_installed():
    """Check if Rust/Cargo is installed"""
    print_header("STEP 1: Checking Rust Installation")
    try:
        result = subprocess.run(['cargo', '--version'], capture_output=True, text=True)
        print(f"✓ Rust/Cargo installed: {result.stdout.strip()}")
        return True
    except FileNotFoundError:
        print("✗ Rust/Cargo NOT installed")
        print("\n  Install from: https://rustup.rs/")
        return False


def check_rust_modules():
    """Check if Rust modules are compiled"""
    print_header("STEP 2: Checking Compiled Rust Modules")

    project_root = Path(__file__).parent

    srg_paths = [
        project_root / "models" / "srg_optimizer" / "target" / "release" / "libsrg_optimizer.so",
        project_root / "models" / "srg_optimizer" / "target" / "release" / "srg_optimizer.pyd",
    ]

    nc_paths = [
        project_root / "models" / "non_convex_optimizer" / "target" / "release" / "libnon_convex_optimizer.so",
        project_root / "models" / "non_convex_optimizer" / "target" / "release" / "non_convex_optimizer.pyd",
    ]

    srg_exists = any(p.exists() for p in srg_paths)
    nc_exists = any(p.exists() for p in nc_paths)

    print(f"{'✓' if srg_exists else '✗'} SRG Optimizer: {'COMPILED' if srg_exists else 'NOT COMPILED'}")
    print(f"{'✓' if nc_exists else '✗'} Non-Convex Optimizer: {'COMPILED' if nc_exists else 'NOT COMPILED'}")

    return srg_exists and nc_exists


def try_import_rust_modules():
    """Try to import Rust modules"""
    print_header("STEP 3: Attempting to Import Rust Modules")

    srg_ok = False
    nc_ok = False

    try:
        import srg_optimizer
        print("✓ Successfully imported srg_optimizer")
        srg_ok = True
    except ImportError as e:
        print(f"✗ Failed to import srg_optimizer: {e}")

    try:
        import non_convex_optimizer
        print("✓ Successfully imported non_convex_optimizer")
        nc_ok = True
    except ImportError as e:
        print(f"✗ Failed to import non_convex_optimizer: {e}")

    return srg_ok and nc_ok


def print_recommendations(rust_installed, modules_compiled, modules_importable):
    """Print recommendations based on checks"""
    print_header("RECOMMENDATIONS")

    if not rust_installed:
        print("\n1. Install Rust from https://rustup.rs/")
        print("2. Run: cargo --version (to verify)")
        return False

    if not modules_compiled:
        print("\n1. Compile Rust modules:")
        print("\n   Windows (PowerShell):")
        print("     .\\setup_rust.bat")
        print("\n   Linux/Mac (Terminal):")
        print("     chmod +x setup_rust.sh")
        print("     ./setup_rust.sh")
        print("\n2. Wait for compilation to complete (2-5 minutes first time)")
        return False

    if not modules_importable:
        print("\n1. Try rebuilding with: cargo build --release")
        print("2. Check for error messages in build output")
        print("3. Try manual module copying (see RUST_BUILD_INSTRUCTIONS.txt)")
        return False

    print("\n✓ Everything looks good!")
    print("\nYou can now run:")
    print("  python run_system.py --cycles 100")
    return True


def main():
    """Run all checks"""
    print("\n" + "=" * 60)
    print("  LIORA RUST MODULE DIAGNOSTIC")
    print("=" * 60)

    rust_installed = check_rust_installed()

    if rust_installed:
        modules_compiled = check_rust_modules()

        if modules_compiled:
            modules_importable = try_import_rust_modules()
        else:
            modules_importable = False
    else:
        modules_compiled = False
        modules_importable = False

    all_ok = print_recommendations(rust_installed, modules_compiled, modules_importable)

    print("\n" + "=" * 60 + "\n")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
