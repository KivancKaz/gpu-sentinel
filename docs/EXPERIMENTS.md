# Three GPULook experiments

These are design proposals. Only the simpler whole-versus-halves comparison is implemented today. Each experiment can start with synthetic traces and run entirely offline.

## 1. The film editor’s cut

A frame sequence can stop at a completed frame. A single long simulation may need a checkpoint. Let the user enter frame time and checkpoint cost, then compare cuts every 1, 4 or 16 frames on the same trace. Charge the save and restore cost before counting progress.

Test with two 35-second windows and five seconds of grace. Two 30-second halves fit without overhead. Adding one second per half should eliminate that result. Show completed frames and time spent saving, so frequent cuts have a visible cost.

## 2. A pit crew rehearsal

Run two synthetic traces with matching total idle time. Give one a continuous idle period and scatter the other across loading screens. Replay several grace periods side by side. Count starts where the next busy reading arrives before the job could finish. Let the user decide which tradeoff suits the queue.

A useful test has 60 idle seconds in both traces, with a single 60-second gap versus six 10-second gaps. At 15 seconds of grace, only the first trace should permit a start. Never launch a process during rehearsal.

## 3. A blind spot drill

Borrow the idea of covering one instrument during pilot training. Hide one temperature, load or memory reading in a synthetic trace and observe which apparent opportunities disappear. Highlight intervals supported by only two readings. Repeat with a clock jump.

The drill passes only if removing evidence cannot create a new eligible window across an unknown sample. Keep injected faults in an isolated test copy. Never modify real sensors or live queue decisions.
