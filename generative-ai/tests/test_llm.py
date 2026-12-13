import ollama

response = ollama.chat(
    model="qwen3:4b",
    messages=[
        {
            "role": "user",
            "content": "Réponds exactement avec cette phrase, sans rien modifier : Bonjour, je suis ton professeur."
        }
    ]
)

print(response.message.content)