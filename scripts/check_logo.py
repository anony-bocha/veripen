import zipfile
z = zipfile.ZipFile("/mnt/c/veripen/thesis/main.docx")
imgs = [n for n in z.namelist() if n.startswith("word/media/")]
print(f"Media: {imgs}")
