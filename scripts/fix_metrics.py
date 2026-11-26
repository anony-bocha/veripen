with open("/mnt/c/veripen/src/veripen/benchmarks/metrics.py", "r") as f:
    c = f.read()

old = """    for run_steps_list in runs.values():
        run_tp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is True)
        run_fn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is True)
        run_fp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is False)
        run_tn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is False)
        run_gt_any = any(_ground_truth(s) is True for s in run_steps_list)
        run_verified_any = any(_is_verified(s) for s in run_steps_list)
        if run_gt_any:
            run_gt_success += 1
        if run_verified_any:
            run_oracle_success += 1
        run_false_positive += run_fp
        run_false_negative += run_fn
        run_steps.append(len(run_steps_list))"""

new = """    for run_steps_list in runs.values():
        run_tp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is True)
        run_fn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is True)
        run_fp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is False)
        run_tn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is False)
        run_gt_any = any(_ground_truth(s) is True for s in run_steps_list)
        run_verified_any = any(_is_verified(s) for s in run_steps_list)
        if run_gt_any:
            run_gt_success += 1
        if run_tp > 0:
            run_oracle_success += 1
        if run_fp > 0:
            run_false_positive += 1
        if run_fn > 0:
            run_false_negative += 1
        run_steps.append(len(run_steps_list))"""

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/src/veripen/benchmarks/metrics.py", "w") as f:
        f.write(c)
    print("metrics.py FIXED")
else:
    print("metrics.py: old text not found")
