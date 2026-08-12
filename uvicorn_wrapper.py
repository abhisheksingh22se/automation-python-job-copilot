#!/usr/bin/env python
import os
import sys

if __name__ == "__main__":
    port_val = str(os.environ.get("PORT", "8000")).strip()
    if not port_val.isdigit():
        port_val = "8000"

    cleaned_argv = []
    for arg in sys.argv:
        if "${PORT" in arg or "$PORT" in arg:
            if "=" in arg:
                cleaned_argv.append(f"--port={port_val}")
            else:
                cleaned_argv.append(port_val)
        else:
            cleaned_argv.append(arg)

    sys.argv = cleaned_argv

    import uvicorn.main
    uvicorn.main.main()
