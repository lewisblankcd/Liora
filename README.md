# Liora

Liora is an edge-based predictive maintenance and intelligent cooling control system for a mobile-cold storage units. Its main 
purpose is to monitor teh condition of the Peltier cooling module, estimate how much useful life it has remaining, and adjust 
its cooling operation to maintain the required storage temperature while managing energy consumption.

## About

Liora adresses the challenge of maintaining reliable temperatures in mobile cold-storage systems while monitoring degradation. It
is intended for operators and mainteners particularly those used to transport temperature sensitive products such as vaccines.
It works by processing operating signals on a Raspberry Pi 5, estimating component degradation through a combination of Stochastic 
Recuirsive gradient and GA/SA that sees the best fit for the system.

## Requirements

- [Rust](https://www.rust-lang.org/tools/install) (stable toolchain)
- Python 3.1.2
- Cargo (comes with Rust)

## Getting Started

```bash
git clone https://github.com/lewisblankcd/Liora.git
cd Liora
cargo build --release
cargo run 
