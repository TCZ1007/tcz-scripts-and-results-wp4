import json, hashlib, re
WS="/home/ryan/ws/vamr/3dgs"
open(f"{WS}/scripts/env/pip_extra_d1.txt","w").write("tensorboard==2.11.2\nsix==1.16.0\n")
p=f"{WS}/scripts/01_setup_env.sh"; s=open(p).read()
if "pip_extra_d1" not in s:
    s=s.replace('PIP_REQ="$WS/scripts/env/pip_official.txt"          # = `pip:` section of official environment.yml\n',
      'PIP_REQ="$WS/scripts/env/pip_official.txt"          # = `pip:` section of official environment.yml\nPIP_EXTRA="$WS/scripts/env/pip_extra_d1.txt"        # D1(b): tensorboard so official train.py logs loss curves\n')
    s=s.replace('python -m pip install -U -r "$PIP_REQ" --exists-action=b\ncd "$WS"\n',
      'python -m pip install -U -r "$PIP_REQ" --exists-action=b\n# Phase 2 (D1=b, 2026-11-15): tensorboard 2.11.2 (last for py3.7) + six (torch 1.12 SummaryWriter needs it;\n# without six, train.py silently sets TENSORBOARD_FOUND=False).\npython -m pip install -r "$PIP_EXTRA"\ncd "$WS"\n')
    s=s.replace("import diff_gaussian_rasterization, simple_knn._C, fused_ssim\n",
      "import diff_gaussian_rasterization, simple_knn._C, fused_ssim\nfrom torch.utils.tensorboard import SummaryWriter\nimport tensorboard\n")
    assert s.count("pip_extra_d1")==1 and "SummaryWriter" in s
    open(p,"w").write(s)
sp=f"{WS}/scripts/env/env-spec.json"; d=json.load(open(sp))
if len(d["pip_phases"])==1:
    d["pip_phases"].append(["tensorboard==2.11.2","six==1.16.0"])
    d["smoke"]["import_names"]+=["tensorboard","torch.utils.tensorboard"]
    d["rendered_files"]["pip_phases"]="scripts/env/pip_official.txt (phase 1), scripts/env/pip_extra_d1.txt (phase 2, D1=b: tensorboard logging)"
    json.dump(d,open(sp,"w"),indent=2); open(sp,"a").write("\n")
h=hashlib.sha256(json.dumps(json.load(open(sp)),sort_keys=True,separators=(",",":")).encode()).hexdigest()[:8]
open(f"{WS}/scripts/env/env-spec.hash","w").write(h+"\n"); print("HASH",h)
