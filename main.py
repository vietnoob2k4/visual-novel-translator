"""Run with python main.py. Tkinter is included in standard Windows Python."""

def main():
    try:
        from vntranslator.app import Application
    except ModuleNotFoundError as exc:
        if exc.name in ("tkinter", "_tkinter"):
            raise SystemExit("Thiếu Tkinter. Windows: cài Python từ python.org, bật Tcl/Tk. "
                             "Ubuntu/Debian: sudo apt install python3-tk") from None
        raise
    Application().mainloop()


if __name__ == "__main__":
    main()
