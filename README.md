# AI Adaptive Teacher Avatar

A virtual math teacher that speaks French and helps students learn to solve equations. The student types, dictates or photographs a question. The teacher, a 3D avatar in a virtual classroom, explains the solution out loud while writing each step on the board, then offers exercises and follows the student's progress.

![The virtual classroom](images/cover.jpg)

## Features

- Equation input by text, voice or photo
- Step-by-step explanations with voice, lip-sync, gestures and a live board
- Symbolic verification of results with SymPy
- Answers supported by course documents, with their sources (RAG)
- Exercises, correction and progress tracking with adaptive difficulty
- First and second degree equations, fractions and square roots

## Architecture

![Global architecture](images/architecture-overview.png)

| Service | Role | Port |
|---|---|---|
| Frontend (Angular) | 3D classroom, chat, exercises, progress | 4200 |
| Backend (FastAPI) | API, orchestration, database, verification | 8000 |
| Deep Learning (FastAPI) | Equation OCR, speech-to-text, text-to-speech | 8001 |
| Generative AI (FastAPI) | LangGraph agents and RAG | 8002 |

### How a request works

![Request flow](images/request-flow.png)

1. The student sends text, a photo or audio.
2. The Deep Learning service reads the image or transcribes the audio.
3. The backend identifies the intent, verifies the equation with SymPy and loads the history.
4. The agents prepare an explanation, an exercise or a correction.
5. The backend turns the answer into avatar steps and saves the progress.
6. The classroom plays the steps: voice, gestures and board writing.

## Deep Learning

Turns a photo into LaTeX, speech into text and text into audio, running locally on CPU.

![Deep Learning architecture](images/architecture-deep-learning.png)

- **OCR:** Screen2Tex (ONNX INT8), chosen after comparing several engines
- **Fine-tuning:** Pix2Tex, on a generated dataset of 5,000 equations
- **Speech:** Faster-Whisper for transcription, Piper for synthesis

## RAG

Course PDFs are split into passages, embedded with `multilingual-e5-small` and stored in Qdrant. At question time, the most relevant passages are retrieved and passed to the teacher agent with their source and page.

![RAG architecture](images/architecture-rag.png)

## AI Agents

A LangGraph supervisor routes each request to the right agent: conversation, knowledge, teacher, assessment or exercise generation. The language model runs on Groq (default) or Ollama.

![Agents architecture](images/architecture-agents.png)

## Backend and Database

The backend keeps the session, calls the other services, checks the math and updates the student's progress. It uses PostgreSQL (Neon), or SQLite for a local demo.

![Backend architecture](images/architecture-backend.png)

![Database schema](images/database-schema.png)

## 3D Avatar

Three.js renders the classroom, TalkingHead animates the avatar, Edge TTS provides its voice and KaTeX displays the formulas.

![Avatar and voice pipeline](images/architecture-avatar.png)

## Screenshots

| Step-by-step solution | Enlarged board |
|---|---|
| ![Solution](images/ui-resolution.jpg) | ![Board](images/ui-board-zoom.jpg) |
| **Exercises** | **Progress** |
| ![Exercises](images/ui-exercises.jpg) | ![Progress](images/ui-progress.jpg) |

## Tech Stack

![Technologies](images/tech-stack.png)

| Area | Technologies |
|---|---|
| Frontend and avatar | Angular, Three.js, TalkingHead, KaTeX, Edge TTS, Firebase Auth |
| Backend and data | FastAPI, SQLAlchemy, Alembic, SymPy, PostgreSQL, SQLite |
| Generative AI | LangGraph, Groq, Ollama, Sentence Transformers, Qdrant, PyMuPDF |
| Deep Learning | Python, PyTorch, Pix2Tex, Screen2Tex, Faster-Whisper, Piper |

## Project Structure

```text
.
├── frontend/        # Angular app and 3D classroom
├── backend/         # FastAPI API, database and business logic
├── generative-ai/   # Agents, graph and RAG
├── deep-learning/   # OCR, speech, training and evaluation
├── docs/            # Documentation
├── images/          # README images
└── run_all.py       # Sets up and starts all services
```

## Getting Started

**Requirements:** Python 3.11, Node.js, and WSL or Linux.

```bash
git clone https://github.com/Elcadi-Hamza/AI_Adaptive_Teacher_Avatar.git
cd AI_Adaptive_Teacher_Avatar
(cd frontend && npm install)
python3 run_all.py --setup-venvs   # create environments and install dependencies
python3 run_all.py --check         # check the configuration
python3 run_all.py --index         # index the courses and start everything
```

Before starting:

- Add your Groq key (`P2__GROQ_API_KEY`) to a `.env` file at the root. Never commit it.
- Create the Firebase configuration from `frontend/public/firebase-config.example.json`.
- Download the Piper voice with the Deep Learning environment's Python:

```bash
python -m piper.download_voices fr_FR-siwis-medium \
       --data-dir deep-learning/models/piper
```

Then open http://127.0.0.1:4200. Without access to Neon, add `--sqlite`.
