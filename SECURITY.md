# Security

## Report a vulnerability

Please do not open a public issue. Use **Security > Report a vulnerability** in this repository (private reporting of GitHub). Say what
an attacker can do, the version (`aifactory --version`), the steps and, if you have it, a correction. Do not include real keys or
personal data. You will get an answer within seven days.

Supported version: the latest 1.x release.

## What the program does to protect you

- **The factory never runs generated code as you.** It runs it only inside Bubblewrap: no network, no access to your files, no inherited
  environment, limits of time and memory. If the isolation does not pass its own test, nothing is executed.
- **A service keeps that isolation when you use it.** `serve.py`, delivered with it, is our code; it starts the generated file inside
  Bubblewrap and gives it only the folder of its data. Without Bubblewrap it refuses to start, unless you add `--without-isolation`.
- **The result of a check is written outside the isolation**, by our code, so what is being checked cannot declare itself correct. The steps
  of a game and of a page are answered from inside, signed with a key that their code cannot read.
- **Building needs your approval**, typed in a terminal, for the exact content you reviewed (its SHA-256).
- **Employees have no tools.** They receive a bounded text and return a text. Programs written in Python validate it.
- **Keys come from environment variables.** The configuration refuses a key written in it. Values are never printed or recorded, and they are
  only sent over HTTPS or to this same machine.
- **Texts from outside are data.** Web pages, skills and generated files are never treated as instructions. Skills are checked for hidden
  instructions, installed at one exact commit and as text only.
- **Work with an uncertain result is never sent twice**, so nothing is charged or changed twice by a retry.
- **Projects are separate**: own folder, memory, skills and records.

## What it does not protect against

- Programs you take out of the factory. A game, a script or a module that you start yourself runs with your user, like any other program:
  read it first. The static review looks for known dangers and is not a sandbox.
- A session in autonomous mode has your permissions. It could imitate your terminal and approve something in your name. The rule stops a
  mistake, not a session that has been turned against you by what it reads.
- Two customers of a generated service are separated by its own code. The factory looks for the account in the text of each statement and
  tests two customers. That finds mistakes; it does not prove that no path mixes them.
- The Director is a normal Claude Code session with your permissions. With `autonomy = "ask"`, the default, Claude Code asks before it
  acts. With `autonomy = "autonomous"` it does not ask, and there is no sandbox around its commands: choose it only on a machine and
  with ideas you trust.
- The guard that stops publishing, deploying and buying reads the commands. It prevents an unapproved step; it is not a barrier against
  a program that hides what it does.
- Projects are separated by folders and records, not by users of the operating system.
- A provider you configure receives the prompts of its role. Check its terms before you use confidential data.
- The security review of skills recognises known patterns. Read a skill before you approve it.
