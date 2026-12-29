---
name: application-security
description: Review generated code and a first version for permissions, injection, secrets, personal data and dependencies.
---

# Security of a first version

1. Read generated code before it runs. Look for commands, network, files outside its folder, dynamic execution, installation
   scripts and packages nobody asked for.
2. Run it with the least it needs: no credentials in the environment, no network if it does not use it, its own folder.
3. Every request checks who asks and whether that record is theirs. Hiding a button is not a permission.
4. Parameterised queries. Escape on output. Limit sizes. Never build a command with text from a user.
5. Secrets come from the environment or a secret manager. Not in code, tests, examples, logs or error messages.
6. Passwords only through a maintained library or an external identity provider.
7. Personal data: ask for the minimum, say what it is for, be able to delete it, use invented people in every test.
8. Dependencies: exact versions, known licence, one reason for each.
9. Report severity by consequence: what somebody can do with it, not how it is called.
