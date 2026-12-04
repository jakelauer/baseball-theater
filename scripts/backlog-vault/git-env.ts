/**
 * Git's hook variables, named once (S308 AC 5, #919 from B916): git exports these to the hooks it runs (GIT_DIR in a
 * linked worktree, every one under .claude/worktrees/; GIT_INDEX_FILE to a commit's hooks; the others as the hook
 * needs them), each pointing at the repository the hook runs for. A git command run under a hook with them inherited
 * reads that repository whatever folder it is given (`git -C <backlog checkout>` answered for the product, B916), and
 * a test making its own temporary repository would read and write this one's index. So every git call into another
 * repository, and every test run a hook starts, drops them.
 *
 * The shell form is `BT_GIT_HOOK_VARIABLES` in scripts/lib/backlog-dir.sh, with `bt_git_in` and `backlog_git` using
 * it; git-env.test.ts keeps the two lists equal. No other file under scripts/ writes a list of these names.
 */

/**
 * The variables that tell a git command which repository, work tree or index to use instead of finding them from its
 * folder: the three git exports to hooks (GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE) and the rest of that family a hook's
 * caller can set (git's environment variables, "The Git Repository"; GIT_PREFIX, which git sets for an alias's command).
 * The list the commit hook's test gate dropped before S308, which was already the widest of the three hand-written ones.
 */
export const GIT_HOOK_VARIABLES = ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR", "GIT_ALTERNATE_OBJECT_DIRECTORIES"] as const;

/** A copy of `env` without {@link GIT_HOOK_VARIABLES}, for a child git (or a test run) that must find its repository from its own folder. */
export function withoutHookGit(env: Record<string, string | undefined> = process.env): Record<string, string | undefined>
{
	const out = {
		...env,
	};
	for (const name of GIT_HOOK_VARIABLES)
	{
		delete out[name];
	}
	return out;
}
