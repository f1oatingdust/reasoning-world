import argparse, pathlib, subprocess, sys
p=argparse.ArgumentParser();p.add_argument('mode',choices=['长程','运输','账目','故障','二进制']);p.add_argument('--seed',type=int);a=p.parse_args();root=pathlib.Path(__file__).parent
cmd=[sys.executable,str(root/('longworld.py' if a.mode=='长程' else 'legacy/world.py' if a.mode=='二进制' else 'narrative.py'))]
if a.mode not in ('长程','二进制'):cmd.append(a.mode)
if a.seed is not None:cmd+=['--seed',str(a.seed)]
raise SystemExit(subprocess.call(cmd))
