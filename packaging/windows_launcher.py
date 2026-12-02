from multiprocessing import freeze_support

from subtitle_ai.main import main


if __name__ == "__main__":
    freeze_support()
    raise SystemExit(main())
