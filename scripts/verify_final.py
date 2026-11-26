from docx import Document
import zipfile

d = Document("/mnt/c/veripen/thesis/main.docx")
print(f"DOCX OK: {len(d.paragraphs)} paragraphs, {len(d.tables)} tables")
z = zipfile.ZipFile("/mnt/c/veripen/thesis/main.docx")
imgs = [n for n in z.namelist() if n.startswith('word/media/')]
print(f"Media: {imgs}")
print(f"Title: {d.core_properties.title}")
print(f"Author: {d.core_properties.author}")

# Check for logo
print(f"Logo embedded: {'image2.jpg' in [n for n in z.namelist() if n.startswith('word/media/')]}")
