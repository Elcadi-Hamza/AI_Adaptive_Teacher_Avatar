# AI Adaptive Teacher Avatar

Une professeure de mathématiques virtuelle qui parle français et aide les élèves à apprendre à résoudre des équations. L’élève écrit, dicte ou photographie sa question. La professeure, un avatar 3D dans une classe virtuelle, explique la résolution à voix haute en écrivant chaque étape au tableau, puis propose des exercices et suit la progression de l’élève.

![La classe virtuelle](images/cover.jpg)

## Fonctionnalités

- Saisie d’une équation par texte, voix ou photo
- Explications étape par étape avec voix, synchronisation labiale, gestes et tableau animé
- Vérification symbolique des résultats avec SymPy
- Réponses appuyées sur les documents de cours, avec leurs sources (RAG)
- Exercices, correction et suivi de la progression avec difficulté adaptative
- Équations du premier et du second degré, fractions et racines carrées

## Architecture

![Architecture globale](images/architecture-overview.png)

| Service | Rôle | Port |
|---|---|---|
| Interface (Angular) | Classe 3D, discussion, exercices, progression | 4200 |
| Backend (FastAPI) | API, orchestration, base de données, vérification | 8000 |
| Deep Learning (FastAPI) | OCR d’équations, transcription et synthèse vocale | 8001 |
| IA générative (FastAPI) | Agents LangGraph et RAG | 8002 |

### Parcours d’une demande

![Flux de fonctionnement](images/request-flow.png)

1. L’élève envoie un texte, une photo ou un audio.
2. Le service Deep Learning lit l’image ou transcrit l’audio.
3. Le backend identifie l’intention, vérifie l’équation avec SymPy et charge l’historique.
4. Les agents préparent une explication, un exercice ou une correction.
5. Le backend transforme la réponse en étapes pour l’avatar et enregistre la progression.
6. La classe joue les étapes : voix, gestes et écriture au tableau.

## Deep Learning

Transforme une photo en LaTeX, la parole en texte et le texte en audio, en local sur CPU.

![Architecture Deep Learning](images/architecture-deep-learning.png)

- **OCR :** Screen2Tex (ONNX INT8), retenu après comparaison de plusieurs moteurs
- **Fine-tuning :** Pix2Tex, sur un jeu de données généré de 5 000 équations
- **Parole :** Faster-Whisper pour la transcription, Piper pour la synthèse

## RAG

Les PDF de cours sont découpés en passages, vectorisés avec `multilingual-e5-small` et stockés dans Qdrant. Lors d’une question, les passages les plus pertinents sont retrouvés puis transmis à l’agent professeur avec leur source et leur page.

![Architecture RAG](images/architecture-rag.png)

## Agents IA

Un superviseur LangGraph oriente chaque demande vers le bon agent : conversation, connaissances, professeur, évaluation ou génération d’exercices. Le modèle de langage fonctionne avec Groq (par défaut) ou Ollama.

![Architecture des agents](images/architecture-agents.png)

## Backend et base de données

Le backend gère la séance, appelle les autres services, vérifie les calculs et met à jour la progression de l’élève. Il utilise PostgreSQL (Neon), ou SQLite pour une démonstration locale.

![Architecture du backend](images/architecture-backend.png)

![Schéma de la base de données](images/database-schema.png)

## Avatar 3D

Three.js affiche la classe, TalkingHead anime l’avatar, Edge TTS lui donne sa voix et KaTeX affiche les formules.

![Avatar et chaîne vocale](images/architecture-avatar.png)

## Aperçu de l’interface

| Résolution étape par étape | Tableau agrandi |
|---|---|
| ![Résolution](images/ui-resolution.jpg) | ![Tableau](images/ui-board-zoom.jpg) |
| **Exercices** | **Progression** |
| ![Exercices](images/ui-exercises.jpg) | ![Progression](images/ui-progress.jpg) |

## Technologies

![Technologies](images/tech-stack.png)

| Domaine | Technologies |
|---|---|
| Interface et avatar | Angular, Three.js, TalkingHead, KaTeX, Edge TTS, Firebase Auth |
| Backend et données | FastAPI, SQLAlchemy, Alembic, SymPy, PostgreSQL, SQLite |
| IA générative | LangGraph, Groq, Ollama, Sentence Transformers, Qdrant, PyMuPDF |
| Deep Learning | Python, PyTorch, Pix2Tex, Screen2Tex, Faster-Whisper, Piper |

## Structure du projet

```text
.
├── frontend/        # Application Angular et classe 3D
├── backend/         # API FastAPI, base de données et logique métier
├── generative-ai/   # Agents, graphe et RAG
├── deep-learning/   # OCR, parole, entraînement et évaluation
├── docs/            # Documentation
├── images/          # Images du README
└── run_all.py       # Installe et démarre tous les services
```

## Démarrage

**Prérequis :** Python 3.11, Node.js et WSL ou Linux.

```bash
git clone https://github.com/Elcadi-Hamza/AI_Adaptive_Teacher_Avatar.git
cd AI_Adaptive_Teacher_Avatar
(cd frontend && npm install)
python3 run_all.py --setup-venvs   # créer les environnements et installer les dépendances
python3 run_all.py --check         # vérifier la configuration
python3 run_all.py --index         # indexer les cours et tout démarrer
```

Avant de démarrer :

- Ajoutez votre clé Groq (`P2__GROQ_API_KEY`) dans un fichier `.env` à la racine. Ne le publiez jamais.
- Créez la configuration Firebase à partir de `frontend/public/firebase-config.example.json`.
- Téléchargez la voix Piper avec le Python de l’environnement Deep Learning :

```bash
python -m piper.download_voices fr_FR-siwis-medium \
       --data-dir deep-learning/models/piper
```

Ouvrez ensuite http://127.0.0.1:4200. Sans accès à Neon, ajoutez `--sqlite`.
