name: quality-functional
description: Test that the product does what was asked, from measured steps and tests, never from reading the code.
---

# Functional review

1. For each behaviour, name the passed step or test that shows it. Without one it is pending, however convincing the file looks.
2. Try the edges the request implies: the first use, an empty state, a wrong input, doing it twice, undoing it, starting again.
3. A failed or missing step is a failure or pending, even if the screen looks right.
4. function: 1 nothing requested can be operated; 2 the main path fails or is incomplete; 3 every requested behaviour is shown, with rough edges; 4 also survives wrong input and repetition; 5 also handles what the user did not think to ask.
