#!/bin/bash

set -e

echo "=========================================="
echo "LIORA Pi Setup - Smart Cold Storage"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if running on Pi
if ! grep -qi "raspberry" /proc/device-tree/model 2>/dev/null; then
    echo -e "${YELLOW}Warning: Not running on a detected Raspberry Pi${NC}"
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    [[ ! $REPLY =~ ^[Yy]$ ]] && exit 1
fi

echo -e "${GREEN}Step 1: System Update${NC}"
sudo apt-get update
sudo apt-get upgrade -y

echo -e "${GREEN}Step 2: Installing System Dependencies${NC}"
sudo apt-get install -y \
    python3-pip \
    python3-dev \
    build-essential \
    libatlas-base-dev \
    libjasper-dev \
    libtiff5 \
    libjasper1 \
    libharfbuzz0b \
    libwebp6 \
    libtiff5 \
    libopenjp2-7 \
    libopenjp2-7-dev \
    libjasper-dev \
    libharfbuzz0b \
    libwebp6 \
    libtiff5 \
    libopenjp2-7 \
    libopenjp2-7-dev \
    libjasper-dev \
    git \
    cmake \
    rustc \
    cargo

echo -e "${GREEN}Step 3: Setting Up GPIO Permissions${NC}"
sudo usermod -aG gpio $USER
sudo usermod -aG i2c $USER
sudo usermod -aG spi $USER

echo -e "${GREEN}Step 4: Enabling I2C & SPI Interfaces${NC}"
if ! grep -q "^dtparam=i2c_arm=on" /boot/config.txt; then
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/config.txt
fi

if ! grep -q "^dtparam=spi=on" /boot/config.txt; then
    echo "dtparam=spi=on" | sudo tee -a /boot/config.txt
fi

echo -e "${GREEN}Step 5: Installing Python Dependencies${NC}"
pip3 install --upgrade pip setuptools wheel
pip3 install -r requirements-pi.txt

echo -e "${GREEN}Step 6: Building Rust Optimizers${NC}"
echo -e "${YELLOW}Compiling SRG Optimizer for ARM...${NC}"
cd models/srg_optimizer
cargo build --release 2>&1 | tail -20
cd ../../

echo -e "${YELLOW}Compiling Non-Convex Optimizer for ARM...${NC}"
cd models/non_convex_optimizer
cargo build --release 2>&1 | tail -20
cd ../../

echo -e "${GREEN}Step 7: Creating Log Directories${NC}"
mkdir -p logs/sensor_logs
mkdir -p logs/prediction_logs
mkdir -p logs/control_logs
chmod 755 logs/*

echo -e "${GREEN}Step 8: Creating Hardware Configuration${NC}"
if [ ! -f hardware_config.py ]; then
    echo "Creating hardware_config.py..."
    # Will be created in next step
fi

echo -e "${GREEN}Step 9: Running Diagnostics${NC}"
echo "Checking I2C devices..."
i2cdetect -y 1 || echo "Note: No I2C devices detected (normal if not connected)"

echo "Checking GPIO..."
python3 -c "import RPi.GPIO; print('GPIO: OK')" 2>/dev/null || echo "GPIO: Check permissions"

echo ""
echo -e "${GREEN}=========================================="
echo "Setup Complete!"
echo "==========================================${NC}"
echo ""
echo "Next steps:"
echo "1. Review hardware_config.py and update GPIO pins/addresses"
echo "2. Connect your sensors (DHT22, TMP36, ACS712, etc.)"
echo "3. Run the system: python3 main.py --mode both --port 8000"
echo ""
echo -e "${YELLOW}NOTE: You may need to reboot for GPIO permissions to take effect${NC}"
echo ""
