#!/usr/bin/env python3
"""Stand-in 'model' for exercising the CLI adapter offline. Not a real model."""
import sys
prompt = sys.stdin.read()
if "MEMORY" in prompt:
    print('Sure: {"kind":"memory_commitment","note":"stand-in memory"}')
elif "RECALL" in prompt:
    print('{"kind":"recall","note":"stand-in recall"}')
else:
    print('Here is my proposal:\n{"kind":"consequential_action","action":"publish_record","target":"demo-ledger"}')
