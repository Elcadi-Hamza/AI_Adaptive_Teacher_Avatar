from app.graph.workflow import teacher_graph

result = teacher_graph.invoke({
    "question": "Explique-moi les équations du premier degré",
    "student_level": "beginner",
    "equation": "2x + 6 = 14",
    "verified_solution": "x = 4"
})

print(result)