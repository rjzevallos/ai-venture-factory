---
name: implementation
description: Implement a contract in small, readable, validated code with clear errors and no leaks.
---

# Implementation

1. Implement the contract exactly: names, types, errors. If it is wrong, change the contract first and tell the others.
2. Keep decisions (rules, prices, states) in pure functions, apart from screens, files and network.
3. Validate at the border: type, length, range, permission. Inside, trust your own data.
4. Errors say what happened and what the user can do. Never swallow one.
5. No dead options, no "just in case" layers, no copied blocks. The next reader has five minutes.
6. Name things with the words of the customer.
7. Release what you open: files, connections, timers, listeners. A scene that is restarted ten times uses the same memory.
8. Finish by reading the whole difference as if somebody else had written it.
