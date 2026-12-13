# 0004. Give each task its own copy of its inputs

- Status: Accepted
- Date: 2026-12-13

## Context

Tasks originally received the same objects that upstream tasks had returned. A task
that modified an input in place (sorting a list, adding a column) therefore changed
what its siblings received and what the run recorded as the upstream output. Nothing
in the graph showed this influence, and the result depended on which of two
independent tasks happened to run first.

[Build Systems à la Carte](https://doi.org/10.1145/3236774) (section 6.3) names this
kind of problem an *untracked dependency*: a task is affected by something the system
does not know about, so the system can no longer reason about when its result is valid.

We considered three remedies:

- **Document the rule** that tasks must not modify inputs. Free, but the failure is
  silent when someone forgets.
- **Detect changes** by fingerprinting inputs before and after each call. This reports
  the mistake but needs a reliable fingerprint for every type of object.
- **Copy inputs** before each call. This removes the problem rather than reporting it.

## Decision

`run_task` deep-copies every input, whether it comes from another task or from config,
before calling the task. Inputs that are the same object remain the same object inside
one call. An input that cannot be copied fails the consuming task with an error that
names it.

## Consequences

- A task can modify its inputs freely. Independent tasks cannot affect one another
  through them, and a mutable default argument no longer carries over between runs.
- Live objects such as generators, open files and connections cannot be passed between
  tasks. Return the data, or open the resource inside the task that uses it.
- Each input costs a copy in time and memory. An 80 MB table of floats took about 13 ms
  to copy on a laptop. The recorded task duration includes this cost, so it is visible.
- Tasks can still affect one another through global variables, files or other state
  outside their inputs. The engine does not detect that.
