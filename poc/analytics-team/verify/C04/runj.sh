#!/bin/bash
# run the frozen C04 judge on an emulated folder, record wall time and peak memory (KB)
t=$1; shift
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
S=poc/analytics-team/verify/C04/scratch
python3 -c "
import resource, subprocess, sys, time
t0=time.time(); r=subprocess.run([sys.executable,'poc/analytics-team/pocs/C04/judge.py','2024','--version','nospray','--statsapi-dir','$S/emul_$t'],stdout=open('$S/judge_$t.txt','w'),stderr=subprocess.STDOUT)
print('$t', 'exit', r.returncode, round(time.time()-t0), 's', resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, 'KB')"
grep -E "A: home|P1|P2|RESULT|full 15|launch speed" $S/judge_$t.txt
