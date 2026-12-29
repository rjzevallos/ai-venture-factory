---
name: functional-testing
description: Write functional tests from requirements with exact values, failures, limits, restarts and separate users.
---

# Testing

1. For each requirement: one normal case with exact values, one failure, one limit (empty, maximum, repeated).
2. Test through the public interface: the function, the endpoint, the key the player presses. Tests of private details break
   without a defect.
3. Assert values that were worked out by hand from the requirement, never copied from the output of the program.
4. A test must be able to fail. Break the code on purpose once and see it fail.
5. No network, clock or chance inside a test: pass the date and the random seed as values.
6. For stored data: write, restart, read. For two users: one must not see the data of the other.
7. For games and interfaces: a recorded sequence of steps with the state after each one, plus pictures at fixed moments.
8. A skipped test is reported as skipped with its reason. It is never counted as passed.
