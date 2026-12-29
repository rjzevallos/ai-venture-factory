---
name: evidence-before-done
description: Prove a result with a command, its whole output and a clean copy before calling it done.
---

# Evidence before saying "done"

1. Name the command or the look that would prove the claim. Run it now, not "it passed before".
2. Read the whole output and the exit code. "0 failed" with 40 skipped is not a pass.
3. From a clean copy: a new folder, no caches, the documented command.
4. Never run code nobody has read outside an isolated place without credentials or network.
5. Keep command, version, date and result together, so that somebody else can repeat it.
6. Separate three things: the file exists, its structure is valid, its behaviour was seen.
7. When the check cannot run here, the result is "not verified", with what is missing.
