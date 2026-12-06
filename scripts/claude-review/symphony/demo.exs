# Load one synthetic issue into the pinned upstream memory tracker, then run Symphony normally.
alias SymphonyElixir.{Tracker.Issue, Workflow}

directory = System.fetch_env!("BT_PILOT_DIR")
tools = System.fetch_env!("BT_PILOT_TOOLS")
workflow = Path.join(tools, "symphony/WORKFLOW.md")
failed_worker = System.get_env("BT_PILOT_WORKER_FAIL") == "1"
handoff = Path.join(directory, "handoff.json")
failure_hook = Path.join(directory, "hook-without-completion")

if File.exists?(handoff) or File.exists?(Path.join(directory, "completed-head")) or File.exists?(failure_hook) do
  raise "Use a fresh disposable pilot directory"
end

Workflow.set_workflow_file_path(workflow)

Application.put_env(:symphony_elixir, :memory_tracker_issues, [
  %Issue{id: "fixture-1", identifier: "PILOT-1", title: "Review fixture", state: "Todo", dispatchable: true}
])

{:ok, _apps} = Application.ensure_all_started(:symphony_elixir)

# Wait for the hook to publish. The failed-worker case watches one bounded attempt.
Enum.reduce_while(1..100, false, fn _, _ ->
  if File.exists?(handoff) do
    {:halt, :handoff}
  else
    if File.exists?(failure_hook) do
      {:halt, :no_completion}
    else
      Process.sleep(100)
      {:cont, false}
    end
  end
end)
|> case do
  :handoff when not failed_worker -> IO.puts("Symphony published the fixture handoff")
  :no_completion when failed_worker -> IO.puts("Failed worker left no review handoff")
  _ -> raise "Unexpected Symphony handoff outcome"
end
