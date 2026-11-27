
import tkinter as tk

from pathlib import Path

from ui.main_window import MainWindow


BASE_DIR = Path(__file__).resolve().parent

CONFIG_FILE = BASE_DIR / "config" / "repositories.xlsx"
CACHE_DIR = BASE_DIR / "cache"


def main():

    root = tk.Tk()

    MainWindow(
        root=root,
        config_file=CONFIG_FILE,
        cache_dir=CACHE_DIR,
    )

    root.mainloop()


if __name__ == "__main__":
    main()
