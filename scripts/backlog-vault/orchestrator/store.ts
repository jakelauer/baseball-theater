import { DatabaseSync } from "node:sqlite";
import type { Claim } from "../claims.ts";

export type Phase = "worktree" | "implement" | "verify" | "review" | "open" | "ci" | "land" | "retarget" | "merged" | "parked";
export type Profile = "fixture" | "claude-review" | "claude";
export type Mode = "running" | "paused" | "stopped" | "idle";

export interface Job
{
	id: string;
	claim: Claim;
	phase: Phase;
	base: string;
	head: string;
	fixes: number;
	findings?: string[];
	verified?: string;
	review?: string;
	retarget?: string;
	reason?: string;
}
export interface Run
{
	mode: Mode;
	profile: Profile;
	pid: number | null;
	limit: number;
	parallel: number;
	startedAt: string;
	jobs: Job[];
}

export class Store
{
	readonly db: DatabaseSync;

	constructor(path: string)
	{
		this.db = new DatabaseSync(path);
		this.db.exec(`
			PRAGMA busy_timeout = 5000;
			PRAGMA journal_mode = WAL;
			CREATE TABLE IF NOT EXISTS run (
				id INTEGER PRIMARY KEY CHECK (id = 1), mode TEXT NOT NULL, pid INTEGER,
				cap INTEGER NOT NULL, parallel INTEGER NOT NULL, started_at TEXT NOT NULL, profile TEXT NOT NULL
			);
			CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, data TEXT NOT NULL);
			CREATE TABLE IF NOT EXISTS events (
				seq INTEGER PRIMARY KEY, at TEXT NOT NULL, item TEXT, kind TEXT NOT NULL, detail TEXT
			);
		`);
	}

	close(): void
	{
		this.db.close();
	}

	read(): Run | undefined
	{
		const row = this.db.prepare("SELECT * FROM run").get();
		if (!row)
		{
			return undefined;
		}
		return {
			mode: row.mode as Mode,
			profile: row.profile as Profile,
			pid: row.pid as number | null,
			limit: row.cap as number,
			parallel: row.parallel as number,
			startedAt: row.started_at as string,
			jobs: this.db.prepare("SELECT data FROM jobs ORDER BY rowid").all().map((job) => JSON.parse(job.data as string) as Job),
		};
	}

	events(): Record<string, unknown>[]
	{
		return this.db.prepare("SELECT * FROM events ORDER BY seq").all();
	}

	note(kind: string, item?: string, detail?: string): void
	{
		this.db.prepare("INSERT INTO events(at, item, kind, detail) VALUES (?, ?, ?, ?)").run(new Date().toISOString(), item ?? null, kind, detail ?? null);
	}

	hasAttempt(kind: string, item: string, key: string): boolean
	{
		return this.db.prepare("SELECT 1 FROM events WHERE kind = ? AND item = ? AND detail = ?").get(kind, item, key) !== undefined;
	}

	acquire(pid: number, limits?: { limit: number;
		parallel: number;
		profile?: Profile }): void
	{
		this.transaction(() =>
		{
			const current = this.read();
			if (current?.pid && isAlive(current.pid))
			{
				throw new Error(`runner ${current.pid} is already active`);
			}
			if (limits)
			{
				if (current)
				{
					throw new Error("run exists, use resume");
				}
				this.db.prepare("INSERT INTO run VALUES (1, 'running', ?, ?, ?, ?, ?)").run(pid, limits.limit, limits.parallel, new Date().toISOString(), limits.profile ?? "fixture");
			}
			else
			{
				if (!current)
				{
					throw new Error("there is no run to resume");
				}
				this.db.prepare("UPDATE run SET mode = 'running', pid = ?").run(pid);
			}
			this.note(limits ? "started" : "resumed");
		});
	}

	control(mode: "paused" | "stopped"): void
	{
		this.transaction(() =>
		{
			if (!this.read())
			{
				throw new Error("there is no run to control");
			}
			this.db.prepare("UPDATE run SET mode = ?").run(mode);
			this.note(mode);
		});
	}

	release(pid: number): void
	{
		this.db.prepare("UPDATE run SET pid = NULL, mode = CASE WHEN mode = 'running' THEN 'idle' ELSE mode END WHERE pid = ?").run(pid);
	}

	save(job: Job, kind: string = job.phase, detail?: string): void
	{
		this.transaction(() =>
		{
			this.db.prepare("INSERT INTO jobs(id, data) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data").run(job.id, JSON.stringify(job));
			this.note(kind, job.id, detail);
		});
	}

	private transaction(fn: () => void): void
	{
		this.db.exec("BEGIN IMMEDIATE");
		try
		{
			fn();
			this.db.exec("COMMIT");
		}
		catch (error)
		{
			this.db.exec("ROLLBACK");
			throw error;
		}
	}
}

function isAlive(pid: number): boolean
{
	try
	{
		process.kill(pid, 0);
		return true;
	}
	catch (error)
	{
		if ((error as NodeJS.ErrnoException).code === "ESRCH")
		{
			return false;
		}
		throw error;
	}
}
