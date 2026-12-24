#!/usr/bin/env python3
"""
Kelime Öğren - Paket olarak çalıştırma entry point'i

Bu dosya, 'python -m src' komutu ile paket olarak çalıştırmak için gerekli.
"""

from .main import MainApp


def main():
    MainApp().run()


if __name__ == "__main__":
    main()