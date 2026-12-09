#!/usr/bin/env python3
# Fix Wilson intervals in thesis chapters

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "r") as f:
    c = f.read()

# Fix 39/39 Wilson interval
old1 = "recall is $[0.972, 1.000]$ for 39/39 and $[0.984, 1.000]"
new1 = "recall is $[0.910, 1.000]$ for 39/39 and $[0.912, 1.000]"
if old1 in c:
    c = c.replace(old1, new1)
    print("Fixed Wilson intervals in chapter 5")
else:
    print("ERROR: Could not find the confidence interval text")
    for i, line in enumerate(c.split("\n")):
        if "0.972" in line or "0.984" in line:
            print(f"Line {i+1}: {line}")

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "w") as f:
    f.write(c)
print("Done")
