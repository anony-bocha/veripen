with open("/mnt/c/veripen/thesis/main.tex", "r") as f:
    c = f.read()

old = "\\rule{4cm}{0.4pt}\\par"
new = "RM0017/18\\par"

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/thesis/main.tex", "w") as f:
        f.write(c)
    print("Student ID updated successfully")
else:
    print("Old text not found")
