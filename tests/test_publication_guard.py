"""Publishing, deploying, buying and messaging stay with the founder; ordinary work is never touched."""
import time
import unittest

from aifactory import publication_guard as guard

FOUNDER = ('git push origin main', 'git status; git -c a.b=c push', 'FOO=1 git push', 'if true; then git push; fi', '(git push)',
           'echo $(git push)', 'git \\\n push', 'cd x && /usr/bin/git -C y push', 'sudo -E git push', 'gh pr create', 'npm publish',
           'docker push x', 'timeout 60 git push', 'nice -n 5 git push', 'git --git-dir .git push', 'git --work-tree . push',
           'pnpm -r publish', 'npm --prefix web publish', 'npm run deploy', 'bash -c "git push"', 'bash -lc "cd x; git push"', 'eval git push',
           'echo "$(git push)"', 'bash <<EOF\ngit push\nEOF', 'kubectl apply -f x.yml', 'terraform apply', 'gcloud run deploy', 'vercel',
           'gh api -X POST repos/x', 'uv publish', 'vercel deploy', 'npx vercel', 'netlify deploy', 'ngrok http 80')
ROUTINE = ('X=1; for f in a b; do echo "$f$X"; done', 'git add -A && git commit -qm "push the button"', 'git stash push', 'git push --dry-run',
           'cat > t.py <<EOF\nprint("$HOME")\nEOF', 'npm test', 'npm run build', 'gh --version', 'echo "then we publish"', 'rm -rf build',
           'python3 -m unittest', 'git commit -m "docs: explain (git push) flow"', 'echo "a; gh pr create"', 'gh pr view 1', 'gh api repos/x',
           'cat > notes.md <<EOF\nvercel deploy\ngit push\nEOF', 'kubectl get pods', 'terraform plan', 'vercel dev', 'npm run release-notes-check',
           "python3 - <<'PY'\nprint('git push')\nPY", 'timeout 60 npm test', 'git log --grep push', 'docker build .')


class GuardTests(unittest.TestCase):
    def ask(self, tool, args):
        return guard.reason({'tool_name': tool, 'tool_input': args})

    def test_shell_commands(self):
        for command in FOUNDER:
            with self.subTest(command=command):
                self.assertTrue(self.ask('Bash', {'command': command}))
        for command in ROUTINE:
            with self.subTest(command=command):
                self.assertIsNone(self.ask('Bash', {'command': command}))

    def test_connector_tools_that_reach_other_people_or_spend(self):
        for tool in ('mcp__claude_ai_Gmail__send_message', 'mcp__claude_ai_Slack__slack_send_message', 'mcp__shop__create_order',
                     'mcp__claude_ai_Google_Drive__share_file', 'mcp__claude_ai_Google_Calendar__create_event', 'mcp__host__deploy'):
            self.assertTrue(self.ask(tool, {}), tool)
        for tool in ('mcp__ai-venture-factory__run_workflow', 'mcp__exa__web_search_exa', 'mcp__engram__mem_save',
                     'mcp__claude_ai_Gmail__search_threads', 'mcp__claude_ai_Slack__slack_read_thread', 'Read', 'Write'):
            self.assertIsNone(self.ask(tool, {}), tool)

    def test_the_answer_refuses_without_waiting_and_malformed_input_is_silent(self):
        call = {'tool_name': 'Bash', 'tool_input': {'command': 'git push'}}
        self.assertEqual(guard.answer(call)['hookSpecificOutput']['permissionDecision'], 'deny')
        for payload in ({}, {'tool_name': 'Bash'}, {'tool_name': 'Bash', 'tool_input': {'command': 3}}, {'tool_name': 7, 'tool_input': {}}):
            self.assertIsNone(guard.answer(payload))

    def test_a_long_command_is_read_in_bounded_time(self):
        started = time.monotonic()
        for command in ('git ' + '-c ' * 60_000, 'A=1 ' * 50_000, 'env -x ' * 25_000, '\n' * 190_000 + 'git',
                        '$(' * 90_000, '"' * 199_999, 'x <<A\n' * 30_000, "bash -c " * 20_000, 'eval ' * 40_000):
            self.ask('Bash', {'command': command})
        self.assertLess(time.monotonic() - started, 6)


if __name__ == '__main__':
    unittest.main()
