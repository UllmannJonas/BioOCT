#!/usr/bin/env bash
set -o pipefail

BIOOCT_DIR="$HOME/BioOCT"
export PATH="$HOME/.local/bin:$PATH"

pause() {
    read -r -p "Press Enter to close this window..." _
}

echo "============================================"
echo " BioOCT - Setup and Start"
echo "============================================"
echo
echo "This window will take care of everything needed"
echo "to run BioOCT. The first run can take a few minutes,"
echo "every run after that will be quick."
echo

if ! mkdir -p "$BIOOCT_DIR"; then
    echo
    echo "Could not create the BioOCT folder at: $BIOOCT_DIR"
    pause
    exit 1
fi

if ! cd "$BIOOCT_DIR"; then
    echo
    echo "Could not open the BioOCT folder at: $BIOOCT_DIR"
    pause
    exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv (a Python package manager, only needed once)..."
    if ! curl -LsSf https://astral.sh/uv/install.sh | sh; then
        echo
        echo "Could not install uv. Please check your internet connection"
        echo "and try running this file again."
        pause
        exit 1
    fi
fi

if [ -x ".venv/bin/python" ]; then
    echo
    echo "Environment already exists, skipping creation..."
else
    echo
    echo "Preparing the Python environment (first run only)..."
    # uv will automatically install Python if it is not found on the system.
    if ! uv venv --python 3.12; then
        echo
        echo "Something went wrong while preparing the environment."
        echo "Please check the error message above and try running this file again."
        pause
        exit 1
    fi
fi

echo
echo "Installing/updating BioOCT and its requirements..."
if ! uv pip install -U napari bio-oct napari-nifti pyqt6; then
    echo
    echo "Installation failed. Please copy the error message above"
    echo "and report it here:"
    echo "https://github.com/UllmannJonas/BioOCT/issues"
    pause
    exit 1
fi

echo
echo "Starting napari with BioOCT plugin..."
".venv/bin/python" -m napari
napari_status=$?

if [ "$napari_status" -ne 0 ]; then
    echo
    echo "Napari could not be started. Please copy the error message above"
    echo "and report it here:"
    echo "https://github.com/UllmannJonas/BioOCT/issues"
fi

pause
exit "$napari_status"
