"""python -m ocr_toolkit 等价于 ocr-toolkit。"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
