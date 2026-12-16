from app.knowledge.loader import load_pdf

pages = load_pdf("data/courses/algebra/equations_first_degree.pdf")

print("Pages extracted:", len(pages))

for page in pages[:2]:
    print(page["metadata"])
    print(page["text"][:300])