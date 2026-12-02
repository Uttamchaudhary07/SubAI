import sys
import traceback
from multiprocessing import freeze_support
from pathlib import Path


def smoke_test(report: Path) -> int:
    try:
        # Exercise the packaged native dependencies as well as Qt startup.
        import ctranslate2
        import onnxruntime
        import pyaudiowpatch

        from subtitle_ai.main import main

        exit_code = main(smoke_test=True)
        report.write_text("Ready\n" if exit_code == 0 else f"Qt exited: {exit_code}\n", encoding="utf-8")
        return exit_code
    except Exception:
        report.write_text(traceback.format_exc(), encoding="utf-8")
        return 1


if __name__ == "__main__":
    freeze_support()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        raise SystemExit(smoke_test(Path(sys.argv[2])))

    from subtitle_ai.main import main

    raise SystemExit(main())
